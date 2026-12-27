"""Assistir junto: ver a tela, ouvir o que está tocando e controlar o vídeo."""
import subprocess
import threading
import time
from collections import deque

import numpy as np
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage

import config
from voz import TAXA, amostras, gravador

PEDACO = 15       # segundos por trecho transcrito
MEMORIA = 300     # segundos de conversa do vídeo que ficam guardados


def _playerctl(*args):
    r = subprocess.run(["playerctl", *args], capture_output=True, text=True, timeout=5)
    return r.stdout.strip() if r.returncode == 0 else ""


def tocando():
    """Nomes dos programas que estão tocando algo agora."""
    linhas = _playerctl("-a", "status", "--format", "{{playerInstance}}\t{{status}}").splitlines()
    return [i.split("\t")[0] for i in linhas if i.endswith("\tPlaying")]


def titulo():
    return _playerctl("metadata", "--format", "{{title}}")


def comando(nome, *args):
    subprocess.run(["playerctl", "-p", nome, *args], capture_output=True, timeout=5)


def foto_da_tela():
    destino = config.TEMPORARIOS / "osproprio-assistente-tela.png"
    destino.unlink(missing_ok=True)
    try:
        subprocess.run(["spectacle", "-b", "-n", "-m", "-o", str(destino)], capture_output=True, timeout=20)
        imagem = QImage(str(destino))
    finally:
        destino.unlink(missing_ok=True)
    if imagem.isNull():
        raise RuntimeError("Não consegui ver a tela.")
    if imagem.width() > 1280:
        imagem = imagem.scaledToWidth(1280, Qt.SmoothTransformation)
    saida = QBuffer()
    saida.open(QIODevice.WriteOnly)
    imagem.save(saida, "JPG", 85)
    return bytes(saida.data())


class Plateia:
    """Enquanto ligada, transcreve o som do vídeo. O texto fica só na memória."""

    def __init__(self, ouvido):
        self.ouvido = ouvido
        self.falas = deque()
        self.processo = None
        self.pausada = False   # quando o próprio assistente está falando
        self.trava = threading.Lock()
        self.pendente = []

    @property
    def ligada(self):
        return self.processo is not None

    def ligar(self):
        if not self.ligada:
            self.falas.clear()
            self.pendente = []
            self.processo = gravador(monitor=True)
            threading.Thread(target=self._laco, args=(self.processo,), daemon=True).start()

    def desligar(self):
        processo, self.processo = self.processo, None
        if processo:
            processo.kill()
            processo.wait()
        self.falas.clear()

    def _laco(self, processo):
        while dados := processo.stdout.read(TAXA * 2):  # 1 segundo
            if self.pausada:
                continue
            with self.trava:
                self.pendente.append(amostras(dados))
                cheio = len(self.pendente) >= PEDACO
            if cheio:
                self._transcrever()

    def _transcrever(self):
        with self.trava:
            som, self.pendente = self.pendente, []
        if not som:
            return
        som = np.concatenate(som)
        if np.sqrt(np.mean(som ** 2)) > 0.003:
            texto = self.ouvido.transcrever(som, portugues=False)
            if texto:
                self.falas.append((time.monotonic(), texto))
        while self.falas and time.monotonic() - self.falas[0][0] > MEMORIA:
            self.falas.popleft()

    def ultimas_falas(self):
        self._transcrever()
        return " ".join(t for _, t in list(self.falas))
