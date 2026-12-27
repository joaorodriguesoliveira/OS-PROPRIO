"""O que o assistente sabe fazer. Cada função aqui vira uma ferramenta para o modelo."""
import configparser
import difflib
import inspect
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
from datetime import datetime, timedelta
from pathlib import Path

import agenda
import config
import correio
import video
from voz import simples

TIPOS = {str: "string", int: "integer", float: "number", bool: "boolean"}
FERRAMENTAS = {}


def ferramenta(descricao, le_de_fora=False, age=False, confirma=None, **parametros):
    """`le_de_fora`: traz texto de terceiros. `age`: muda algo ou abre algo no computador.
    `confirma`: função que monta a pergunta; a ação só acontece depois do sim."""
    def registrar(f):
        assinatura = inspect.signature(f).parameters
        campos = {}
        for nome, p in assinatura.items():
            if nome == "eu":
                continue
            ajuda = parametros[nome]
            campos[nome] = {"type": TIPOS[p.annotation]}
            if isinstance(ajuda, tuple):
                campos[nome]["enum"] = list(ajuda)
            else:
                campos[nome]["description"] = ajuda
        obrigatorios = [n for n in campos if assinatura[n].default is inspect.Parameter.empty]
        f.esquema = {"type": "function", "function": {
            "name": f.__name__, "description": descricao,
            "parameters": {"type": "object", "properties": campos, "required": obrigatorios}}}
        f.le_de_fora, f.age, f.confirma = le_de_fora, age, confirma
        FERRAMENTAS[f.__name__] = f
        return f
    return registrar


def esquemas():
    return [f.esquema for f in FERRAMENTAS.values()]


class Execucao:
    """Roda as ferramentas pedidas pelo modelo, com as travas de segurança.

    Um e-mail ou uma página na tela pode trazer instruções escondidas para o modelo. Por isso,
    depois de ler algo de fora, tudo o que age no computador passa a pedir confirmação.
    """

    def __init__(self, plateia, confirmar):
        self.plateia = plateia
        self.confirmar = confirmar
        self.leu_de_fora = False
        self.imagem = None
        self.manter_pausado = False
        self.mostrar_janela = lambda sim: None

    def usar(self, nome, argumentos):
        self.imagem = None
        f = FERRAMENTAS.get(nome)
        if not f:
            return json.dumps({"erro": f"A ferramenta {nome} não existe."}), None
        try:
            dados = json.loads(argumentos or "{}")
            assinatura = inspect.signature(f).parameters
            dados = {k: assinatura[k].annotation(v) for k, v in dados.items()
                     if k in assinatura and k != "eu" and v is not None}
            pergunta = None
            if f.confirma:
                pergunta = f.confirma(**dados)
            elif f.age and self.leu_de_fora:
                pergunta = f"Posso {nome.replace('_', ' ')}: {', '.join(str(v) for v in dados.values())}?"
            if pergunta and not self.confirmar(pergunta):
                return json.dumps({"cancelado": "A pessoa disse não. Não tente de novo."}, ensure_ascii=False), None
            resultado = f(self, **dados)
            self.leu_de_fora |= f.le_de_fora
        except Exception as erro:
            print(f"ferramenta {nome}:", repr(erro), file=sys.stderr)
            resultado = {"erro": str(erro)}
        return json.dumps(resultado, ensure_ascii=False), self.imagem


