"""Resolução de caminhos, com suporte ao executável gerado pelo PyInstaller."""
import sys
from pathlib import Path


def bundled_binaries_dir() -> Path:
    """Pasta onde estão ffmpeg/ffprobe.

    No .exe (PyInstaller --onefile) os arquivos são extraídos em `sys._MEIPASS`;
    em desenvolvimento ficam na raiz do projeto.
    """
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent
