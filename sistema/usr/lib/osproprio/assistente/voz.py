"""Ouvir e falar, tudo neste computador."""
import queue
import re
import subprocess
import sys
import threading
import unicodedata
import wave

import numpy as np

import config

sys.path.insert(0, "/usr/lib/osproprio/python")
import sherpa_onnx  # noqa: E402

TAXA = 16000
DORA = 42  # voz feminina brasileira do Kokoro (pf_dora)
PAUSA = np.zeros(int(TAXA * 0.3), np.float32)
# Palavras que o reconhecimento deve preferir
PALAVRAS = ["Abre o Firefox", "Firefox", "Abre a Steam", "Steam", "Thunderbird", "Discord",
            "YouTube", "Spotify", "emails", "Sim", "Não"]


def gravador(monitor=False):
    """Som do microfone ou, com monitor, o que está tocando no computador."""
    return subprocess.Popen(
        ["parec", "-d", "@DEFAULT_MONITOR@" if monitor else "@DEFAULT_SOURCE@", "--raw",
         "--format=s16le", f"--rate={TAXA}", "--channels=1", "--latency-msec=60",
         "--client-name=Assistente"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)


def amostras(dados):
    return np.frombuffer(dados, np.int16).astype(np.float32) / 32768


def simples(texto):
    """Minúsculas, sem acento nem pontuação."""
    sem = unicodedata.normalize("NFD", texto.lower())
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in sem if not unicodedata.combining(c))))


class Ouvido:
    def __init__(self):
        self.trava = threading.Lock()
        self.reconhecedor = None

    def carregar(self):
        with self.trava:
            if self.reconhecedor:
                return
            pasta = config.VOZ / "ouvido"
            nome = config.ler()["nome"]
            palavras = config.TEMPORARIOS / "osproprio-assistente-palavras.txt"
            palavras.write_text("\n".join([nome, f"Oi {nome}", *PALAVRAS]) + "\n")
            reconhecedor = sherpa_onnx.OfflineRecognizer.from_transducer(
                encoder=str(pasta / "encoder.int8.onnx"), decoder=str(pasta / "decoder.int8.onnx"),
                joiner=str(pasta / "joiner.int8.onnx"), tokens=str(pasta / "tokens.txt"),
                num_threads=4, model_type="nemo_transducer", decoding_method="modified_beam_search",
                hotwords_file=str(palavras), hotwords_score=3.0, modeling_unit="bpe",
                bpe_vocab=str(pasta / "bpe.vocab"))
            with wave.open(str(config.VOZ / "em-portugues.wav")) as w:
                fala = amostras(w.readframes(w.getnframes()))
            self.introducao = np.concatenate([PAUSA, fala, PAUSA])
            self.reconhecedor = reconhecedor

    def _decodificar(self, *partes):
        fluxo = self.reconhecedor.create_stream()
        fluxo.accept_waveform(TAXA, np.concatenate([*partes, PAUSA, PAUSA]))
        with self.trava:
            self.reconhecedor.decode_stream(fluxo)
        return fluxo.result.text

    def transcrever(self, som, portugues=True):
        """O modelo adivinha o idioma e erra em frases curtas: "Pode" vira palavra russa. Ouvir
        antes "Em português" (em-portugues.wav) resolve quase sempre; isso é cortado do texto."""
        self.carregar()
        if portugues:
            partes = re.split(r"portugu[eê]s\W*", self._decodificar(self.introducao, som), maxsplit=1, flags=re.I)
            texto = partes[-1].strip(" .,") if len(partes) > 1 else ""
            if texto:
                return texto
        texto = self._decodificar(PAUSA, som).strip()
        return "" if portugues and re.search("[\u0370-\u04ff]", texto) else texto

    def frases(self, parar, espera=None, nivel=lambda v: None):
        """Entrega o som de cada frase dita, até `parar` ou `espera` segundos de silêncio."""
        c = sherpa_onnx.VadModelConfig()
        c.silero_vad.model = str(config.VOZ / "silero_vad.onnx")
        c.silero_vad.min_silence_duration = 0.8
        c.silero_vad.max_speech_duration = 25
        c.silero_vad.min_speech_duration = 0.1  # um "sim" dura uns 0,3 s
        c.sample_rate = TAXA
        detector = sherpa_onnx.VoiceActivityDetector(c, buffer_size_in_seconds=40)
        bloco, calado, processo = 512, 0, gravador()
        try:
            while not parar.is_set():
                dados = processo.stdout.read(bloco * 2)
                if len(dados) < bloco * 2:
                    raise RuntimeError("Não consegui usar o microfone.")
                som = amostras(dados)
                nivel(float(min(1, np.sqrt(np.mean(som ** 2)) * 8)))
                detector.accept_waveform(som)
                calado = 0 if detector.is_speech_detected() else calado + bloco / TAXA
                while not detector.empty():
                    frase = np.array(detector.front.samples, np.float32)
                    detector.pop()
                    yield frase
                if espera and calado > espera:
                    return
        finally:
            processo.kill()
            processo.wait()


HORA = re.compile(r"\b(\d{1,2})(?:h|:)(\d{2})\b")


def para_falar(texto):
    """Tira do texto o que não se lê em voz alta."""
    texto = re.sub(r"```.*?```", " ", texto, flags=re.S)
    texto = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", texto)
    texto = re.sub(r"https?://(?:www\.)?([^\s/]+)\S*", r"\1", texto)
    texto = HORA.sub(lambda m: f"{int(m[1])} horas" + (f" e {int(m[2])}" if int(m[2]) else ""), texto)
    texto = re.sub(r"[*_`#]+|^\s*[-•>]\s+", "", texto.replace("|", " "), flags=re.M)
    texto = "".join(c for c in texto if unicodedata.category(c) not in ("So", "Cs", "Co", "Cn"))
    return " ".join(texto.split())


class Voz:
    """Fala frase por frase, enquanto a resposta ainda está sendo escrita."""

    def __init__(self):
        self.fila = queue.Queue()
        self.calada = threading.Event()
        self.sintetizador = None
        self.trava = threading.Lock()
        self.saida = None
        threading.Thread(target=self._laco, daemon=True).start()

    def gerar(self, texto):
        with self.trava:
            if not self.sintetizador:
                pasta = config.VOZ / "voz"
                kokoro = sherpa_onnx.OfflineTtsKokoroModelConfig(
                    model=str(pasta / "model.onnx"), voices=str(pasta / "voices.bin"),
                    tokens=str(pasta / "tokens.txt"), data_dir=str(pasta / "espeak-ng-data"), lang="pt-br")
                self.sintetizador = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(
                    model=sherpa_onnx.OfflineTtsModelConfig(kokoro=kokoro, num_threads=4)))
            som = self.sintetizador.generate(texto, sid=DORA, speed=1.0)
        return np.array(som.samples, np.float32), som.sample_rate

    def dizer(self, texto):
        texto = para_falar(texto)
        if re.search(r"\w", texto):
            self.calada.clear()
            self.fila.put(texto)

    def calar(self):
        self.calada.set()
        try:
            while True:
                self.fila.get_nowait()
                self.fila.task_done()
        except queue.Empty:
            pass
        saida = self.saida
        if saida:
            saida.kill()

    def esperar(self):
        self.fila.join()

    def _laco(self):
        while True:
            texto = self.fila.get()
            try:
                if not self.calada.is_set():
                    self._tocar(*self.gerar(texto))
            except Exception as erro:
                print("voz:", erro, file=sys.stderr)
            finally:
                self.fila.task_done()

    def _tocar(self, som, taxa):
        dados = (np.clip(som, -1, 1) * 32767).astype(np.int16).tobytes()
        self.saida = subprocess.Popen(
            ["pacat", "--raw", "--format=s16le", f"--rate={taxa}", "--channels=1",
             "--client-name=Assistente"], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if self.calada.is_set():
            self.saida.kill()
        try:
            self.saida.communicate(dados)
        except BrokenPipeError:
            pass
        self.saida = None
