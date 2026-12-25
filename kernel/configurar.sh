#!/bin/bash
# Aplica a configuração do OS Próprio a um código-fonte do kernel e confere se ela pegou.
# Uso: configurar.sh PASTA_DO_KERNEL CONFIG_BASE(.xz)
set -euo pipefail
frag=$(realpath "$(dirname "$0")/osproprio.config")
base=$(realpath "$2")
cd "$1"
xz -dc "$base" > .config
scripts/kconfig/merge_config.sh -m .config "$frag" > /dev/null
make olddefconfig > /dev/null
erro=0
while read -r l; do
  case "$l" in
    CONFIG_*) grep -qxF -- "$l" .config || { echo "não aplicado: $l"; erro=1; } ;;
    "# CONFIG_"*" is not set") o=${l#\# }; o=${o% is not set}
      if grep -q "^$o=" .config; then echo "ainda ligado: $o"; erro=1; fi ;;
  esac
done < "$frag"
exit $erro