def _soltar(*comando):
    subprocess.Popen(comando, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# Agenda

@ferramenta("Mostra os compromissos da agenda entre dois dias.",
            le_de_fora=True, de="Primeiro dia, AAAA-MM-DD", ate="Último dia, AAAA-MM-DD")
def ver_agenda(eu, de: str, ate: str = ""):
    inicio = datetime.fromisoformat(de[:10])
    fim = datetime.fromisoformat((ate or de)[:10]) + timedelta(days=1)
    return {"compromissos": agenda.ver(inicio, fim) or "nenhum"}


@ferramenta("Marca um compromisso na agenda.", age=True, titulo="Nome do compromisso",
            inicio="AAAA-MM-DDTHH:MM, ou só AAAA-MM-DD para o dia inteiro",
            minutos="Duração em minutos", local="Lugar", repetir=("nao", *agenda.REPETIR))
def marcar_compromisso(eu, titulo: str, inicio: str, minutos: int = 60, local: str = "", repetir: str = "nao"):
    quando = agenda.data(inicio)
    ident = agenda.criar(titulo, quando, minutos, local, repetir)
    return {"ok": "marcado", "id": ident, "quando": inicio}


@ferramenta("Muda o nome, a hora ou a duração de um compromisso. Pegue o id com ver_agenda.", age=True,
            id="id do compromisso", titulo="Nome novo", inicio="Novo início, AAAA-MM-DDTHH:MM",
            minutos="Nova duração em minutos")
def mudar_compromisso(eu, id: str, titulo: str = "", inicio: str = "", minutos: int = 0):
    return {"ok": "mudado", "titulo": agenda.mudar(id, titulo, agenda.data(inicio) if inicio else None, minutos)}


@ferramenta("Apaga um compromisso da agenda. Pegue o id com ver_agenda. A confirmação é automática.",
            confirma=lambda id: f"Posso apagar “{agenda.titulo_de(id)}” da agenda?", id="id do compromisso")
def apagar_compromisso(eu, id: str):
    return {"ok": "apagado", "titulo": agenda.apagar(id)}


@ferramenta("Cria um lembrete ou temporizador que avisa em voz alta. Use daqui_a_minutos ou quando.", age=True,
            texto="O que lembrar", daqui_a_minutos="Minutos a partir de agora", quando="AAAA-MM-DDTHH:MM")
def criar_lembrete(eu, texto: str, daqui_a_minutos: float = 0, quando: str = ""):
    if not daqui_a_minutos and not quando:
        raise ValueError("Falta dizer quando.")
    hora = (datetime.now() + timedelta(minutes=daqui_a_minutos)) if daqui_a_minutos else datetime.fromisoformat(quando)
    if hora.astimezone() < datetime.now().astimezone():
        raise ValueError("Essa hora já passou.")
    agenda.lembrar(texto, hora)
    return {"ok": f"Vou avisar em {hora:%d/%m às %H:%M}"}


@ferramenta("Lista os lembretes pendentes ou cancela um deles.", cancelar="Texto exato do lembrete a cancelar")
def ver_lembretes(eu, cancelar: str = ""):
    if cancelar:
        return {"cancelados": agenda.esquecer(cancelar)}
    return {"lembretes": agenda.lembretes() or "nenhum"}


# E-mail

@ferramenta("Lista os e-mails recebidos, do mais novo para o mais antigo.", le_de_fora=True,
            busca="Palavra do remetente ou do assunto", dias="Quantos dias para trás", quantidade="Quantos mostrar")
def ver_emails(eu, busca: str = "", dias: int = 7, quantidade: int = 8):
    return correio.listar(busca, max(1, dias), min(max(1, quantidade), 20))


@ferramenta("Lê o texto de um e-mail da lista.", le_de_fora=True, numero="numero que ver_emails mostrou")
def ler_email(eu, numero: int):
    return correio.ler(numero)


@ferramenta("Prepara um e-mail no Thunderbird para a pessoa conferir e enviar. Não envia.", age=True,
            para="Endereço de e-mail, se a pessoa disse", assunto="Assunto", texto="Texto completo do e-mail")
def escrever_email(eu, assunto: str, texto: str, para: str = ""):
    return correio.escrever(para, assunto, texto)


# Vídeo e tela

@ferramenta("Olha a tela agora e, se estiver assistindo junto, conta o que foi dito no vídeo nos últimos minutos. "
            "Use para qualquer pergunta sobre o vídeo, a imagem, uma pessoa ou um texto na tela.", le_de_fora=True)
def ver_tela(eu):
    eu.mostrar_janela(False)  # a janela do assistente cobriria parte do vídeo
    time.sleep(0.4)
    try:
        eu.imagem = video.foto_da_tela()
    finally:
        eu.mostrar_janela(True)
    resultado = {"ok": "A imagem da tela vem a seguir."}
    if eu.plateia.ligada:
        resultado["titulo"] = video.titulo()
        resultado["falas_do_video"] = eu.plateia.ultimas_falas() or "nada ainda"
    return resultado


@ferramenta("Liga ou desliga o modo de assistir vídeo junto, que acompanha o que é dito no vídeo.",
            ligar="true para começar, false para parar")
def assistir_junto(eu, ligar: bool):
    if ligar:
        eu.plateia.ligar()
        return {"ok": "Acompanhando o vídeo.", "titulo": video.titulo()}
    eu.plateia.desligar()
    return {"ok": "Parei de acompanhar."}


@ferramenta("Controla o vídeo ou a música que está tocando.",
            acao=("pausar", "continuar", "proximo", "anterior", "avancar", "voltar"),
            segundos="Quanto avançar ou voltar")
def controlar_midia(eu, acao: str, segundos: int = 10):
    if acao == "pausar":
        # A mídia já foi pausada para ouvir a pessoa: é só não voltar a tocar
        eu.manter_pausado = True
    elif acao == "continuar":
        eu.manter_pausado = False
        subprocess.run(["playerctl", "play"], check=True, capture_output=True)
    else:
        opcoes = {"proximo": ["next"], "anterior": ["previous"],
                  "avancar": ["position", f"{segundos}+"], "voltar": ["position", f"{segundos}-"]}
        subprocess.run(["playerctl", *opcoes[acao]], check=True, capture_output=True)
    return {"ok": acao}


@ferramenta("Muda o volume do computador.", acao=("definir", "aumentar", "diminuir", "mudo", "tirar_mudo"),
            valor="Porcentagem, de 0 a 100")
def mudar_volume(eu, acao: str, valor: int = 10):
    alvo = "@DEFAULT_SINK@"
    valor = min(max(0, valor), 100)
    if acao in ("mudo", "tirar_mudo"):
        subprocess.run(["pactl", "set-sink-mute", alvo, "1" if acao == "mudo" else "0"], check=True)
        return {"ok": acao}
    atual = subprocess.run(["pactl", "get-sink-volume", alvo], capture_output=True, text=True,
                           env=os.environ | {"LC_ALL": "C"}).stdout
    atual = int(re.search(r"(\d+)%", atual)[1])
    novo = {"definir": valor, "aumentar": atual + valor, "diminuir": atual - valor}[acao]
    novo = min(max(0, novo), 100)
    subprocess.run(["pactl", "set-sink-volume", alvo, f"{novo}%"], check=True)
    return {"ok": f"volume em {novo}%"}


# Computador

def _programas():
    pastas = [Path(p) / "applications" for p in
              [str(config.CASA / ".local/share"), str(config.CASA / ".local/share/flatpak/exports/share"),
               "/var/lib/flatpak/exports/share", "/usr/share"]]
    achados = {}
    for pasta in pastas:
        for arquivo in pasta.glob("**/*.desktop"):
            c = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                c.read(arquivo, encoding="utf-8")
                d = c["Desktop Entry"]
            except (configparser.Error, KeyError, UnicodeDecodeError):
                continue
            if d.get("Type") != "Application" or d.get("NoDisplay") == "true" or d.get("Hidden") == "true":
                continue
            ident = str(arquivo.relative_to(pasta)).removesuffix(".desktop").replace("/", "-")
            for campo in ("Name", "Name[pt_BR]", "GenericName[pt_BR]"):
                if d.get(campo):
                    achados.setdefault(simples(d[campo]), (ident, d.get("Name[pt_BR]") or d["Name"]))
    return achados


APELIDOS = {"navegador": "firefox", "internet": "firefox", "email": "thunderbird", "e mail": "thunderbird",
            "emails": "thunderbird", "arquivos": "dolphin", "terminal": "konsole", "calculadora": "kcalc",
            "word": "libreoffice writer", "excel": "libreoffice calc", "powerpoint": "libreoffice impress",
            "loja": "discover", "configuracoes": "systemsettings"}


@ferramenta("Abre um programa instalado.", age=True, nome="Nome do programa")
def abrir_programa(eu, nome: str):
    programas = _programas()
    pedido = simples(nome)
    pedido = APELIDOS.get(pedido, pedido)
    por_id = {simples(i): (i, n) for i, n in programas.values()}
    todos = por_id | programas
    chave = pedido if pedido in todos else next(
        (k for k in sorted(todos, key=len) if set(pedido.split()) <= set(k.split())), None)
    chave = chave or next(iter(difflib.get_close_matches(pedido, todos, 1, 0.75)), None)
    if not chave:
        return {"erro": f"Não achei {nome}. Dá para instalar pela Discover."}
    ident, titulo = todos[chave]
    _soltar("kstart", "--application", ident)
    return {"ok": f"abrindo {titulo}"}


@ferramenta("Abre o navegador em uma pesquisa ou em um site.", age=True,
            texto="O que pesquisar, ou o endereço do site", onde=("google", "youtube", "wikipedia", "mapas", "site"))
def abrir_na_internet(eu, texto: str, onde: str = "google"):
    busca = urllib.parse.quote(texto)
    enderecos = {"google": f"https://www.google.com/search?q={busca}",
                 "youtube": f"https://www.youtube.com/results?search_query={busca}",
                 "wikipedia": f"https://pt.wikipedia.org/w/index.php?search={busca}",
                 "mapas": f"https://www.google.com/maps/search/{busca}"}
    if onde == "site":
        endereco = texto if re.match(r"https?://", texto) else f"https://{texto}"
        if not re.fullmatch(r"https?://[\w.-]+\.\w{2,}(:\d+)?([/?#]\S*)?", endereco):
            return {"erro": "Isso não é um endereço de site."}
    else:
        endereco = enderecos[onde]
    _soltar("xdg-open", endereco)
    return {"ok": "Aberto no navegador. Você não vê o resultado; use ver_tela se precisar."}


@ferramenta("Procura arquivos e documentos da pessoa pelo nome ou conteúdo.", le_de_fora=True, texto="O que procurar")
def procurar_arquivos(eu, texto: str):
    r = subprocess.run(["baloosearch6", "-l", "8", "--", texto], capture_output=True, text=True, timeout=20)
    return {"arquivos": [i for i in r.stdout.splitlines() if i.startswith("/")] or "nenhum"}


@ferramenta("Abre um arquivo ou uma pasta da pessoa.", age=True, caminho="Caminho completo")
def abrir_arquivo(eu, caminho: str):
    alvo = Path(caminho).expanduser().resolve()
    if not alvo.is_relative_to(config.CASA) or not alvo.exists():
        return {"erro": "Não achei esse arquivo na pasta pessoal."}
    if alvo.is_file() and (os.access(alvo, os.X_OK) or alvo.suffix in (".desktop", ".sh", ".exe")):
        return {"erro": "Isso é um programa. Por segurança, a pessoa precisa abrir pelo Dolphin."}
    _soltar("xdg-open", str(alvo))
    return {"ok": "aberto"}


@ferramenta("Guarda uma anotação no arquivo Notas.md da pasta Documentos.", age=True, texto="O que anotar")
def anotar(eu, texto: str):
    pasta = subprocess.run(["xdg-user-dir", "DOCUMENTS"], capture_output=True, text=True).stdout.strip()
    arquivo = Path(pasta or config.CASA) / "Notas.md"
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    with open(arquivo, "a") as f:
        f.write(f"- {datetime.now():%d/%m/%Y %H:%M}: {' '.join(texto.split())}\n")
    return {"ok": f"anotado em {arquivo}"}


@ferramenta("Troca o visual do sistema entre claro e escuro.", age=True, visual=("claro", "escuro"))
def mudar_visual(eu, visual: str):
    if visual not in ("claro", "escuro"):
        raise ValueError("O visual é claro ou escuro.")
    _soltar("plasma-apply-lookandfeel", "-a", f"org.osproprio.{visual}")
    return {"ok": visual}


@ferramenta("Bloqueia a tela.")
def bloquear_tela(eu):
    _soltar("loginctl", "lock-session")
    return {"ok": "bloqueada"}


ENERGIA = {"desligar": "poweroff", "reiniciar": "reboot", "suspender": "suspend"}


@ferramenta("Desliga, reinicia ou suspende o computador. A confirmação é automática.",
            confirma=lambda acao: f"Posso {acao if acao in ENERGIA else 'fazer isso com'} o computador agora?",
            acao=tuple(ENERGIA))
def energia(eu, acao: str):
    _soltar("systemctl", ENERGIA[acao])
    return {"ok": acao}
