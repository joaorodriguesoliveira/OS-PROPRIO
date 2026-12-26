# OS Próprio

Sistema operacional para trabalho e jogos: kernel Linux oficial sem patches, base Debian 13, desktop no estilo do Mac e jogos por Vulkan com os ajustes que o SteamOS e o Bazzite usam. Pensado para um PC com GeForce GTX 1660.

| Parte | O que é |
| --- | --- |
| Kernel | Linux 7.3 LTS do GitHub, sem patches, com configuração própria (`kernel/osproprio.config`) |
| Base | Debian 13 |
| Vídeo | Driver aberto oficial da NVIDIA, com Vulkan em 64 e 32 bits |
| Desktop | KDE Plasma (Wayland) com barra no topo e dock |
| Jogos | Steam, gamescope, GameMode, MangoHud, vkBasalt, Lutris e Wine |

![Desktop do OS Próprio](imagens/desktop.png)

## Instalar

1. Abra a página [Gerar ISO](https://github.com/joaorodriguesoliveira/OS-PROPRIO/actions/workflows/iso.yml) com sua conta do GitHub aberta, entre na execução verde mais recente e baixe `os-proprio-1.0-amd64.iso` em **Artifacts**. É um arquivo só, de 2,6 GB, e o GitHub o guarda por 90 dias. Para gerar outro, clique em **Run workflow** nessa página.
1. Grave a ISO em um pendrive de 8 GB ou mais com [Rufus](https://rufus.ie) ou [balenaEtcher](https://etcher.balena.io). O pendrive é apagado.
1. Na BIOS do PC, **desligue o Secure Boot**. O kernel é seu, então não tem a assinatura da Microsoft.
1. Inicie pelo pendrive, experimente e abra **Instalar o OS Próprio**.

Instalar com a opção de apagar o disco remove o que estiver nele, inclusive o Windows. Faça uma cópia do que for importante antes.

## Usar

A tecla Windows faz o papel da Command:

| Atalho | Ação |
| --- | --- |
| Win + Espaço | Buscar programas e arquivos |
| Win + C / V / X / Z / A / S / F | Copiar, colar, cortar, desfazer, tudo, salvar, buscar |
| Win + T / W | Abrir e fechar aba |
| Win + Q | Fechar a janela |
| Win + Tab | Trocar de janela |
| Ctrl + ↑ | Ver todas as janelas |
| Win + Shift + 3 / 4 / 5 | Capturar a tela, uma área, ou escolher |
| Ctrl + Win + Q | Bloquear a tela |

**Jogar:** abra a Steam no dock. Para prioridade e medidor de FPS, coloque `jogo %command%` nas opções de inicialização do jogo. Para uma tela no estilo do SteamOS, saia da sessão e escolha **Modo Jogo** na tela de entrada.

**Tema escuro:** Configurações do sistema > Tema global > OS Próprio Escuro.

## O que já foi testado

Em máquina virtual, sem placa NVIDIA: iniciar pelo pendrive, instalar em disco (BIOS e UEFI), entrar no sistema instalado, desktop, dock, menus, busca, colar e fechar janela pelo teclado, e os ajustes de memória, rede e `ntsync`. O driver da NVIDIA compila para este kernel, e a lista oficial dele inclui a GTX 1660.

Ainda falta testar em um PC de verdade: a GTX 1660 em uso, jogos, Steam, o Modo Jogo, som, Wi-Fi e suspensão.

## Construir

O GitHub já faz isso a cada mudança no sistema, com o teste de início em BIOS e em UEFI (`.github/workflows/iso.yml`). Para fazer no seu PC, use um Debian ou Ubuntu com 60 GB livres:

```sh
sudo apt install debootstrap debian-archive-keyring curl rsync squashfs-tools xorriso mtools \
  dosfstools grub-pc-bin grub-efi-amd64-bin
sudo construir/kernel.sh 7.3.11   # a parte demorada
sudo construir/sistema.sh
sudo construir/iso.sh             # saida/os-proprio-1.0-amd64.iso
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
- `ferramentas/`: gera o papel de parede, o logotipo e as janelas, e testa a ISO
