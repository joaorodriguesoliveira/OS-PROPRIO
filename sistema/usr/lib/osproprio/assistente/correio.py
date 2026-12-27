"""Lê os e-mails que o Thunderbird já baixou. Não usa senha e não sai do computador."""
import email
import email.policy
import email.utils
import html
import mmap
import re
import subprocess
from datetime import datetime, timedelta

import config
from voz import simples

PASTAS = ("ImapMail/*/INBOX", "Mail/*/Inbox")
INICIO = re.compile(rb"(?:\A|\n)From [^\n]*\r?\n(?=[A-Za-z0-9-]+:)")
APAGADO = 0x0008
_indices = {}
_vistos = []  # o número que o modelo usa para pedir um e-mail da lista


def _indexar(caminho):
    """Lista (data, remetente, assunto, início, fim) das mensagens de uma caixa."""
    estado = caminho.stat()
    marca = (estado.st_size, estado.st_mtime_ns)
    if _indices.get(caminho, (None,))[0] == marca:
        return _indices[caminho][1]
    itens = []
    if estado.st_size:
        with open(caminho, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
            cortes = [c.span() for c in INICIO.finditer(m)] + [(len(m), 0)]
            for (_, inicio), (fim, _) in zip(cortes, cortes[1:]):
                topo = re.split(rb"\r?\n\r?\n", m[inicio:min(fim, inicio + 65536)], maxsplit=1)[0]
                cabeca = email.message_from_bytes(topo, policy=email.policy.default)
                try:
                    if int(cabeca.get("X-Mozilla-Status", "0"), 16) & APAGADO:
                        continue
                    data = email.utils.parsedate_to_datetime(cabeca["Date"]).astimezone()
                    itens.append((data, str(cabeca.get("From", "")), str(cabeca.get("Subject", "")), inicio, fim))
                except (TypeError, ValueError):
                    continue
    _indices[caminho] = (marca, itens)
    return itens


def _caixas():
    raiz = config.CASA / ".thunderbird"
    return [c for p in PASTAS for c in sorted(raiz.glob(f"*/{p}")) if c.is_file()]


def _texto(caixa, inicio, fim):
    with open(caixa, "rb") as f:
        f.seek(inicio)
        mensagem = email.message_from_bytes(f.read(fim - inicio), policy=email.policy.default)
    corpo = mensagem.get_body(("plain", "html"))
    if corpo is None:
        return ""
    try:
        texto = corpo.get_content()
    except (LookupError, ValueError):
        texto = corpo.get_payload(decode=True).decode("utf-8", "replace")
    if corpo.get_content_subtype() == "html":
        texto = re.sub(r"(?is)<(style|script|head).*?</\1>", " ", texto)
        texto = re.sub(r"(?i)<(br|/p|/div|/tr|/li)[^>]*>", "\n", texto)
        texto = html.unescape(re.sub(r"<[^>]+>", " ", texto))
    texto = re.sub(r"https?://\S{60,}", "(link)", texto)
    texto = re.sub(r"[ \t\u200b\u200c\u00a0\u034f\u00ad]+", " ", texto)
    return re.sub(r"\n\s*\n+", "\n", texto).strip()


def listar(busca="", dias=7, quantidade=10):
    if not _caixas():
        return {"erro": "Nenhuma conta de e-mail. Peça para abrir o Thunderbird e entrar na conta uma vez."}
    desde = datetime.now().astimezone() - timedelta(days=dias)
    termos = simples(busca).split()
    achados = [(item, caixa) for caixa in _caixas() for item in _indexar(caixa)
               if item[0] >= desde and all(t in simples(f"{item[1]} {item[2]}") for t in termos)]
    achados.sort(key=lambda a: a[0][0], reverse=True)
    mostrados = []
    for item, caixa in achados[:quantidade]:
        _vistos.append((caixa, item))
        mostrados.append({"numero": len(_vistos), "de": email.utils.parseaddr(item[1])[0] or item[1],
                          "assunto": item[2], "data": f"{item[0]:%d/%m/%Y %H:%M}"})
    recentes = max(c.stat().st_mtime for c in _caixas())
    return {"total": len(achados),
            "ultima_vez_que_o_thunderbird_baixou": f"{datetime.fromtimestamp(recentes):%d/%m %H:%M}",
            "emails": mostrados}


def ler(numero):
    if not 1 <= numero <= len(_vistos):
        return {"erro": "Não achei esse e-mail. Liste de novo."}
    caixa, (data, de, assunto, inicio, fim) = _vistos[numero - 1]
    texto = _texto(caixa, inicio, fim)
    return {"de": de, "assunto": assunto, "data": f"{data:%d/%m/%Y %H:%M}", "texto": texto[:6000],
            "cortado": len(texto) > 6000}


def escrever(para="", assunto="", texto=""):
    """Abre a janela de escrever já preenchida. Quem envia é a pessoa."""
    def campo(v):
        return "'" + v.replace("'", "’") + "'"
    para = ",".join(p for p in re.split(r"[,;\s]+", para) if re.fullmatch(r"[^@\s,'\"]+@[^@\s,'\"]+", p))
    subprocess.Popen(["thunderbird", "-compose",
                      f"to={campo(para)},subject={campo(assunto)},body={campo(texto)},format=2"],
                     start_new_session=True)
    return {"ok": "Rascunho aberto no Thunderbird. A pessoa precisa conferir e clicar em Enviar.",
            "destinatario": para or "em branco, a pessoa preenche"}
