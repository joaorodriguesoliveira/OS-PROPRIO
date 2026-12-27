#!/bin/bash
# Baixa as peças prontas do assistente de voz para dentro do sistema, conferindo cada uma.
# Uso (como root): construir/assistente.sh PASTA_DO_SISTEMA
set -euo pipefail
raiz=${1:?informe a pasta do sistema}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
voz=$raiz/usr/share/osproprio/assistente

baixar() { # ENDEREÇO SHA256 ARQUIVO
  curl -fsSL --retry 5 "$1" -o "$tmp/$3"
  echo "$2  $tmp/$3" | sha256sum -c --quiet
}
modelos=https://github.com/k2-fsa/sherpa-onnx/releases/download
pypi=https://files.pythonhosted.org/packages
llama=b13735

# Reconhecimento de fala: NVIDIA Parakeet TDT 0.6b v3 (CC-BY-4.0)
baixar $modelos/asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8.tar.bz2 \
  45894326b0394a80b928be7f80dad937e94275acd0ebbd8de356c95f4d539f9d ouvido.tar.bz2 &
# Voz: Kokoro v1.0, que tem uma voz feminina brasileira (Apache-2.0)
baixar $modelos/tts-models/kokoro-multi-lang-v1_0.tar.bz2 \
  554078e536e7f426be00f3bda601307dbc26b3baa3607af962abe61fe167c25c voz.tar.bz2 &
# Percebe quando alguém está falando: Silero VAD (MIT)
baixar $modelos/asr-models/silero_vad.onnx \
  9e2449e1087496d8d4caba907f23e0bd3f78d91fa552479bb9c23ac09cbb1fd6 silero_vad.onnx &
# Programa que roda os modelos de voz: sherpa-onnx (Apache-2.0)
baixar $pypi/8f/eb/b77acde02d9eee359436ade9239d9ade4351b09fbe85387a293f341c19ed/sherpa_onnx-1.13.8-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.whl \
  0e5d870fb0648befb94e260c11de4cf4b293b2a90a63e3a6a2869be698927bc4 sherpa.whl &
baixar $pypi/b6/ca/e27c1fb5c54b181d4a5450f3d5c789d9da02eb42dc9b20cfdab5dda4c864/sherpa_onnx_core-1.13.8-py3-none-manylinux2014_x86_64.whl \
  4da90acf435373d7b2ba9cc0be806e7e274d28f63f5780880b5dea6721626e36 sherpa-core.whl &
# Programa que roda o modelo de linguagem, na placa de vídeo por Vulkan: llama.cpp (MIT)
baixar https://github.com/ggml-org/llama.cpp/releases/download/$llama/llama-$llama-bin-ubuntu-vulkan-x64.tar.gz \
  348fb8c0149be6f08a0e48d27cea763629a4440f384faddc5a9a401aba7e3a7b llama.tar.gz &
for p in $(jobs -p); do wait "$p"; done

mkdir -p "$voz/ouvido" "$voz/voz" "$raiz/usr/lib/osproprio/python" "$raiz/usr/lib/osproprio/llama"
tar xjf "$tmp/ouvido.tar.bz2" -C "$voz/ouvido" --strip-components=1 --no-same-owner --exclude='*/test_wavs'
tar xjf "$tmp/voz.tar.bz2" -C "$voz/voz" --strip-components=1 --no-same-owner \
  --exclude='*.fst' --exclude='*/dict' --exclude='*/lexicon-*'
cp "$tmp/silero_vad.onnx" "$voz/"
for w in sherpa sherpa-core; do
  python3 -m zipfile -e "$tmp/$w.whl" "$raiz/usr/lib/osproprio/python"
done
tar xzf "$tmp/llama.tar.gz" -C "$raiz/usr/lib/osproprio/llama" --strip-components=1 --no-same-owner \
  --wildcards '*/llama-server' '*/lib*.so*' '*/LICENSE'
chmod -R u=rwX,go=rX "$voz" "$raiz/usr/lib/osproprio"
