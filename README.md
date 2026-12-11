# Video Downloader

Aplicativo de desktop para Windows que baixa **vídeo (MP4)** ou **áudio (MP3)** a partir de um link, com uma interface em estilo terminal.

```
video-dl ~ » cole seu texto aqui▌                  [colar]    0 ↵

formato  [ vídeo · mp4 | áudio · mp3 ]    salvar em  C:\Users\voce\Downloads

[ baixar ↵ ]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
baixando 42%  ·  3.2 MB/s  ·  faltam 12s
```

## Como usar

1. Abra o **Video Downloader.exe**.
2. Cole o link no prompt (ou clique em **colar**).
3. Escolha **vídeo · mp4** ou **áudio · mp3**.
4. *(Opcional)* Clique no caminho ao lado de **salvar em** para trocar a pasta de destino. O padrão é **Downloads**.
5. Clique em **baixar** ou aperte **Enter**.
6. Ao terminar, use **abrir pasta** para ir direto ao arquivo.

Ao terminar, o indicador à direita mostra `0 ↵` (verde, sucesso) ou `1 ↵` (vermelho, erro) e o log explica o que aconteceu.

> Quem receber o `.exe` não precisa instalar Python nem FFmpeg: tudo vai embutido.

## Gerando o executável

Requisitos: Windows e [Python 3.10+](https://www.python.org/downloads/) (marque **Add Python to PATH** na instalação).

1. Dê dois cliques em `build.bat`.
2. Aguarde: ele instala as dependências, baixa o FFmpeg e compila.
3. O resultado fica em `dist\Video Downloader.exe`. Envie só esse arquivo.

## Rodando em modo desenvolvimento

```bash
pip install -r requirements.txt
python main.py          # ou: python -m video_downloader
```

Para baixar MP3 e juntar vídeo+áudio é preciso ter `ffmpeg.exe` e `ffprobe.exe` na raiz do projeto (o `build.bat` baixa os dois).

## Estrutura do projeto

```
main.py                     Ponto de entrada
build.bat                   Gera o .exe com PyInstaller
requirements.txt            Dependências de execução
requirements-dev.txt        Dependências de build
video_downloader/
├── app.py                  Monta as peças e abre a janela
├── config.py               Constantes (nome, pasta padrão, qualidade do MP3)
├── paths.py                Localiza ffmpeg (em dev e dentro do .exe)
├── core/
│   └── downloader.py       Download com yt-dlp; não conhece a interface
└── ui/
    ├── theme.py            Cores e fontes do visual de terminal
    ├── traffic_lights.py   Botões de janela estilo macOS
    └── main_window.py      Janela principal
```

**Princípios de design**

- **Separação de camadas:** `core` não importa nada de `ui`; pode ser reaproveitado em uma CLI ou testado isoladamente.
- **Thread-safe:** o download roda em outra thread e comunica-se com a janela por uma fila; só a thread da interface altera widgets.
- **Ajustes comuns:** qualidade do MP3 e pasta padrão em `config.py`; cores em `ui/theme.py`.

## Aviso legal

Use somente para baixar conteúdo que você tenha autorização para obter e respeite os termos de uso de cada site.

## Tecnologias

[Python](https://www.python.org/) · [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) · [yt-dlp](https://github.com/yt-dlp/yt-dlp) · [FFmpeg](https://ffmpeg.org/) · [PyInstaller](https://pyinstaller.org/)
