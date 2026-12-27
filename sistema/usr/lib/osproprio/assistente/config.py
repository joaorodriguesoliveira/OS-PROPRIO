"""Pastas e preferências do assistente."""
import json
import os
from pathlib import Path

NOME = "Sofia"
CASA = Path.home()
DADOS = Path(os.environ.get("XDG_DATA_HOME") or CASA / ".local/share") / "osproprio/assistente"
ARQUIVO = Path(os.environ.get("XDG_CONFIG_HOME") or CASA / ".config") / "osproprio-assistente.json"
TEMPORARIOS = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp")
VOZ = Path("/usr/share/osproprio/assistente")
LLAMA = Path("/usr/lib/osproprio/llama/llama-server")
PADRAO = {"nome": NOME, "atender_pelo_nome": False,
          "pessoa": "", "recebido": False, "recepcao": 0, "aparicoes": 0}


def ler():
    try:
        return PADRAO | json.loads(ARQUIVO.read_text())
    except (OSError, ValueError):
        return dict(PADRAO)


def gravar(caminho, texto):
    """Troca o arquivo de uma vez, para ninguém ler pela metade."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    novo = caminho.with_name(caminho.name + ".novo")
    novo.write_text(texto)
    novo.replace(caminho)


def mudar(**valores):
    gravar(ARQUIVO, json.dumps(ler() | valores, ensure_ascii=False, indent=2))
