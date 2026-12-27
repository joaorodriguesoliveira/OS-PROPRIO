# OS Próprio

Sistema operacional para trabalho e jogos: kernel Linux oficial sem patches, base Debian 13, desktop no estilo do Mac e jogos por Vulkan com os ajustes que o SteamOS e o Bazzite usam. Pensado para um PC com GeForce GTX 1660.

| Parte | O que é |
| --- | --- |
| Kernel | Linux 7.3 LTS do GitHub, sem patches, com configuração própria (`kernel/osproprio.config`) |
| Base | Debian 13 |
| Vídeo | Driver aberto oficial da NVIDIA, com Vulkan em 64 e 32 bits |
| Desktop | KDE Plasma (Wayland) com barra no topo e dock |
| Assistente | Sofia, por voz, rodando só no PC |
| Jogos | Steam, gamescope, GameMode, MangoHud, vkBasalt, Lutris e Wine |

![Desktop do OS Próprio](imagens/desktop.png)

## Instalar

1. Abra a página [Gerar ISO](https://github.com/joaorodriguesoliveira/OS-PROPRIO/actions/workflows/iso.yml) com sua conta do GitHub aberta, entre na execução verde mais recente e baixe `os-proprio-1.2-amd64.iso` em **Artifacts**. É um arquivo só, de cerca de 3,6 GB, e o GitHub o guarda por 90 dias. Para gerar outro, clique em **Run workflow** nessa página.
1. Grave a ISO em um pendrive de 8 GB ou mais com [Rufus](https://rufus.ie) ou [balenaEtcher](https://etcher.balena.io). O pendrive é apagado.
1. Na BIOS do PC, **desligue o Secure Boot**. O kernel é seu, então não tem a assinatura da Microsoft.
1. Inicie pelo pendrive. A Sofia aparece sozinha, pergunta se você quer instalar ou só experimentar e acompanha cada etapa da instalação.

Instalar com a opção de apagar o disco remove o que estiver nele, inclusive o Windows. Faça uma cópia do que for importante antes.

## Usar

A tecla Windows faz o papel da Command:

| Atalho | Ação |
| --- | --- |
| Win + Espaço | Buscar programas e arquivos |
| Win + Shift + Espaço | Falar com a assistente |
| Win + C / V / X / Z / A / S / F | Copiar, colar, cortar, desfazer, tudo, salvar, buscar |
| Win + T / W | Abrir e fechar aba |
| Win + Q | Fechar a janela |
| Win + Tab | Trocar de janela |
| Ctrl + ↑ | Ver todas as janelas |
| Win + Shift + 3 / 4 / 5 | Capturar a tela, uma área, ou escolher |
| Ctrl + Win + Q | Bloquear a tela |

**Jogar:** abra a Steam no dock. Para prioridade e medidor de FPS, coloque `jogo %command%` nas opções de inicialização do jogo. Para uma tela no estilo do SteamOS, saia da sessão e escolha **Modo Jogo** na tela de entrada.

**Tema escuro:** Configurações do sistema > Tema global > OS Próprio Escuro.

## Assistente de voz

A Sofia aparece sozinha já no pendrive: explica cada etapa do instalador e responde às dúvidas comuns. Na primeira entrada do sistema instalado, ela pergunta seu nome e configura com você a internet, o visual, o e-mail e a agenda. Dá para responder falando, clicando ou escrevendo.

![Sofia ao lado do instalador](imagens/sofia-instalador.jpg)

Nessa parte ela segue um roteiro (`recepcao.py`) e funciona sem internet. A conversa livre começa depois de baixar o modelo de inteligência (3,4 GB), o que ela oferece na primeira entrada.

Depois disso, aperte **Win + Shift + Espaço** ou clique na bola azul da barra e fale. Tudo roda neste computador, sem custo e sem enviar nada para fora.

| Peça, por exemplo | O que ela faz |
| --- | --- |
| "Marca dentista amanhã às três" | Cria, muda, mostra e apaga compromissos |
| "Me lembra de tirar o bolo em vinte minutos" | Avisa em voz alta na hora |
| "Chegou algum e-mail da Ana?" | Lista, lê e resume; prepara a resposta para você enviar |
| "Vamos assistir esse vídeo juntos" | Acompanha as falas e olha a tela quando você pergunta algo |
| "Pausa", "volta 30 segundos", "volume em 40" | Controla vídeo, música e som |
| "Abre a Steam", "procura meu currículo", "anota aí" | Abre programas, sites e arquivos, e guarda notas |

**E-mail e agenda:** entre na sua conta uma vez no Thunderbird. A Sofia lê o que ele já baixou, então não precisa da sua senha. O que ela marca aparece no Thunderbird, no calendário "Assistente"; calendários do Google e de outras contas ela só lê.

**Chamar pelo nome:** vem desligado. Clique com o botão direito na bola azul e ligue **Atender quando eu disser "Sofia"**. O microfone fica aberto, mas nada é gravado.

**Segurança:** ela nunca envia e-mail sozinha, e pergunta antes de apagar compromissos ou desligar o PC. Depois de ler e-mails, agenda, arquivos ou a tela, pergunta antes de quase toda ação, para um texto malicioso não dar ordens a ela.

**Limites:** é um modelo pequeno, que pode errar. Não sabe notícias nem fatos recentes; para isso, abre uma pesquisa. Após 5 minutos parada, devolve a memória de vídeo para os jogos.

As peças são o modelo [Qwen3.5 4B](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF) (Apache 2.0) no [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT), o reconhecimento de fala [NVIDIA Parakeet](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) (CC BY 4.0) e a voz "Dora" do [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) (Apache 2.0), os dois no [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) (Apache 2.0).

## O que já foi testado

Em máquina virtual, sem placa NVIDIA: iniciar pelo pendrive, instalar em disco (BIOS e UEFI), entrar no sistema instalado, desktop, dock, menus, busca, colar e fechar janela pelo teclado, e os ajustes de memória, rede e `ntsync`. O driver da NVIDIA compila para este kernel, e a lista oficial dele inclui a GTX 1660.

Ainda falta testar em um PC de verdade: a GTX 1660 em uso, jogos, Steam, o Modo Jogo, som, Wi-Fi e suspensão.

O assistente é testado a cada mudança com os modelos de verdade (`ferramentas/testar-assistente.py`), mas com voz sintética. Falta testar com voz de gente, microfone, contas de e-mail reais e a velocidade na GTX 1660.

## Construir

O GitHub já faz isso a cada mudança no sistema, com o teste de início em BIOS e em UEFI (`.github/workflows/iso.yml`). Para fazer no seu PC, use um Debian ou Ubuntu com 60 GB livres:

```sh
sudo apt install debootstrap debian-archive-keyring curl rsync squashfs-tools xorriso mtools \
  dosfstools grub-pc-bin grub-efi-amd64-bin
sudo construir/kernel.sh 7.3.11   # a parte demorada
sudo construir/sistema.sh
sudo construir/iso.sh             # saida/os-proprio-1.2-amd64.iso
```

## Atualizar

Os programas, o desktop e o driver se atualizam pela Discover ou com `sudo apt update && sudo apt full-upgrade`.

O kernel é compilado aqui, então **não se atualiza sozinho**. Quando sair uma versão nova da linha 7.3, rode `construir/kernel.sh` com ela e instale os pacotes de `saida/kernel/` com `sudo apt install ./linux-*.deb`. O driver da NVIDIA é recompilado junto.

## Pastas

- `kernel/`: configuração do kernel e o script que a aplica
- `pacotes/`: programas instalados
- `sistema/`: arquivos copiados para dentro do sistema (ajustes, visual, instalador)
- `construir/`: scripts que geram o kernel, o sistema e a ISO
- `imagens/`: capturas de tela
- `ferramentas/`: gera o papel de parede, o logotipo e as janelas, e testa a ISO e o assistente
