"""Serviço de download baseado em yt-dlp.

Esta camada não conhece a interface: ela recebe um pedido e avisa o andamento
por callbacks. Assim pode ser testada ou reaproveitada (ex.: em uma CLI).
"""
import threading
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Callable

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

from video_downloader.config import MP3_QUALITY


class MediaFormat(str, Enum):
    MP3 = "mp3"
    MP4 = "mp4"


@dataclass(frozen=True)
class DownloadRequest:
    url: str
    media_format: MediaFormat
    destination: Path


@dataclass(frozen=True)
class Progress:
    """Andamento de um download. `fraction` vai de 0.0 a 1.0."""
    fraction: float
    speed_bytes: float | None = None
    eta_seconds: int | None = None


class DownloadFailed(Exception):
    """Falha de download com mensagem já legível para o usuário."""


class DownloadCancelled(Exception):
    """O usuário cancelou o download."""


ProgressCallback = Callable[[Progress], None]
ProcessingCallback = Callable[[], None]


class VideoDownloader:
    def __init__(self, ffmpeg_dir: Path) -> None:
        self._ffmpeg_dir = ffmpeg_dir

    def download(
        self,
        request: DownloadRequest,
        on_progress: ProgressCallback,
        on_processing: ProcessingCallback,
        cancel_event: threading.Event,
    ) -> None:
        """Baixa o arquivo (bloqueante).

        Levanta `DownloadFailed` em caso de erro e `DownloadCancelled` se
        `cancel_event` for acionado. Deve ser chamado fora da thread da interface.
        """
        options = self._build_options(
            request, on_progress, on_processing, cancel_event)
        try:
            request.destination.mkdir(parents=True, exist_ok=True)
            with YoutubeDL(options) as ydl:
                ydl.download([request.url])
        except DownloadCancelled:
            raise
        except DownloadError as error:
            # O yt-dlp pode embrulhar a exceção do hook; o evento é a fonte da verdade.
            if cancel_event.is_set():
                raise DownloadCancelled from error
            # O yt-dlp prefixa a mensagem com "ERROR: "; removemos o ruído.
            raise DownloadFailed(str(error).removeprefix("ERROR: ")) from error
        except OSError as error:
            raise DownloadFailed(f"Erro ao acessar a pasta: {error}") from error

    def _build_options(
        self,
        request: DownloadRequest,
        on_progress: ProgressCallback,
        on_processing: ProcessingCallback,
        cancel_event: threading.Event,
    ) -> dict[str, Any]:
        def hook(data: dict[str, Any]) -> None:
            # Lançar aqui é a forma de o yt-dlp interromper o download em curso.
            if cancel_event.is_set():
                raise DownloadCancelled
            self._handle_hook(data, on_progress, on_processing)

        options: dict[str, Any] = {
            "outtmpl": str(request.destination / "%(title).180B.%(ext)s"),
            "ffmpeg_location": str(self._ffmpeg_dir),
            "noplaylist": True,
            "windowsfilenames": True,
            "progress_hooks": [hook],
            "quiet": True,
            "no_warnings": True,
        }
        options.update(self._format_options(request.media_format))
        return options

    @staticmethod
    def _format_options(media_format: MediaFormat) -> dict[str, Any]:
        if media_format is MediaFormat.MP3:
            return {
                "format": "bestaudio/best",
                "postprocessors": [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": MP3_QUALITY,
                }],
            }
        # Prefere streams já em MP4/M4A (evita recodificar); cai para o melhor disponível.
        return {
            "format": (
                "bestvideo[ext=mp4]+bestaudio[ext=m4a]/"
                "bestvideo+bestaudio/best[ext=mp4]/best"
            ),
            "merge_output_format": "mp4",
        }

    @staticmethod
    def _handle_hook(
        data: dict[str, Any],
        on_progress: ProgressCallback,
        on_processing: ProcessingCallback,
    ) -> None:
        """Traduz o dicionário do yt-dlp para os callbacks tipados."""
        status = data.get("status")
        if status == "downloading":
            total = data.get("total_bytes") or data.get("total_bytes_estimate")
            if not total:
                return
            on_progress(Progress(
                fraction=min(data.get("downloaded_bytes", 0) / total, 1.0),
                speed_bytes=data.get("speed"),
                eta_seconds=data.get("eta"),
            ))
        elif status == "finished":
            on_processing()
