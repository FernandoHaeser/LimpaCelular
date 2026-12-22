# LimpaCelular

Acha, remove e bloqueia adware em celulares Android pelo cabo USB (adb). Feito para quem conserta celulares.
Funciona no Windows e no Linux (no macOS, pela linha de comando ou pelo código-fonte), sem conta, sem nuvem e sem instalar nada no computador. Na primeira vez, baixa
sozinho o adb do Google (precisa de internet).

![Apps encontrados](screenshots/linux-2-encontrados.png)

*Tela com dados de exemplo.*

## O que faz

- Acha apps que abrem anúncio por cima de outras telas e apps de espionagem conhecidos.
- Aponta apps vindos de fora das lojas que podem desenhar por cima de outros, instalar apps, controlar a tela
  (acessibilidade), ler notificações ou abrir uma tela inteira sozinhos.
- **Limpar tudo que for suspeito:** mostra o que achou e por quê, e só age depois da sua confirmação.
- **Remover e bloquear:** no lugar do adware entra um app vazio, sem ícone e sem código, com o mesmo nome de pacote.
  Cada um é assinado com uma chave nova e descartada, então não pode ser atualizado, só removido.
- **Confiar neste app:** para os falsos alarmes.

## Usar

1. No celular, ligue a **Depuração USB** (o programa explica como em "Mais > Como conectar o celular").
2. Abra `LimpaCelular.exe` (Windows) ou `LimpaCelular-x86_64.AppImage` (Linux, glibc 2.39 ou mais nova).
3. Clique em **Verificar celular**. Na primeira vez, aceite baixar o adb.

Listas, registro das ações e o adb ficam na pasta `LimpaCelular` do usuário.

## Linha de comando

Os arquivos `LimpaCelular-cli-*` das releases rodam no terminal em Windows, Linux (glibc 2.35 ou mais nova) e macOS
(`arm64` para chips Apple, `x86_64` para Intel), sem Python e sem janela.

```sh
./LimpaCelular-cli                  # tela cheia no terminal: verificar, marcar e limpar
./LimpaCelular-cli --baixar-adb     # só na primeira vez; vale o aceite dos termos do Android SDK
./LimpaCelular-cli --verificar      # não muda nada no celular
./LimpaCelular-cli --limpar         # mostra o que faria e pergunta antes
./LimpaCelular-cli --ajuda          # os demais comandos
```

No Windows é `LimpaCelular-cli.exe`. No macOS o arquivo não é assinado pela Apple; se o sistema bloquear, rode uma vez
`xattr -d com.apple.quarantine LimpaCelular-cli`.

Na tela cheia (`--tui`, ou abrindo sem argumentos) as ações são as mesmas da janela, com as mesmas
confirmações; as teclas aparecem no rodapé. No Windows, um duplo clique no `LimpaCelular-cli.exe` já a abre.

## Usar com uma IA (skill)

Este repositório também é uma skill ([SKILL.md](SKILL.md)) para assistentes que rodam comandos no computador onde o
celular está ligado (Claude Code, Codex, Cursor, OpenCode e outros). Chat no navegador ou no celular não serve.
Precisa de Python 3.9 ou mais novo.

```sh
npx skills add -g burnermanx/LimpaCelular     # precisa do Node 22.20 ou mais novo
```

Sem Node, clone o repositório na pasta de skills do seu assistente (no Claude Code,
`git clone https://github.com/burnermanx/LimpaCelular ~/.claude/skills/limpacelular`). Depois peça, por exemplo,
"tem vírus no celular que liguei no cabo".

A IA mostra o que achou e pede sua confirmação antes de mexer. A lista de apps suspeitos do celular vai para o
provedor da IA que você usar; a janela do programa não envia nada.

## Limites

- A detecção usa o histórico recente de telas, que o Android guarda por pouco tempo.
- Não detecta golpes bancários, spam de notificações nem anúncio em janela flutuante.
- O bloqueio vale só para o nome de pacote bloqueado.
- O bloqueio foi testado num Samsung Galaxy M52 (Android 13). Outros aparelhos, antivírus ou o Play Protect podem
  agir de outra forma.
- O `.exe` foi testado num Windows 10 em máquina virtual, verificando o celular. **Ainda não testado:** o celular
  ligado por cabo USB num Windows (driver do fabricante).
- No macOS, nenhum celular foi ligado por cabo ainda.

## Gerar os pacotes

No Linux, com Docker, Wine, ImageMagick, e curl:

```sh
./empacotar.sh
```

No GitHub, o workflow **Pacotes** gera o zip do Windows, o AppImage e a linha de comando dos três sistemas quando uma
release é publicada, e anexa tudo a ela. A tag da release (ex.: `v1.0.0`) vira a versão mostrada no programa. Antes de publicar, ensaie em Actions > Pacotes > Run workflow.

Do código-fonte (Windows, Linux ou macOS): `pip install PySide6-Essentials` e `python3 limpacelular.py`.
Só a tela cheia: `python3 limpacelular.py --tui`, sem `pip install` (no Windows, `pip install windows-curses`).
No macOS a janela só roda do código-fonte; o pacote pronto é o da linha de comando.

Testes: `python3 teste.py`, `python3 teste_tui.py` e `QT_QPA_PLATFORM=offscreen python3 teste_janela.py`.

`python3 atualizar_listas.py` (precisa de PyYAML) atualiza a lista de espiões.

## Licenças

O código deste projeto é [MIT](LICENSE). O que vem de terceiros tem licença própria:

- `listas.py`: nomes de pacote de [AssoEchap/stalkerware-indicators](https://github.com/AssoEchap/stalkerware-indicators),
  [CC-BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Os pacotes gerados incluem o **Qt / PySide6** (LGPL v3).
- O `LimpaCelular-cli.exe` inclui o [windows-curses](https://github.com/zephyrproject-rtos/windows-curses)
  (licença PSF) e o PDCurses (domínio público).
- O **adb** não é distribuído: o programa o baixa do
  [Android SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools), com o aceite do usuário
  aos [termos do Android SDK](https://developer.android.com/studio/terms).
