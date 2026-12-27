"""Agenda e lembretes.

O assistente escreve em um calendário próprio (agenda.ics), que o Thunderbird também mostra
e edita. Os outros calendários do Thunderbird, como o do Google, são só lidos.
"""
import json
import shutil
import sqlite3
import tempfile
import threading
import uuid
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import icalendar
import recurring_ical_events

import config

ARQUIVO = config.DADOS / "agenda.ics"
LEMBRETES = config.DADOS / "lembretes.json"
REPETIR = {"diario": "DAILY", "semanal": "WEEKLY", "mensal": "MONTHLY", "anual": "YEARLY"}
DIA_INTEIRO = 8  # marca do Thunderbird
trava = threading.RLock()


def _novo():
    c = icalendar.Calendar()
    c.add("version", "2.0")
    c.add("prodid", "-//OS Proprio//Assistente//PT")
    return c


def _abrir():
    try:
        return icalendar.Calendar.from_ical(ARQUIVO.read_bytes())
    except FileNotFoundError:
        return _novo()


def _salvar(c):
    config.gravar(ARQUIVO, c.to_ical().decode())


def preparar():
    """O Thunderbird precisa encontrar o arquivo, mesmo vazio."""
    if not ARQUIVO.exists():
        _salvar(_novo())


def _local(v):
    if isinstance(v, datetime):
        return v.astimezone()
    return datetime.combine(v, time()).astimezone()


def _do_thunderbird():
    """Calendários do Thunderbird, lidos de uma cópia para não travar com ele aberto."""
    for banco in (config.CASA / ".thunderbird").glob("*/calendar-data/*.sqlite"):
        if banco.name not in ("local.sqlite", "cache.sqlite"):
            continue
        with tempfile.TemporaryDirectory(dir=config.TEMPORARIOS) as t:
            for extra in ("", "-wal"):
                origem = Path(str(banco) + extra)
                if origem.exists():
                    shutil.copy(origem, Path(t) / (banco.name + extra))
            con = sqlite3.connect(Path(t) / banco.name)
            try:
                c = _novo()
                regras = {}
                for item, texto in con.execute("select item_id, icalString from cal_recurrence"):
                    regras.setdefault(item, []).append(texto.strip())
                for ident, titulo, marcas, ini, fim, fuso, troca, fuso_troca in con.execute(
                        "select id, title, flags, event_start, event_end, event_start_tz, recurrence_id,"
                        " recurrence_id_tz from cal_events where coalesce(ical_status,'') <> 'CANCELLED'"):
                    inteiro = (marcas or 0) & DIA_INTEIRO
                    linhas = ["BEGIN:VEVENT", f"UID:{ident}"]
                    linhas += [_linha("DTSTART", ini, fuso, inteiro), _linha("DTEND", fim, fuso, inteiro)]
                    if troca:
                        linhas.append(_linha("RECURRENCE-ID", troca, fuso_troca, inteiro))
                    else:
                        linhas += regras.get(ident, [])
                    evento = icalendar.Event.from_ical("\r\n".join([*linhas, "END:VEVENT", ""]))
                    evento.add("summary", titulo or "Sem título")
                    c.add_component(evento)
                yield c
            except (sqlite3.Error, ValueError) as erro:
                print("agenda do Thunderbird:", erro)
            finally:
                con.close()


def _linha(nome, micros, fuso, inteiro):
    quando = datetime.fromtimestamp((micros or 0) / 1e6, timezone.utc)
    if inteiro:
        return f"{nome};VALUE=DATE:{quando:%Y%m%d}"
    if fuso in (None, "", "UTC", "floating"):
        return f"{nome}:{quando:%Y%m%dT%H%M%S}" + ("" if fuso == "floating" else "Z")
    try:
        return f"{nome};TZID={fuso}:{quando.astimezone(ZoneInfo(fuso)):%Y%m%dT%H%M%S}"
    except (KeyError, ValueError):
        return f"{nome}:{quando:%Y%m%dT%H%M%SZ}"


def _entre(inicio, fim):
    with trava:
        fontes = [(_abrir(), True)]
    fontes += [(c, False) for c in _do_thunderbird()]
    for c, meu in fontes:
        for e in recurring_ical_events.of(c, skip_bad_series=True).between(inicio, fim):
            yield e, meu


def ver(inicio, fim):
    eventos = []
    for e, meu in _entre(_local(inicio), _local(fim)):
        ini, ate = e["DTSTART"].dt, e["DTEND"].dt if "DTEND" in e else e["DTSTART"].dt
        inteiro = not isinstance(ini, datetime)
        item = {"titulo": str(e.get("SUMMARY", "Sem título")), "dia": f"{_local(ini):%d/%m/%Y}",
                "hora": "dia inteiro" if inteiro else f"{_local(ini):%H:%M} às {_local(ate):%H:%M}"}
        if e.get("LOCATION"):
            item["local"] = str(e["LOCATION"])
        if meu:
            item["id"] = str(e["UID"])
        else:
            item["somente_leitura"] = True
        eventos.append((_local(ini), item))
    return [i for _, i in sorted(eventos, key=lambda x: x[0])]


