#!/usr/bin/env python3
"""Inicia a ISO em máquina virtual e confere se o desktop abre sem falhas.

Uso (como root): ferramentas/testar-iso.py ISO PASTA_DAS_IMAGENS
Precisa de qemu-system-x86, ovmf e xorriso.
"""
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ESPERA = int(os.environ.get("ESPERA", "600"))  # segundos para o sistema iniciar
KVM = os.access("/dev/kvm", os.W_OK)
OVMF = Path("/usr/share/OVMF")
CONFERIR = """
export PAGER=cat
systemctl is-system-running --wait
echo "kernel=$(uname -r)"
echo "desktop=$(pgrep -xc plasmashell)"
echo "instalador=$(ls /home/*/*/instalar-osproprio.desktop | wc -l)"
echo "driver=$(modinfo -F version nvidia)"
echo "ntsync=$(test -c /dev/ntsync && echo sim)"
echo "falhas=$(systemctl --failed --plain --no-legend | awk '{print $1}' | xargs)"
echo "fim=$((40+2))"
"""


def ligar(pasta, *extra):
    cpu = ["-enable-kvm", "-cpu", "host"] if KVM else ["-cpu", "Nehalem"]
    return subprocess.Popen(
        ["qemu-system-x86_64", "-machine", "q35", *cpu, "-smp", "4", "-m", "6G",
         "-device", "virtio-vga,xres=1600,yres=900", "-display", "none",
         "-nic", "user,model=virtio-net-pci",
         "-monitor", f"unix:{pasta}/monitor,server,nowait",
         "-serial", f"unix:{pasta}/serial,server,nowait", *extra])


def conectar(caminho):
    for _ in range(50):
        try:
            s = socket.socket(socket.AF_UNIX)
            s.connect(str(caminho))
            return s
        except OSError:
            time.sleep(0.2)
    raise SystemExit(f"a máquina virtual não abriu {caminho}")


def fotografar(pasta, destino):
    with conectar(pasta / "monitor") as m:
        m.sendall(f"screendump {destino} -f png\n".encode())
        time.sleep(3)


def ler_ate(serial, padrao, limite):
    texto, fim = "", time.time() + limite
    serial.settimeout(5)
    while time.time() < fim:
        try:
            texto += serial.recv(65536).decode(errors="replace")
        except socket.timeout:
            pass
        if re.search(padrao, texto):
            return texto
    print(texto[-3000:])
    raise SystemExit(f"tempo esgotado esperando {padrao!r}")


def conferir_sistema(iso, pasta, fotos):
    """Inicia com um terminal na porta serial e confere o sistema por dentro."""
    subprocess.run(["xorriso", "-osirrox", "on", "-indev", iso, "-extract", "/live/vmlinuz", pasta / "vmlinuz",
                    "-extract", "/live/initrd.img", pasta / "initrd", "-extract", "/boot/grub/grub.cfg",
                    pasta / "grub.cfg"], check=True, stderr=subprocess.DEVNULL)
    opcoes = re.search(r'set opcoes="(.*)"', (pasta / "grub.cfg").read_text())[1]
    vm = ligar(pasta, "-cdrom", iso, "-kernel", pasta / "vmlinuz", "-initrd", pasta / "initrd",
               "-append", f"{opcoes} console=tty0 console=ttyS0 systemd.debug_shell=ttyS0")
    try:
        serial = conectar(pasta / "serial")
        ler_ate(serial, r"root@\S+:.*# ", ESPERA)
        time.sleep(ESPERA / 10)
        serial.sendall(CONFERIR.encode())
        saida = ler_ate(serial, r"fim=42", ESPERA)
        fotografar(pasta, fotos / "desktop.png")
    finally:
        vm.kill()
        vm.wait()
    # O eco do comando mostra "$(", o resultado não
    achado = dict(re.findall(r"^(\w+)=([^$\r\n]*)\r?$", saida, re.M))
    achado.pop("fim", None)
    print(achado)
    erros = [n for n in ("kernel", "driver", "ntsync") if not achado.get(n)]
    erros += [n for n in ("desktop", "instalador") if achado.get(n, "0") == "0"]
    # Sem internet na máquina virtual, só o Flathub pode falhar
    erros += [f for f in achado.get("falhas", "?").split() if f != "osproprio-flathub.service"]
    if erros:
        raise SystemExit("problemas: " + ", ".join(erros))


def conferir_partida(iso, pasta, fotos, uefi):
    """Inicia pela ISO, como em um PC, e guarda uma foto da tela."""
    nome, extra = "bios", []
    if uefi:
        nome = "uefi"
        shutil.copy(OVMF / "OVMF_VARS_4M.fd", pasta / "vars.fd")
        extra = ["-drive", f"if=pflash,format=raw,readonly=on,file={OVMF}/OVMF_CODE_4M.fd",
                 "-drive", f"if=pflash,format=raw,file={pasta}/vars.fd"]
    vm = ligar(pasta, "-cdrom", iso, *extra)
    try:
        time.sleep(ESPERA / 5)
        fotografar(pasta, fotos / f"partida-{nome}.png")
    finally:
        vm.kill()
        vm.wait()


iso, fotos = sys.argv[1], Path(sys.argv[2]).resolve()
fotos.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as t:
    conferir_sistema(iso, Path(t), fotos)
    for uefi in (False, True):
        conferir_partida(iso, Path(t), fotos, uefi)
