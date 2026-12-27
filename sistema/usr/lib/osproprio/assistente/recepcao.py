"""A Sofia recebe a pessoa: no pendrive, acompanha a instalação; no primeiro uso, configura o sistema.

Nessa hora o modelo de linguagem ainda não foi baixado. Por isso a conversa aqui é um roteiro, com
respostas prontas às dúvidas comuns. A voz e o reconhecimento de fala já vêm no sistema.
"""
import os
import pwd
import re
import subprocess
import threading
import time
from pathlib import Path

import cerebro
import config
from voz import simples

ETAPA = Path("/run/osproprio-instalador")   # escrito pela lateral do instalador
SUCESSO = Path("/run/osproprio-instalado")  # escrito no fim de uma instalação que deu certo
INSTALAR, CONCLUIR = 6, 7
ETAPAS = {
    0: "Este é o instalador, e eu acompanho você em cada etapa. O idioma já está em português. Clique em Próximo.",
    1: "Escolha a cidade mais perto de você, para o relógio ficar certo. Depois, Próximo.",
    2: "Confira o teclado. Escreva algo com acento e cedilha no campo de teste. Se sair certo, siga em frente.",
    3: "Esta é a etapa mais importante. Apagar disco remove tudo do disco escolhido, inclusive o Windows. "
       "Confira se é o disco certo e se você tem cópia dos seus arquivos. Se tiver dúvida, me pergunte.",
    4: "Agora escreva seu nome e crie uma senha. Não me diga a senha em voz alta, só digite. "
       "Guarde bem, porque você vai usar sempre.",
    5: "Última conferência. Quando você clicar em Instalar, o disco começa a mudar e não dá para voltar atrás.",
    INSTALAR: "Pronto, estou instalando. Leva alguns minutos. Não desligue o computador nem tire o pendrive.",
}
CURIOSIDADES = [
    "Enquanto isso, uma dica: a tecla Windows faz o papel da Command do Mac. Windows com C copia, e com V cola.",
    "Para abrir qualquer programa, aperte Windows e Espaço e escreva o nome dele.",
    "A Steam já vem instalada. Muitos jogos de Windows rodam por ela.",
    "Depois da instalação eu apareço de novo, para a gente terminar de configurar juntos.",
    "Continuo instalando. Pode deixar comigo.",
]
# Palavras da pergunta (sem acento) e a resposta. Vale a primeira em que alguma expressão aparece.
DUVIDAS = [
    (r"manter|os dois|junto|dual|ao lado|sem apagar|nao apag",
     "Dá para manter o Windows se aparecer a opção Instalar ao lado. Ela divide o disco entre os dois. "
     "Mesmo assim, faça antes uma cópia dos seus arquivos."),
    (r"apaga|perd|windows|meus arquivos|backup|copia",
     "A opção Apagar disco remove tudo do disco escolhido, inclusive o Windows e seus arquivos. "
     "Sem cópia, não tem volta. Se faltar a cópia, cancele, faça e volte depois."),
    (r"particao|particoes|disco|\bssd\b|\bhd\b",
     "Se o computador vai ter só o OS Próprio, escolha Apagar disco. Confira o nome e o tamanho para não apagar "
     "o disco errado. A divisão manual é para quem já sabe usar."),
    (r"cripto|proteg",
     "Criptografar protege seus arquivos se roubarem o computador. Em troca, ele pede mais uma senha ao ligar. "
     "Se você esquecer essa senha, perde tudo."),
    (r"senha", "Escolha uma senha que você lembre, com pelo menos quatro letras ou números. Digite, não fale em voz alta."),
    (r"tempo|demora|minutos|falta muito", "Costuma levar de dez a trinta minutos, dependendo do disco e do pendrive."),
    (r"internet|wi ?fi|rede", "A instalação não precisa de internet. Para conectar, clique no ícone de rede na barra de cima."),
    (r"cancel|desist|parar|sair", "Para desistir, clique em Cancelar. Até a etapa Resumo, nada muda no disco."),
    (r"jogo|steam|placa|nvidia", "A Steam e o driver da NVIDIA já vêm no sistema. É só entrar na sua conta depois."),
    (r"quem e voce|seu nome|voce faz", "Eu sou a Sofia, sua assistente. Ajudo na instalação e, depois, com agenda, "
     "e-mails, vídeos e programas."),
]
NAO_SEI = ("Essa eu ainda não sei responder. Depois de instalar, eu baixo minha inteligência e converso sobre "
           "qualquer assunto.")
DEPOIS = r"\b(depois|agora nao|pular?|mais tarde|outra hora)\b"


def no_pendrive():
    return "boot=live" in Path("/proc/cmdline").read_text().split()


def responder(texto):
    t = simples(texto)
    return next((r for padrao, r in DUVIDAS if re.search(padrao, t)), NAO_SEI)


def nome_da_conta():
    inteiro = pwd.getpwuid(os.getuid()).pw_gecos.split(",")[0].strip()
    return inteiro.split()[0] if inteiro else ""


def tirar_nome(texto):
    """'Pode me chamar de João' vira 'João'."""
    texto = re.sub(r"(?i)^\W*(?:(?:oi|olá|é|eu|sou|o|a|pode|me|chama|chame|chamar|chamo|de|meu|nome|quero|que|você|sofia|pra|por)\b\W*)+",
                   "", texto).strip(" .,!?")
    return " ".join(p[:1].upper() + p[1:] for p in texto.split()[:2])


def _etapa():
    for _ in range(3):
        try:
            return int(ETAPA.read_text())
        except OSError:
            return None
        except ValueError:  # pego no meio da escrita
            time.sleep(0.05)
    return None


def _instalador_aberto():
    return subprocess.run(["pgrep", "-x", "calamares"], capture_output=True).returncode == 0


class Recepcao:
    """`eu` é o Assistente: fala, ouve e mostra. `eu.consultar` devolve o texto dito, clicado ou digitado."""

    def __init__(self, eu):
        self.eu = eu

    def atender(self):
        self.instalacao() if no_pendrive() else self.primeiro_uso()

    # No pendrive

    def instalacao(self):
        if not _instalador_aberto():
            r = self.eu.consultar("Oi! Eu sou a Sofia, sua assistente. Você quer instalar o OS Próprio neste "
                                  "computador ou só experimentar por enquanto?", ["Instalar", "Só experimentar"])
            while r is not None and not re.search(r"instal|experiment|teste|testar", simples(r)):
                inicio = "" if self.eu.sim_ou_nao(r) is not None else responder(r) + " "
                r = self.eu.consultar(inicio + "Quer instalar ou só experimentar?", ["Instalar", "Só experimentar"])
            if r is None or not re.search(r"\binstal", simples(r)) or re.search(r"\bnao\b", simples(r)):
                self.eu.contar("Fique à vontade para explorar. Nada muda no seu computador. Quando quiser instalar, "
                               "clique na bola azul lá em cima e fale comigo.")
                return
            subprocess.run(["sudo", "-n", "rm", "-f", str(ETAPA), str(SUCESSO)])
            subprocess.Popen(["instalar-osproprio"], start_new_session=True)
            self.eu.contar("Ótimo! Estou abrindo o instalador.")
        self.acompanhar()

    def acompanhar(self):
        """Fala a cada etapa nova e, entre uma e outra, ouve as dúvidas."""
        limite = time.monotonic() + 60
        while _etapa() is None or not _instalador_aberto():
            if time.monotonic() > limite:
                self.eu.contar("O instalador não abriu. Tente pelo ícone Instalar o OS Próprio, na área de trabalho.")
                return
            self.eu.dormir(0.5)
        dita, dicas = None, list(CURIOSIDADES)
        fim = threading.Event()

        def vigiar():  # a pessoa avançou: para de falar e de ouvir
            vezes = 0
            while not fim.wait(0.3):
                vezes = vezes + 1 if _etapa() != dita or not _instalador_aberto() else 0
                if vezes >= 2:  # na primeira, `dita` pode estar só atrasada
                    self.eu.interromper_fala()
        threading.Thread(target=vigiar, daemon=True).start()
        try:
            while _instalador_aberto():
                atual = _etapa()
                texto = ""
                if atual != dita:
                    if atual == CONCLUIR:
                        fim.set()
                        self.eu.contar(
                            "Terminei! Marque Reiniciar agora, clique em Concluído e tire o pendrive quando a tela "
                            "apagar. Eu espero você do outro lado." if SUCESSO.exists() else
                            "A instalação parou com um erro. A mensagem está na tela. Tire uma foto dela antes de fechar.")
                        return
                    texto, dita = ETAPAS.get(atual, ""), atual
                elif atual == INSTALAR and dicas:
                    texto = dicas.pop(0)
                duvida = self.eu.consultar(texto, [], espera=40, mudou=lambda: _etapa() != dita)
                while duvida and _etapa() == dita:
                    de_novo = re.search(r"repet|de novo|nao entendi|como e", simples(duvida))
                    duvida = self.eu.consultar(ETAPAS.get(dita, "") if de_novo else responder(duvida), [], espera=40,
                                               mudou=lambda: _etapa() != dita)
        finally:
            fim.set()
        self.eu.contar("Você fechou o instalador. Quando quiser continuar, clique na bola azul e fale comigo.")

    # No sistema instalado, na primeira entrada

    def primeiro_uso(self):
        passos = [self.apresentar, self.internet, self.inteligencia, self.visual, self.pelo_nome, self.correio]
        feitos = config.ler()["recepcao"]
        if feitos:
            self.eu.contar("Oi de novo! Vamos continuar de onde paramos.")
        for i, passo in enumerate(passos):
            if i < feitos:
                continue
            if passo() is None:
                self.eu.contar("Tudo bem, paramos por aqui. Quando quiser continuar, aperte Windows, Shift e Espaço.")
                return
            config.mudar(recepcao=i + 1)
        config.mudar(recebido=True)
        falta = "" if cerebro.instalado() else (
            " Assim que o download terminar, eu aviso e a gente conversa de verdade." if self.eu.baixando else
            " Para conversar comigo de verdade, só falta baixar minha inteligência.")
        self.eu.contar(f"Está tudo pronto, {self.eu.pessoa or 'pode começar'}! Para falar comigo, aperte Windows, "
                       f"Shift e Espaço, ou clique na bola azul.{falta}")

    def sim_ou_nao(self, pergunta):
        """True, False ou None, se a pessoa não respondeu."""
        for texto in (pergunta, "Diga sim ou não, ou clique em um dos botões."):
            r = self.eu.consultar(texto, ["Sim", "Agora não"], mostrar=pergunta)
            if r is None:
                return None
            decisao = self.eu.sim_ou_nao(r)
            if re.search(DEPOIS, simples(r)):
                return False
            if decisao is not None:
                return decisao
        return None

    def apresentar(self):
        conta = nome_da_conta()
        r = self.eu.consultar("Oi! Eu sou a Sofia, sua assistente. Vou configurar o computador com você, é rapidinho. "
                              "Como você quer que eu te chame?", [conta] if conta else [])
        if r is None:
            return None
        self.eu.mudar_pessoa(tirar_nome(r) or conta)
        self.eu.contar(f"Prazer, {self.eu.pessoa}!" if self.eu.pessoa else "Prazer!")
        return True

    def internet(self):
        def ligada():
            r = subprocess.run(["nmcli", "-t", "networking", "connectivity"], capture_output=True, text=True)
            return r.stdout.strip() == "full"
        if ligada():
            return True
        fim = threading.Event()

        def vigiar():
            while not fim.wait(2):
                if ligada():
                    self.eu.interromper_fala()
                    return
        threading.Thread(target=vigiar, daemon=True).start()
        try:
            r = self.eu.consultar("Você ainda está sem internet. Clique no ícone de rede, na barra de cima, e escolha "
                                  "o seu Wi-Fi. Eu espero.", ["Pular"], espera=300, mudou=ligada)
        finally:
            fim.set()
        if ligada():
            self.eu.contar("Conectou!")
            return True
        return None if r is None else True

    def inteligencia(self):
        if cerebro.instalado() or self.eu.baixando:
            return True
        r = self.sim_ou_nao("Posso baixar minha inteligência agora? São 3,4 gigas, uma vez só. Depois eu funciono "
                            "sem internet, e nada do que você diz sai daqui.")
        if r:
            self.eu.baixar()
            self.eu.contar("Já comecei. Enquanto baixa, a gente continua.")
        return r if r is None else True

    def visual(self):
        r = self.eu.consultar("Você prefere o visual claro ou escuro?", ["Claro", "Escuro"])
        if r is None:
            return None
        escolha = re.search(r"\b(clar|escur)", simples(r))
        if escolha:
            visual = {"clar": "claro", "escur": "escuro"}[escolha[1]]
            subprocess.Popen(["plasma-apply-lookandfeel", "-a", f"org.osproprio.{visual}"], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.eu.contar(f"Visual {visual}, combinado.")
        return True

    def pelo_nome(self):
        r = self.sim_ou_nao("Quer que eu atenda quando você disser Sofia? Para isso o microfone fica aberto, mas nada "
                            "é gravado.")
        if r is not None:
            self.eu.atender_pelo_nome(r)
        return r if r is None else True

    def correio(self):
        r = self.sim_ou_nao("Por último: quer conectar seu e-mail e sua agenda? Eu abro o Thunderbird e você entra na "
                            "sua conta. Eu não vejo a sua senha.")
        if r:
            subprocess.Popen(["thunderbird"], start_new_session=True, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        return r if r is None else True
