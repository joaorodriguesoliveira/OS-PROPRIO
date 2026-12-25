# Funções usadas pelos scripts de construção.
[ "$(id -u)" = 0 ] || { echo "rode como root (sudo)" >&2; exit 1; }

criar_debian() { # PASTA: Debian 13 mínimo
  debootstrap --variant=minbase --include=ca-certificates \
    --components=main,contrib,non-free,non-free-firmware \
    --keyring=/usr/share/keyrings/debian-archive-keyring.gpg \
    trixie "$1" https://deb.debian.org/debian
}

entrar() { # PASTA: monta o que um chroot precisa e desmonta ao terminar
  raiz_montada=$1
  trap sair EXIT
  local m
  for m in proc sys dev dev/pts; do
    mountpoint -q "$1/$m" || mount --bind "/$m" "$1/$m"
  done
  cp /etc/resolv.conf "$1/etc/resolv.conf"
  # Rede com certificado próprio (proxy de empresa): CA_EXTRA=/caminho/ca.pem
  if [ -n "${CA_EXTRA:-}" ]; then
    cp "$CA_EXTRA" "$1/tmp/ca-extra.pem"
    echo 'Acquire::https::CAInfo "/tmp/ca-extra.pem";' > "$1/etc/apt/apt.conf.d/99ca-extra"
  fi
}

sair() {
  local m
  for m in dev/pts dev sys proc; do
    ! mountpoint -q "$raiz_montada/$m" || umount "$raiz_montada/$m"
  done
}
