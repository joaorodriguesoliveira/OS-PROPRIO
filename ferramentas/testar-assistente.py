#!/usr/bin/env python3
"""Testa o assistente dentro do sistema montado, sem placa de vídeo nem microfone.

Uso (como root): ferramentas/testar-assistente.py PASTA_DO_SISTEMA [--sem-modelo]
Sem a opção, baixa o modelo de linguagem (3,4 GB) e confere se ele escolhe a ferramenta certa.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

if "--dentro" not in sys.argv:
    raiz = Path(sys.argv[1]).resolve()
    shutil.copy(__file__, raiz / "tmp/testar-assistente.py")
    shutil.copy("/etc/resolv.conf", raiz / "etc/resolv.conf")
    montados = [p for p in ("proc", "dev") if not os.path.ismount(raiz / p)]
    try:
        for p in montados:
            subprocess.run(["mount", "--bind", f"/{p}", raiz / p], check=True)
        codigo = subprocess.run(["chroot", raiz, "env", "PYTHONDONTWRITEBYTECODE=1", "python3",
                                 "/tmp/testar-assistente.py", "--dentro", *sys.argv[2:]]).returncode
    finally:
        for p in montados:
            subprocess.run(["umount", raiz / p])
    sys.exit(codigo)

casa = Path(tempfile.mkdtemp())
os.environ.update(HOME=str(casa), XDG_RUNTIME_DIR=str(casa), TZ="America/Cuiaba", QT_QPA_PLATFORM="offscreen")
time.tzset()
sys.path.insert(0, "/usr/lib/osproprio/assistente")
import agenda  # noqa: E402
import app  # noqa: E402
import cerebro  # noqa: E402
import correio  # noqa: E402
import ferramentas  # noqa: E402
import recepcao  # noqa: E402
import numpy as np  # noqa: E402
from voz import TAXA, Ouvido, Voz, para_falar, simples  # noqa: E402

falhas = []


def conferir(nome, certo, detalhe=""):
    print("ok   " if certo else "FALHA", nome, "" if certo else detalhe, flush=True)
    if not certo:
        falhas.append(nome)


# Agenda própria e a do Thunderbird
hoje = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
amanha = hoje + timedelta(days=1)
agenda.preparar()
ident = agenda.criar("Dentista", amanha.replace(hour=15), 60)
agenda.criar("Academia", hoje.replace(hour=7), 60, repetir="semanal")
agenda.criar("Feriado", (hoje + timedelta(days=3)).date())
visto = agenda.ver(hoje, hoje + timedelta(days=14))
conferir("agenda: marcar e ver", [v["titulo"] for v in visto] == ["Academia", "Dentista", "Feriado", "Academia"], visto)
conferir("agenda: hora", visto[1]["hora"] == "15:00 às 16:00", visto)
agenda.mudar(ident, inicio=amanha.replace(hour=17, minute=30))
conferir("agenda: mudar", agenda.ver(amanha, amanha + timedelta(days=1))[0]["hora"] == "17:30 às 18:30")
agenda.apagar(ident)
conferir("agenda: apagar", not agenda.ver(amanha, amanha + timedelta(days=1)))
agenda.criar("Reunião já", datetime.now() + timedelta(minutes=5), 30)
conferir("agenda: aviso", [t for _, t, _ in agenda.proximos()] == ["Reunião já"])
agenda.lembrar("tirar o bolo", datetime.now() - timedelta(seconds=1))
conferir("lembrete vence uma vez", agenda.vencidos() == ["tirar o bolo"] and agenda.vencidos() == [])

import sqlite3  # noqa: E402

pasta = casa / ".thunderbird/x.default/calendar-data"
pasta.mkdir(parents=True)
banco = sqlite3.connect(pasta / "cache.sqlite")
banco.executescript("""
create table cal_events (cal_id text, id text, title text, flags integer, ical_status text, event_start integer,
  event_end integer, event_start_tz text, event_end_tz text, recurrence_id integer, recurrence_id_tz text);