def criar(titulo, inicio, minutos=60, local="", repetir=""):
    """`inicio` como date cria um evento de dia inteiro."""
    e = icalendar.Event()
    e.add("uid", uuid.uuid4().hex[:8])
    e.add("summary", titulo)
    e.add("dtstamp", datetime.now(timezone.utc))
    _marcar(e, inicio, timedelta(minutes=minutos))
    if local:
        e.add("location", local)
    if repetir in REPETIR:
        e.add("rrule", {"freq": REPETIR[repetir]})
    with trava:
        c = _abrir()
        c.add_component(e)
        _salvar(c)
    return str(e["UID"])


def _marcar(e, inicio, duracao):
    for campo in ("DTSTART", "DTEND", "DURATION"):
        e.pop(campo, None)
    if isinstance(inicio, datetime):
        # Hora sem fuso: vale a do relógio do computador
        inicio = inicio.astimezone().replace(tzinfo=None) if inicio.tzinfo else inicio
        e.add("dtstart", inicio)
        e.add("dtend", inicio + duracao)
    else:
        e.add("dtstart", inicio)
        e.add("dtend", inicio + max(timedelta(days=1), timedelta(days=duracao.days)))


def _achar(c, ident):
    for e in c.walk("VEVENT"):
        if str(e["UID"]) == ident:
            return e
    raise ValueError("Não achei esse evento na agenda do assistente. Veja a agenda de novo.")


def mudar(ident, titulo="", inicio=None, minutos=None):
    with trava:
        c = _abrir()
        e = _achar(c, ident)
        if titulo:
            e["SUMMARY"] = icalendar.vText(titulo)
        if inicio or minutos:
            atual = e["DTSTART"].dt
            duracao = timedelta(minutes=minutos) if minutos else (
                e["DTEND"].dt - atual if "DTEND" in e else timedelta(hours=1))
            if inicio and not minutos and isinstance(inicio, datetime) != isinstance(atual, datetime):
                duracao = timedelta(hours=1)
            _marcar(e, inicio or atual, duracao)
        _salvar(c)
        return str(e["SUMMARY"])


def titulo_de(ident):
    with trava:
        return str(_achar(_abrir(), ident).get("SUMMARY", "Sem título"))


def apagar(ident):
    with trava:
        c = _abrir()
        e = _achar(c, ident)
        c.subcomponents = [s for s in c.subcomponents if str(s.get("UID")) != ident]
        _salvar(c)
        return str(e.get("SUMMARY", "Sem título"))


# Lembretes

def lembretes():
    with trava:
        try:
            return json.loads(LEMBRETES.read_text())
        except (OSError, ValueError):
            return []


def lembrar(texto, quando):
    with trava:
        config.gravar(LEMBRETES, json.dumps(
            [*lembretes(), {"texto": texto, "quando": quando.astimezone().isoformat()}], ensure_ascii=False))


def esquecer(texto):
    with trava:
        ficam = [i for i in lembretes() if i["texto"] != texto]
        sairam = len(lembretes()) - len(ficam)
        config.gravar(LEMBRETES, json.dumps(ficam, ensure_ascii=False))
        return sairam


def vencidos():
    """Tira da lista e devolve os lembretes que já deram a hora."""
    with trava:
        agora = datetime.now().astimezone()
        todos = lembretes()
        hora = [i for i in todos if datetime.fromisoformat(i["quando"]) <= agora]
        if hora:
            config.gravar(LEMBRETES, json.dumps([i for i in todos if i not in hora], ensure_ascii=False))
        return [i["texto"] for i in hora]


def proximos(minutos=10):
    """Eventos com hora marcada que começam nos próximos minutos."""
    agora = datetime.now().astimezone()
    achados = []
    for e, _ in _entre(agora, agora + timedelta(minutes=minutos)):
        ini = e["DTSTART"].dt
        if isinstance(ini, datetime) and _local(ini) >= agora:
            achados.append((f"{e.get('UID')} {_local(ini).isoformat()}", str(e.get("SUMMARY", "")), _local(ini)))
    return achados


def data(texto):
    """'2026-12-28' vira dia inteiro; '2026-12-28T15:00' vira hora marcada."""
    texto = texto.strip()
    return date.fromisoformat(texto) if len(texto) == 10 else datetime.fromisoformat(texto)
