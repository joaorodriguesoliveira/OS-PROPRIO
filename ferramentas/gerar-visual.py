#!/usr/bin/env python3
"""Gera o papel de parede, o logotipo e as janelas (tema Aurorae) do OS Próprio."""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SHARE = Path(__file__).resolve().parent.parent / "sistema/usr/share"


def papel_de_parede():
    w, h = 1920, 1080
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x /= w
    y /= h
    topo, base = np.array([24, 28, 74]), np.array([252, 150, 116])
    img = topo + (base - topo) * (y[..., None] ** 1.25)
    brilho = np.exp(-(((x - 0.7) / 0.34) ** 2 + ((y - 0.55) / 0.3) ** 2))[..., None]
    img = img + (np.array([255, 214, 170]) - img) * brilho * 0.75
    camadas = [
        (0.60, 0.050, 1.2, 0.4, (206, 98, 128)),
        (0.69, 0.060, 1.7, 2.1, (138, 66, 138)),
        (0.79, 0.055, 1.4, 4.0, (74, 46, 118)),
        (0.89, 0.040, 2.1, 5.2, (30, 26, 72)),
    ]
    for altura, amp, freq, fase, cor in camadas:
        crista = altura + amp * np.sin(x * freq * 2 * math.pi + fase) + amp * 0.45 * np.sin(x * freq * 4.6 + fase * 2)
        dentro = np.clip((y - crista) * h / 1.5, 0, 1)[..., None]
        prof = np.clip((y - crista) / 0.28, 0, 1)[..., None]
        img = img * (1 - dentro) + np.array(cor) * (1.12 - 0.35 * prof) * dentro
    img += np.random.default_rng(7).normal(0, 0.8, img.shape)
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((3840, 2160), Image.LANCZOS)
    d = SHARE / "wallpapers/OSProprio"
    (d / "contents/images").mkdir(parents=True, exist_ok=True)
    im.save(d / "contents/images/3840x2160.jpg", quality=92)
    im.resize((640, 360)).save(d / "contents/screenshot.jpg", quality=88)
    meta = {"KPlugin": {"Id": "OSProprio", "Name": "OS Próprio", "License": "CC0-1.0", "Authors": [{"Name": "OS Próprio"}]}}
    (d / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")


def logotipo():
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ff9a6c"/><stop offset=".55" stop-color="#c0538f"/><stop offset="1" stop-color="#3b3f9e"/></linearGradient></defs>
<rect x="4" y="4" width="56" height="56" rx="16" fill="url(#g)"/>
<circle cx="32" cy="32" r="14" fill="none" stroke="#fff" stroke-width="6"/><circle cx="46" cy="18" r="5" fill="#fff"/></svg>
"""
    d = SHARE / "icons/hicolor/scalable/apps"
    d.mkdir(parents=True, exist_ok=True)
    (d / "osproprio.svg").write_text(svg)
    e = 4
    im = Image.new("RGBA", (256 * e, 256 * e))
    ImageDraw.Draw(im).rounded_rectangle((16 * e, 16 * e, 240 * e, 240 * e), 64 * e, fill=(255, 255, 255, 255))
    t = np.linspace(0, 1, 256 * e, dtype=np.float32)
    g = ((t[None] + t[:, None]) / 2)[..., None]
    a, b, c = (np.array(v, np.float32) for v in ((255, 154, 108), (192, 83, 143), (59, 63, 158)))
    cor = np.where(g < 0.55, a + (b - a) * g / 0.55, b + (c - b) * (g - 0.55) / 0.45).astype(np.uint8)
    im = Image.merge("RGBA", (*Image.fromarray(cor).split(), im.getchannel("A")))
    dr = ImageDraw.Draw(im)
    dr.ellipse((60 * e, 60 * e, 196 * e, 196 * e), outline="white", width=24 * e)
    dr.ellipse((164 * e, 52 * e, 204 * e, 92 * e), fill="white")
    im = im.resize((256, 256), Image.LANCZOS)
    for destino in ("pixmaps/osproprio.png", "../../etc/calamares/branding/osproprio/logo.png"):
        p = SHARE / destino
        p.parent.mkdir(parents=True, exist_ok=True)
        im.save(p)


def decoracao(fundo, inativo, borda):
    """Barra de título com os dois cantos de cima arredondados."""
    r, t = 11, 34
    partes = []
    for nome, cor in (("decoration", fundo), ("decoration-inactive", inativo)):
        partes.append(f"""<g id="{nome}-topleft"><rect width="{r}" height="{t}" fill="none"/><path d="M0 {t}V{r}A{r} {r} 0 0 1 {r} 0V{t}Z" fill="{cor}"/></g>
<rect id="{nome}-top" x="{r}" width="40" height="{t}" fill="{cor}"/>
<g id="{nome}-topright" transform="translate({r + 40} 0)"><rect width="{r}" height="{t}" fill="none"/><path d="M0 0A{r} {r} 0 0 1 {r} {r}V{t}H0Z" fill="{cor}"/></g>
<rect id="{nome}-left" y="{t}" width="{r}" height="20" fill="{cor}"/>
<rect id="{nome}-center" x="{r}" y="{t}" width="40" height="20" fill="{cor}"/>
<rect id="{nome}-right" x="{r + 40}" y="{t}" width="{r}" height="20" fill="{cor}"/>
<rect id="{nome}-bottomleft" y="{t + 20}" width="{r}" height="1" fill="{borda}"/>
<rect id="{nome}-bottom" x="{r}" y="{t + 20}" width="40" height="1" fill="{borda}"/>
<rect id="{nome}-bottomright" x="{r + 40}" y="{t + 20}" width="{r}" height="1" fill="{borda}"/>""")
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{2 * r + 40}" height="{t + 21}">\n' + "\n".join(partes) + "\n</svg>\n"


GLIFOS = {
    "close": "M5 5L11 11M11 5L5 11",
    "minimize": "M4.5 8H11.5",
    "maximize": "M8 4.5V11.5M4.5 8H11.5",
    "restore": "M5 8H11M8 5V8",
}


def botao(nome, cor, apagado):
    glifo = f'<path d="{GLIFOS[nome]}" stroke="#000" stroke-opacity=".55" stroke-width="1.4" stroke-linecap="round" fill="none"/>'
    estados = {
        "active": (cor, ""), "hover": (cor, glifo), "pressed": (cor, glifo), "deactivated": (apagado, ""),
        "inactive": (apagado, ""), "hover-inactive": (cor, glifo), "pressed-inactive": (cor, glifo), "deactivated-inactive": (apagado, ""),
    }
    corpo = "\n".join(
        f'<g id="{e}-center" transform="translate({i * 20} 0)"><rect width="16" height="16" fill="none"/><circle cx="8" cy="8" r="6.5" fill="{c}"/>{g}</g>'
        for i, (e, (c, g)) in enumerate(estados.items()))
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{len(estados) * 20}" height="16">\n{corpo}\n</svg>\n'


def janelas():
    # Tons próprios: coral, âmbar e verde-água.
    cores = {"close": "#f0605a", "minimize": "#f2b13c", "maximize": "#2fb89a", "restore": "#2fb89a"}
    for variante, fundo, inativo, borda, texto, texto_in, apagado in (
        ("Claro", "#eff0f1", "#f7f7f8", "#c8cacd", "35,38,41", "130,134,138", "#c9cbce"),
        ("Escuro", "#292c30", "#202326", "#141618", "252,252,252", "150,155,160", "#54585d"),
    ):
        nome = f"OSProprio{variante}"
        d = SHARE / "aurorae/themes" / nome
        d.mkdir(parents=True, exist_ok=True)
        (d / "decoration.svg").write_text(decoracao(fundo, inativo, borda))
        for b, cor in cores.items():
            (d / f"{b}.svg").write_text(botao(b, cor, apagado))
        (d / f"{nome}rc").write_text(f"""[General]
ActiveTextColor={texto},255
InactiveTextColor={texto_in},255
UseTextShadow=false
TitleAlignment=Center
TitleVerticalAlignment=Center
Animation=120
LeftButtons=XIA
RightButtons=
Shadow=false

[Layout]
BorderLeft=0
BorderRight=0
BorderBottom=1
TitleEdgeTop=9
TitleEdgeBottom=9
TitleEdgeLeft=12
TitleEdgeRight=12
TitleEdgeTopMaximized=6
TitleEdgeBottomMaximized=6
TitleEdgeLeftMaximized=12
TitleEdgeRightMaximized=12
TitleBorderLeft=8
TitleBorderRight=8
TitleHeight=16
ButtonWidth=16
ButtonHeight=16
ButtonSpacing=6
ButtonMarginTop=0
ExplicitButtonSpacer=6
PaddingTop=0
PaddingBottom=0
PaddingLeft=0
PaddingRight=0
""")
        (d / "metadata.desktop").write_text(f"[Desktop Entry]\nName=OS Próprio {variante}\nX-KDE-PluginInfo-Name={nome}\nX-KDE-PluginInfo-License=GPL\n")


if __name__ == "__main__":
    papel_de_parede()
    logotipo()
    janelas()
