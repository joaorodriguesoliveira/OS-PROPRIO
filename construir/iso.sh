#!/bin/bash
# Gera a ISO instalável (BIOS e UEFI) a partir do sistema montado.
# Uso (como root): construir/iso.sh     (depois de construir/sistema.sh)
set -euo pipefail
repo=$(realpath "$(dirname "$0")/..")
obra=${OBRA:-$repo/obra}
raiz=$obra/raiz
iso=$obra/iso
. "$repo/construir/comum.sh"
rm -rf "$iso"
mkdir -p "$iso/live" "$iso/boot/grub" "$repo/saida"
kernel=$(ls "$raiz/lib/modules" | grep osproprio | sort -V | tail -1)
cp "$raiz/boot/vmlinuz-$kernel" "$iso/live/vmlinuz"
cp "$raiz/boot/initrd.img-$kernel" "$iso/live/initrd.img"
mksquashfs "$raiz" "$iso/live/filesystem.squashfs" -comp zstd -Xcompression-level "${COMPRESSAO:-19}" -b 1M \
  -noappend -no-progress -wildcards -e 'proc/*' 'sys/*' 'dev/*' 'run/*' 'tmp/*' 'var/cache/apt/*.bin'
cat > "$iso/boot/grub/grub.cfg" <<'G'
insmod all_video
insmod font
set timeout=8
set default=0
set opcoes="boot=live components username=osproprio hostname=osproprio user-fullname=OS_Proprio locales=pt_BR.UTF-8 timezone=America/Cuiaba keyboard-layouts=br nowatchdog"
menuentry "Experimentar ou instalar o OS Proprio" {
  linux /live/vmlinuz $opcoes quiet splash
  initrd /live/initrd.img
}
menuentry "OS Proprio (video basico, se a tela ficar preta)" {
  linux /live/vmlinuz $opcoes nomodeset modprobe.blacklist=nvidia,nvidia_drm,nvidia_modeset,nouveau
  initrd /live/initrd.img
}
G
grub-mkrescue -o "$repo/saida/os-proprio-1.2-amd64.iso" "$iso" -- -volid OSPROPRIO
(cd "$repo/saida" && sha256sum os-proprio-1.2-amd64.iso > os-proprio-1.2-amd64.iso.sha256 && ls -lh)
