#!/usr/bin/env python3
"""Inicia a ISO em máquina virtual, em BIOS e em UEFI, e confere se o desktop abre sem falhas.

Uso (como root): ferramentas/testar-iso.py ISO PASTA_DAS_IMAGENS
Precisa de qemu-system-x86 e ovmf. A ISO não é alterada: o systemd dela recebe
o serviço de teste pela máquina virtual (credenciais em SMBIOS).
"""
import base64
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ESPERA = int(os.environ.get("ESPERA", "600"))  # segundos para o desktop abrir
KVM = os.access("/dev/kvm", os.W_OK)
OVMF = Path("/usr/share/OVMF")
# A Sofia aparece sozinha. O teste acha o azul da bola dela na foto da tela, responde que quer
# instalar e confere se o instalador abriu e contou a etapa para ela.
JANELA = """
import subprocess, sys, time
from pathlib import Path
sys.path.insert(0, "/usr/lib/osproprio/assistente")
import video
from PySide6.QtGui import QColor, QImage
def bola():
    foto = QImage.fromData(video.foto_da_tela())
    cores = [QColor(foto.pixel(x, y)) for x in range(foto.width() * 2 // 3, foto.width(), 3) for y in range(40, foto.height() - 100, 3)]
    return sum(c.red() < 80 and c.green() > 90 and c.blue() > 230 for c in cores) > 60
def esperar(teste, vezes=20):
    return any(teste() or time.sleep(3) for _ in range(vezes))
visto = esperar(bola)
subprocess.run(["assistente", "--dizer", "Instalar"], timeout=60)
etapa = Path("/run/osproprio-instalador")
aberto = esperar(lambda: etapa.exists() and etapa.read_text() == "0", 40)
time.sleep(8)
ficou = esperar(bola, 5)  # mais de uma foto: a bola clareia e escurece enquanto ela fala
print("sim" if visto and aberto and ficou else f"apareceu {visto}, instalador {aberto}, ficou {ficou}", end="")
"""
CONFERIR = """
until pgrep -x plasmashell; do sleep 2; done
sleep 30
echo "kernel=$(uname -r)"
echo "desktop=$(pgrep -xc plasmashell)"
echo "instalador=$(ls /home/*/*/instalar-osproprio.desktop | wc -l)"
echo "driver=$(modinfo -F version nvidia)"
echo "ntsync=$(test -c /dev/ntsync && echo sim)"
echo '@JANELA@' | base64 -d > /tmp/janela.py
usuario=$(id -nu 1000)
echo "janela=$(cd /tmp; runuser -u $usuario -- env HOME=/home/$usuario XDG_RUNTIME_DIR=/run/user/1000 \\
  DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-0 XDG_CURRENT_DESKTOP=KDE \\
  QT_QPA_PLATFORM=wayland LANG=pt_BR.UTF-8 python3 /tmp/janela.py 2>/tmp/janela.log || tail -c 300 /tmp/janela.log | tr '\\n' ' ')"
echo "assistente=$(pgrep -fc assistente/app.py)"
echo "falhas=$(systemctl --failed --plain --no-legend | cut -d' ' -f1 | xargs)"
echo "fim=sim"
"""


def b64(texto):
    return base64.b64encode(texto.encode()).decode()


def credencial(nome, texto):
    return ["-smbios", f"type=11,value=io.systemd.credential.binary:{nome}={b64(texto)}"]


CONFERIR = CONFERIR.replace("@JANELA@", b64(JANELA))
SERVICO = f"""[Service]
Type=simple
ExecStart=/bin/bash -c 'echo {b64(CONFERIR)} | base64 -d | bash'
StandardOutput=file:/dev/ttyS0
"""


def ligar(iso, pasta, uefi):
    comando = ["qemu-system-x86_64", "-machine", "q35", "-smp", "4", "-m", "6G",
               *(["-enable-kvm", "-cpu", "host"] if KVM else ["-cpu", "Nehalem"]),
               "-device", "virtio-vga,xres=1600,yres=900", "-display", "none",
               "-nic", "user,model=virtio-net-pci", "-cdrom", iso,
               "-monitor", f"unix:{pasta}/monitor,server,nowait",
               "-serial", f"file:{pasta}/serial",
               *credencial("systemd.extra-unit.teste-iso.service", SERVICO),
               *credencial("systemd.unit-dropin.multi-user.target", "[Unit]\nWants=teste-iso.service\n")]
    if uefi:
        shutil.copy(OVMF / "OVMF_VARS_4M.fd", pasta / "vars.fd")
        comando += ["-drive", f"if=pflash,format=raw,readonly=on,file={OVMF}/OVMF_CODE_4M.fd",
                    "-drive", f"if=pflash,format=raw,file={pasta}/vars.fd"]
    return subprocess.Popen(comando)


def fotografar(pasta, destino):
    with socket.socket(socket.AF_UNIX) as monitor:
        monitor.connect(str(pasta / "monitor"))
        monitor.sendall(f"screendump {destino} -f png\n".encode())
        time.sleep(3)


def testar(iso, pasta, foto, uefi):
    saida, limite = "", time.time() + ESPERA
    vm = ligar(iso, pasta, uefi)
    try:
        while "fim=sim" not in saida and time.time() < limite and vm.poll() is None:
            time.sleep(2)
            if (pasta / "serial").exists():
                saida = (pasta / "serial").read_text(errors="replace")
        fotografar(pasta, foto)
        if os.environ.get("FOTO_NO_LOG"):  # para ver a tela onde não dá para baixar os arquivos do teste
            pequena = subprocess.run(["convert", str(foto), "-resize", "1100x", "-quality", "60", "jpg:-"],
                                     capture_output=True).stdout
            print("FOTO", foto.name, base64.b64encode(pequena).decode(), flush=True)
    finally:
        vm.kill()
        vm.wait()
    achado = dict(re.findall(r"^(\w+)=([^\r\n]*)", saida, re.M))
    print("UEFI:" if uefi else "BIOS:", achado, flush=True)
    if "fim" not in achado:
        return ["o desktop não abriu a tempo"]
    problemas = [n for n in ("kernel", "driver", "ntsync") if not achado.get(n)]
    problemas += [n for n in ("desktop", "instalador", "assistente") if achado.get(n, "0") == "0"]
    problemas += ["janela do assistente"] if achado.get("janela") != "sim" else []
    # A loja Flathub depende da internet e tenta de novo depois
    return problemas + [f for f in achado["falhas"].split() if f != "osproprio-flathub.service"]


iso, fotos = sys.argv[1], Path(sys.argv[2]).resolve()
fotos.mkdir(parents=True, exist_ok=True)
problemas = []
for uefi in (False, True):
    with tempfile.TemporaryDirectory() as t:
        nome = "uefi" if uefi else "bios"
        problemas += [f"{nome}: {p}" for p in testar(iso, Path(t), fotos / f"{nome}.png", uefi)]
if problemas:
    sys.exit("Problemas: " + ", ".join(problemas))
print("A ISO inicia e abre o desktop em BIOS e em UEFI.")