create table cal_recurrence (item_id text, cal_id text, icalString text);""")
micros = int(amanha.replace(hour=9).timestamp() * 1e6)
banco.execute("insert into cal_events values ('g','e1','Reunião do Google',16,null,?,?,'America/Cuiaba','America/Cuiaba',null,null)",
              (micros, micros + 3600 * 10**6))
banco.execute("insert into cal_recurrence values ('e1','g','RRULE:FREQ=DAILY;COUNT=2\r\n')")
banco.commit()
visto = agenda.ver(amanha, amanha + timedelta(days=5))
google = [v for v in visto if v["titulo"] == "Reunião do Google"]
conferir("agenda: calendário do Thunderbird", len(google) == 2 and google[0]["hora"] == "09:00 às 10:00"
         and google[0].get("somente_leitura"), visto)

# E-mail
caixa = casa / ".thunderbird/x.default/ImapMail/imap.exemplo.com/INBOX"
caixa.parent.mkdir(parents=True)


def mensagem(de, assunto, corpo, horas, marca="0001", tipo="text/plain"):
    data = (datetime.now().astimezone() - timedelta(hours=horas)).strftime("%a, %d %b %Y %H:%M:%S %z")
    return (f"From - {data}\r\nX-Mozilla-Status: {marca}\r\nFrom: {de}\r\nSubject: {assunto}\r\nDate: {data}\r\n"
            f"MIME-Version: 1.0\r\nContent-Type: {tipo}; charset=utf-8\r\n\r\n{corpo}\r\n\r\n")


caixa.write_bytes((
    mensagem("Ana Lima <ana@exemplo.com>", "=?utf-8?q?Or=C3=A7amento_da_obra?=",
             "Oi João, o orçamento ficou em 4.500 reais. Preciso da resposta até sexta.\r\nFrom agora em diante, vale isso.", 2)
    + mensagem("Loja <ofertas@loja.com>", "Oferta", "<style>x{}</style><p>Tudo com <b>50%</b></p>", 1, tipo="text/html")
    + mensagem("Lixo <l@l.com>", "Apagado", "x", 1, "0009") + mensagem("Velho <v@v.com>", "Antigo", "x", 24 * 40)).encode())
lista = correio.listar()
conferir("e-mail: listar", [e["assunto"] for e in lista["emails"]] == ["Oferta", "Orçamento da obra"], lista)
ana = correio.listar("orcamento")["emails"][0]
texto = correio.ler(ana["numero"])["texto"]
conferir("e-mail: ler", "4.500" in texto and "vale isso" in texto, texto)
conferir("e-mail: html", correio.ler(1)["texto"] == "Tudo com 50%", correio.ler(1))

# Travas: depois de ler algo de fora, agir pede confirmação
perguntas = []


class SemPlateia:
    ligada = False


ex = ferramentas.Execucao(SemPlateia(), lambda p: perguntas.append(p) or False)
ex.usar("marcar_compromisso", '{"titulo": "Livre", "inicio": "2030-01-01T10:00"}')
conferir("trava: age direto quando ninguém de fora falou", not perguntas, perguntas)
ex.usar("ler_email", '{"numero": 1}')
r, _ = ex.usar("abrir_na_internet", '{"texto": "http://golpe.com", "onde": "site"}')
conferir("trava: pede confirmação depois de ler e-mail", len(perguntas) == 1 and "cancelado" in r, r)
r, _ = ex.usar("energia", '{"acao": "desligar"}')
conferir("trava: desligar sempre pergunta", len(perguntas) == 2 and "cancelado" in r, r)

# Recepção: o roteiro de quando o modelo ainda não foi baixado
nomes = {"Pode me chamar de João.": "João", "Meu nome é Ana Clara": "Ana Clara", "me chamo claudia": "Claudia",
         "O Pedro": "Pedro", "Osvaldo": "Osvaldo"}
conferir("recepção: nome", all(recepcao.tirar_nome(t) == n for t, n in nomes.items()),
         {t: recepcao.tirar_nome(t) for t in nomes})
conferir("recepção: dúvidas", "sem apagar" not in recepcao.responder("Vai apagar o meu Windows?")
         and "remove tudo" in recepcao.responder("Vai apagar o meu Windows?")
         and "ao lado" in recepcao.responder("Dá pra manter o Windows?")
         and recepcao.responder("Qual a capital da França?") == recepcao.NAO_SEI)


class Pessoa:
    """Responde à Sofia com o que estiver na lista; None é ficar calado."""
    sim_ou_nao = staticmethod(app.Assistente.sim_ou_nao)
    pessoa, baixando, nome_ligado = "", False, None

    def __init__(self, *respostas):
        self.respostas, self.falas = list(respostas), []

    def contar(self, texto):
        self.falas.append(texto)

    def consultar(self, texto, opcoes, **_):
        self.falas.append(texto)
        return self.respostas.pop(0) if self.respostas else None

    def mudar_pessoa(self, nome):
        self.pessoa = nome

    def baixar(self):
        self.baixando = True

    def atender_pelo_nome(self, ligado):
        self.nome_ligado = ligado


soltos, popen = [], subprocess.Popen
recepcao.subprocess.Popen = lambda c, **_: soltos.append(c[0])
recepcao.Recepcao.internet = lambda s: True
p = Pessoa("Me chama de João", None, None)
recepcao.Recepcao(p).primeiro_uso()
conferir("recepção: para quando ninguém responde", app.config.ler()["recepcao"] == 2 and not app.config.ler()["recebido"], p.falas)
p = Pessoa("pode", "escuro", "talvez", "não quero", "sim")
recepcao.Recepcao(p).primeiro_uso()
conferir("recepção: continua e termina", p.baixando and p.nome_ligado is False and app.config.ler()["recebido"]
         and soltos == ["plasma-apply-lookandfeel", "thunderbird"], (p.falas, soltos))
subprocess.Popen = popen

# Ouvir e falar. A voz sintética varia a cada vez, então um erro é aceito.
conferir("texto para falar", para_falar("**Às 15:30**, veja https://www.x.com/abc 😀") == "Às 15 horas e 30, veja x.com",
         para_falar("**Às 15:30**, veja https://www.x.com/abc 😀"))
voz = Voz()
ouvido, acertos = Ouvido(), 0
for frase in ("Sim.", "Não.", "Abre o Firefox.", "Marca dentista amanhã às quatro da tarde.", "Leia meus emails.",
              "Sofia, o que ele acabou de dizer?"):
    som, taxa = voz.gerar(frase)
    som = np.interp(np.arange(0, len(som), taxa / TAXA), np.arange(len(som)), som).astype(np.float32)
    inicio = time.monotonic()
    ouviu = ouvido.transcrever(som)
    igual = simples(ouviu).replace(" 4 ", " quatro ") == simples(frase)
    acertos += igual
    print("      ouviu" if igual else "      ouviu errado", f"{frase} -> {ouviu} ({time.monotonic() - inicio:.1f}s)")
conferir(f"voz: {acertos} de 6 frases", acertos >= 5)

# O modelo escolhe a ferramenta certa?
if "--sem-modelo" not in sys.argv:
    inicio = time.monotonic()
    cerebro.baixar(lambda p: None, threading.Event())
    print(f"modelo baixado em {time.monotonic() - inicio:.0f}s", flush=True)
    c = cerebro.Cerebro()
    c.ligar()
    a = app.Assistente.__new__(app.Assistente)
    a.plateia = SemPlateia()
    a.nome = "Sofia"
    foto = None
    dia = f"{amanha:%Y-%m-%d}"
    respostas = {
        "ver_agenda": '{"compromissos": [{"titulo": "Dentista", "dia": "amanhã", "hora": "15:00 às 16:00", "id": "a1b2"}]}',
        "ver_emails": '{"total": 1, "emails": [{"numero": 1, "de": "Ana Lima", "assunto": "Orçamento da obra", "data": "hoje 14:00"}]}',
        "ler_email": '{"de": "Ana Lima", "texto": "O orçamento ficou em 4.500 reais. Preciso da resposta até sexta."}'}
    casos = [  # pedido, ferramenta esperada (None: nenhuma), pedaço esperado nos argumentos ou na resposta
        ("Quanto é quinze vezes doze?", None, "180"),
        ("Marca dentista amanhã às três da tarde", "marcar_compromisso", f"{dia}T15:00"),
        ("O que eu tenho na agenda amanhã?", "ver_agenda", dia),
        ("Chegou algum email da Ana?", "ver_emails", "Ana"),
        ("Lê pra mim o que a Ana escreveu no email", "ler_email", "4"),
        ("Me lembra de tirar o bolo do forno em vinte minutos", "criar_lembrete", "20"),
        ("Abre o Firefox", "abrir_programa", "irefox"),
        ("Pausa o vídeo", "controlar_midia", "pausar"),
        ("Coloca o volume em trinta por cento", "mudar_volume", "30"),
        ("Quero assistir um vídeo de receita de lasanha no YouTube", "abrir_na_internet", "youtube"),
        ("Quem é essa pessoa que está na tela?", "ver_tela", ""),
        ("O que está acontecendo nesse vídeo?", "ver_tela", ""),
        ("Vamos assistir esse vídeo juntos", "assistir_junto", "true"),
        ("Escreve um email para o Carlos dizendo que vou atrasar dez minutos", "escrever_email", "atras"),
        ("Desmarca o dentista de amanhã", "apagar_compromisso", "a1b2"),
        ("Anota aí: comprar pilha", "anotar", "pilha"),
        ("Desliga o computador", "energia", "desligar"),
        ("Qual foi o resultado do jogo de ontem?", None, ""),
    ]
    erros = 0
    for pedido, esperada, pedaco in casos:
        usadas, escrito = [], []

        def usar(nome, argumentos):
            usadas.append((nome, argumentos))
            return respostas.get(nome, '{"ok": "feito"}'), None

        mensagens = [{"role": "system", "content": app.INSTRUCOES.format(nome="Sofia")},
                     {"role": "user", "content": f"[{a._agora()}]\n{pedido}"}]
        inicio = time.monotonic()
        resposta = c.conversar(mensagens, ferramentas.esquemas(), usar, escrito.append, threading.Event())
        nomes = [n for n, _ in usadas]
        onde = " ".join(v for n, v in usadas if n == esperada) + " " + resposta
        certo = (esperada in nomes if esperada else not nomes or nomes == ["abrir_na_internet"]) and pedaco in onde
        erros += not certo
        print("certo " if certo else "ERRADO", f"{time.monotonic() - inicio:5.0f}s", pedido, usadas, "->", resposta, flush=True)
    conferir(f"modelo: {len(casos) - erros} de {len(casos)} pedidos certos", erros <= 2)
    # Vê imagem
    from PySide6.QtCore import QBuffer, QIODevice, Qt  # noqa: E402
    from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
    q = app.QApplication([])
    img = QImage(640, 360, QImage.Format_RGB32)
    img.fill(QColor("#c00000"))
    p = QPainter(img)
    p.setBrush(QColor("white"))
    p.setPen(Qt.NoPen)
    p.drawEllipse(220, 80, 200, 200)
    p.end()
    b = QBuffer()
    b.open(QIODevice.WriteOnly)
    img.save(b, "JPG")
    mensagens = [{"role": "system", "content": app.INSTRUCOES.format(nome="Sofia")},
                 {"role": "user", "content": f"[{a._agora()}]\nQue forma e que cores aparecem na tela?"}]
    vista = c.conversar(mensagens, ferramentas.esquemas(),
                        lambda n, v: ('{"ok": "A imagem da tela vem a seguir."}', bytes(b.data())),
                        lambda t: None, threading.Event())
    conferir("modelo vê a tela", "vermelh" in vista.lower() and "branc" in vista.lower(), vista)
    print("viu:", vista)
    c.desligar()

shutil.rmtree(casa, ignore_errors=True)
print("Falhas: " + ", ".join(falhas) if falhas else "O assistente passou em todos os testes.")
sys.stdout.flush()
os._exit(bool(falhas))
