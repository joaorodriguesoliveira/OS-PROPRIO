#!/bin/bash
# Monta o sistema: Debian 13, desktop, jogos, driver NVIDIA e o kernel já compilado.
# Uso (como root): construir/sistema.sh     (depois de construir/kernel.sh)
set -euo pipefail
repo=$(realpath "$(dirname "$0")/..")
obra=${OBRA:-$repo/obra}
raiz=$obra/raiz
. "$repo/construir/comum.sh"
ls "$repo"/saida/kernel/linux-image-*.deb > /dev/null
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8
pacotes() { sed '/^#/d;/^$/d' "$repo/pacotes/$1.txt"; }

[ -e "$raiz/etc/debian_version" ] || criar_debian "$raiz"
entrar "$raiz"
printf '#!/bin/sh\nexit 101\n' > "$raiz/usr/sbin/policy-rc.d"   # nenhum serviço inicia aqui dentro
chmod +x "$raiz/usr/sbin/policy-rc.d"

# Fontes de pacotes
rm -f "$raiz/etc/apt/sources.list"
cp -r "$repo/sistema/etc/apt/." "$raiz/etc/apt/"
cp "$repo"/sistema/usr/share/keyrings/* "$raiz/usr/share/keyrings/"
chroot "$raiz" dpkg --add-architecture i386
chroot "$raiz" apt-get update
chroot "$raiz" apt-get full-upgrade -y
chroot "$raiz" apt-get install -y --no-install-recommends $(pacotes base) $(pacotes trabalho) $(pacotes jogos) \
  $(pacotes assistente)

# Kernel antes do driver: a instalação do driver já compila o módulo para ele
mkdir -p "$raiz/tmp/kernel"
cp "$repo"/saida/kernel/*.deb "$raiz/tmp/kernel/"
chroot "$raiz" sh -c 'apt-get install -y --no-install-recommends /tmp/kernel/*.deb'
chroot "$raiz" apt-get install -y --no-install-recommends $(pacotes nvidia)
kernel=$(ls "$raiz/lib/modules" | grep osproprio | sort -V | tail -1)
chroot "$raiz" modinfo -k "$kernel" -F version nvidia   # falha aqui se o driver não compilou

# Arquivos do OS Próprio
cp -r --no-preserve=ownership "$repo/sistema/." "$raiz/"
"$repo/construir/assistente.sh" "$raiz"
mv "$raiz/usr/lib/os-release.osproprio" "$raiz/tmp/os-release"
chroot "$raiz" sh -c '
  dpkg-divert --quiet --add --rename --divert /usr/lib/os-release.debian /usr/lib/os-release
  mv /tmp/os-release /usr/lib/os-release
  sed -i "s/^# *\(pt_BR.UTF-8\|en_US.UTF-8\)/\1/" /etc/locale.gen
  locale-gen
  update-locale LANG=pt_BR.UTF-8
  ln -sf /usr/share/zoneinfo/America/Cuiaba /etc/localtime
  echo America/Cuiaba > /etc/timezone
  sed -i "s/^XKBLAYOUT=.*/XKBLAYOUT=\"br\"/" /etc/default/keyboard
  echo osproprio > /etc/hostname
  printf "127.0.0.1 localhost\n127.0.1.1 osproprio\n::1 localhost ip6-localhost ip6-loopback\n" > /etc/hosts
  sed -i "s/^GRUB_CMDLINE_LINUX_DEFAULT=.*/GRUB_CMDLINE_LINUX_DEFAULT=\"quiet splash nowatchdog\"/; s/^GRUB_DISTRIBUTOR=.*/GRUB_DISTRIBUTOR=\"OS Proprio\"/" /etc/default/grub
  printf "OS Próprio \\\\n \\\\l\\n\\n" > /etc/issue
  gtk-update-icon-cache -qf /usr/share/icons/hicolor || true
  plymouth-set-default-theme breeze || true
  getent group gamemode > /dev/null || groupadd --system gamemode
  systemctl enable sddm NetworkManager bluetooth keyd ufw systemd-timesyncd power-profiles-daemon fstrim.timer osproprio-flathub.service
  systemctl disable nvidia-powerd || true
  systemctl set-default graphical.target
  sed -i "s/^ENABLED=no/ENABLED=yes/" /etc/ufw/ufw.conf
  update-initramfs -u -k all
'

# Limpeza
chroot "$raiz" apt-get clean
rm -rf "$raiz"/tmp/* "$raiz"/var/lib/apt/lists/* "$raiz/usr/sbin/policy-rc.d" \
  "$raiz/etc/apt/apt.conf.d/99ca-extra" "$raiz"/var/log/*.log "$raiz"/var/log/apt/*
rm -f "$raiz/etc/resolv.conf" "$raiz/var/lib/dbus/machine-id"
: > "$raiz/etc/machine-id"
echo "Sistema pronto em $raiz"
