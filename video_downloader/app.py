"""Composição da aplicação: liga o núcleo de download à interface."""
from video_downloader.core.downloader import VideoDownloader
from video_downloader.paths import bundled_binaries_dir
from video_downloader.ui.main_window import MainWindow


def run() -> None:
    """Cria as dependências e abre a janela principal."""
    downloader = VideoDownloader(ffmpeg_dir=bundled_binaries_dir())
    MainWindow(downloader).mainloop()
