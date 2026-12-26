#!/bin/bash
# Baixa o kernel oficial do GitHub e compila os pacotes .deb, sem patches.
# Uso (como root): construir/kernel.sh 7.3.11
# Pode levar horas. Os pacotes ficam em saida/kernel/.
set -euo pipefail
versao=${1:?informe a versão, por exemplo 7.3.11}
serie=${versao%.*}
repo=$(realpath "$(dirname "$0")/..")
obra=${OBRA:-$repo/obra}
raiz=$obra/compilador
. "$repo/construir/comum.sh"

if [ ! -e "$raiz/.pronto" ]; then
  criar_debian "$raiz"
  cp "$repo/sistema/etc/apt/sources.list.d/debian.sources" "$raiz/etc/apt/sources.list.d/"
  rm -f "$raiz/etc/apt/sources.list"
  entrar "$raiz"
  chroot "$raiz" apt-get update
  chroot "$raiz" env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    build-essential flex bison bc libelf-dev libssl-dev libdw-dev pahole zstd debhelper \
    rsync cpio kmod python3 xz-utils gettext
  chroot "$raiz" env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    -t trixie-backports "linux-config-$serie"
  touch "$raiz/.pronto"
else
  entrar "$raiz"
fi

mkdir -p "$raiz/src/os" "$repo/saida/kernel"
[ -d "$raiz/src/linux-$versao" ] ||
  curl -fL "https://codeload.github.com/gregkh/linux/tar.gz/refs/tags/v$versao" | tar xz -C "$raiz/src"
cp "$repo"/kernel/* "$raiz/src/os/"
chroot "$raiz" /src/os/configurar.sh "/src/linux-$versao" \
  "/usr/src/linux-config-$serie/config.amd64_none_amd64.xz"
# Sem o pacote de depuração, que ocupa gigabytes
chroot "$raiz" env DEB_BUILD_PROFILES=pkg.linux-upstream.nokerneldbg make -C "/src/linux-$versao" -j"$(nproc)" \
  KBUILD_BUILD_USER=osproprio KBUILD_BUILD_HOST=osproprio KDEB_PKGVERSION="$versao-1" bindeb-pkg
cp "$raiz"/src/linux-{image,headers}-"$versao"-osproprio_"$versao"-1_amd64.deb "$repo/saida/kernel/"
ls -lh "$repo/saida/kernel"
