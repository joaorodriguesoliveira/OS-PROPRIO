"""O modelo de linguagem: baixar uma vez, ligar quando precisa e conversar."""
import base64
import ctypes
import hashlib
import json
import os
import secrets
import shutil
import signal
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request

import config

# Qwen3.5 4B (Apache-2.0): entende português, usa ferramentas, vê imagens e cabe em 6 GB de vídeo
FONTE = "https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve"
MODELO, OLHOS = "Qwen3.5-4B-Q4_K_M.gguf", "mmproj-F16.gguf"
ARQUIVOS = [
    (MODELO, "720bb031aae5488eae5d6a78768e6d826662b2ae",
     "00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4"),
    (OLHOS, "b2413f923af33948a30ef771cdac7bc0f253bc97",
     "cd88edcf8d031894960bb0c9c5b9b7e1fea6ebee02b9f7ce925a00d12891f864"),
]
TAMANHO = 3_420_000_000
DESCANSO = 300  # segundos parado até devolver a memória de vídeo
RODADAS = 8     # usos de ferramenta seguidos em uma resposta


class Cancelado(Exception):
    pass


def instalado():
    return all((config.DADOS / nome).exists() for nome, *_ in ARQUIVOS)


def baixar(progresso, cancelar):
    """Baixa o que falta, continuando de onde parou, e confere cada arquivo."""
    config.DADOS.mkdir(parents=True, exist_ok=True)
    parciais = [config.DADOS / (nome + ".parte") for nome, *_ in ARQUIVOS]
    ja = sum(p.stat().st_size for p in config.DADOS.glob("*.gguf*"))
    if shutil.disk_usage(config.DADOS).free < TAMANHO - ja + 1_000_000_000:
        raise RuntimeError("Falta espaço: preciso de 4,5 GB livres. No pendrive isso não cabe; instale o sistema antes.")
    pronto = 0
    for (nome, versao, soma), parte in zip(ARQUIVOS, parciais):
        final = config.DADOS / nome
        if final.exists():
            pronto += final.stat().st_size
            continue
        tem = parte.stat().st_size if parte.exists() else 0
        pedido = urllib.request.Request(f"{FONTE}/{versao}/{nome}", headers={"Range": f"bytes={tem}-"})
        try:
            with urllib.request.urlopen(pedido, timeout=30) as resposta:
                if resposta.status != 206:
                    tem = 0
                with open(parte, "ab" if tem else "wb") as arquivo:
                    while bloco := resposta.read(1 << 20):
                        arquivo.write(bloco)
                        tem += len(bloco)
                        progresso(min(0.99, (pronto + tem) / TAMANHO))
                        if cancelar.is_set():
                            raise Cancelado
        except urllib.error.HTTPError as erro:
            if erro.code != 416:  # 416: já estava inteiro
                raise
        with open(parte, "rb") as arquivo:
            if hashlib.file_digest(arquivo, "sha256").hexdigest() != soma:
                parte.unlink()
                raise RuntimeError("O arquivo baixado veio com erro. Tente baixar de novo.")
        parte.rename(final)
        pronto += final.stat().st_size
    progresso(1.0)


def _morrer_junto():
    ctypes.CDLL(None).prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG


class Cerebro:
    def __init__(self):
        self.processo = None
        self.usado = 0
        self.trava = threading.Lock()
        threading.Thread(target=self._descansar, daemon=True).start()

    def _descansar(self):
        while True:
            time.sleep(15)
            with self.trava:
                if self.processo and time.monotonic() - self.usado > DESCANSO:
                    self._desligar()

    def _desligar(self):
        if self.processo:
            self.processo.terminate()
            self.processo.wait()
            self.processo = None

    def desligar(self):
        with self.trava:
            self._desligar()

    def ligar(self):
        """Liga o modelo, se preciso, e espera ele responder."""
        with self.trava:
            self.usado = time.monotonic()
            if self.processo and self.processo.poll() is None:
                return
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                self.porta = s.getsockname()[1]
            self.chave = secrets.token_hex(16)
            registro = open(config.DADOS / "modelo.log", "w")
            # Só este computador alcança o modelo, e só com a chave desta execução.
            # O processo nasce em uma thread que vive até o fim, por causa do PDEATHSIG.
            comando = [str(config.LLAMA), "-m", str(config.DADOS / MODELO), "--mmproj", str(config.DADOS / OLHOS),
                       "--host", "127.0.0.1", "--port", str(self.porta), "-c", "16384", "-np", "1",
                       "--reasoning", "off", "--image-max-tokens", "1024", "--offline", "--no-webui"]
            pronto = threading.Event()

            def cuidar():
                self.processo = subprocess.Popen(comando, stdout=registro, stderr=registro, stdin=subprocess.DEVNULL,
                                                 env=os.environ | {"LLAMA_API_KEY": self.chave},
                                                 preexec_fn=_morrer_junto)
                pronto.set()
                self.processo.wait()

            threading.Thread(target=cuidar, daemon=True).start()
            pronto.wait()
            limite = time.monotonic() + 180
            while time.monotonic() < limite and self.processo.poll() is None:
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{self.porta}/health", timeout=2):
                        self.usado = time.monotonic()
                        return
                except OSError:
                    time.sleep(0.2)
            self._desligar()
            raise RuntimeError("O modelo não ligou. O motivo está em " + registro.name)

    def _pedir(self, mensagens, ferramentas, ao_escrever, cancelar):
        corpo = {"messages": mensagens, "tools": ferramentas, "stream": True, "max_tokens": 900,
                 "temperature": 0.4, "top_p": 0.8, "top_k": 20, "cache_prompt": True}
        pedido = urllib.request.Request(
            f"http://127.0.0.1:{self.porta}/v1/chat/completions", json.dumps(corpo).encode(),
            {"Content-Type": "application/json", "Authorization": f"Bearer {self.chave}"})
        texto, chamadas = "", {}
        with urllib.request.urlopen(pedido, timeout=300) as resposta:
            for linha in resposta:
                self.usado = time.monotonic()
                if cancelar.is_set():
                    raise Cancelado
                if not linha.startswith(b"data: ") or linha.startswith(b"data: [DONE]"):
                    continue
                dados = json.loads(linha[6:])
                if "error" in dados:
                    raise RuntimeError(str(dados["error"].get("message", dados["error"])))
                delta = dados["choices"][0]["delta"] if dados.get("choices") else {}
                if delta.get("content"):
                    texto += delta["content"]
                    ao_escrever(delta["content"])
                for c in delta.get("tool_calls") or []:
                    atual = chamadas.setdefault(c["index"], {"id": "", "name": "", "arguments": ""})
                    atual["id"] = c.get("id") or atual["id"]
                    for campo in ("name", "arguments"):
                        atual[campo] += c.get("function", {}).get(campo) or ""
        return texto, list(chamadas.values())

    def conversar(self, mensagens, ferramentas, usar, ao_escrever, cancelar):
        """Responde e usa ferramentas. `usar(nome, argumentos)` devolve (resultado, imagem ou None)."""
        self.ligar()
        for rodada in range(RODADAS):
            # Na última rodada fica sem ferramentas, para sempre terminar em resposta
            texto, chamadas = self._pedir(mensagens, ferramentas if rodada < RODADAS - 1 else [], ao_escrever, cancelar)
            mensagem = {"role": "assistant", "content": texto}
            if chamadas:
                mensagem["tool_calls"] = [
                    {"id": c["id"], "type": "function",
                     "function": {"name": c["name"], "arguments": c["arguments"] or "{}"}} for c in chamadas]
            mensagens.append(mensagem)
            if not chamadas:
                return texto
            imagens = []
            for c in chamadas:
                if cancelar.is_set():
                    raise Cancelado
                resultado, imagem = usar(c["name"], c["arguments"])
                mensagens.append({"role": "tool", "tool_call_id": c["id"], "content": resultado})
                if imagem:
                    imagens.append(imagem)
            if imagens:
                mensagens.append({"role": "user", "content": [
                    {"type": "text", "text": "[Imagem da tela pedida pela ferramenta]"},
                    *({"type": "image_url", "image_url": {
                        "url": "data:image/jpeg;base64," + base64.b64encode(i).decode()}} for i in imagens)]})
            ao_escrever("\n")
        return ""
