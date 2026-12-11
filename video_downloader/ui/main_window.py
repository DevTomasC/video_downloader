"""Janela principal: visual de terminal com fluxo guiado.

Fluxo: colar o link -> escolher formato e pasta -> baixar (botão ou Enter).
O download roda em uma thread separada; ela nunca mexe nos widgets diretamente,
apenas agenda ações na fila `_ui_queue`, que a thread da interface esvazia
periodicamente.
"""
import os
import queue
import threading
from pathlib import Path
from tkinter import TclError, filedialog
from typing import Callable

import customtkinter as ctk

from video_downloader.config import APP_NAME, DEFAULT_DOWNLOAD_DIR, PROMPT_USER
from video_downloader.core.downloader import (
    DownloadCancelled,
    DownloadFailed,
    DownloadRequest,
    MediaFormat,
    Progress,
    VideoDownloader,
)
from video_downloader.ui import theme
from video_downloader.ui.traffic_lights import TrafficLights

POLL_INTERVAL_MS = 50
CURSOR_ON_MS = 600
CURSOR_OFF_MS = 400
MAX_PATH_CHARS = 52

# Rótulos amigáveis do seletor de formato.
FORMAT_LABELS = {
    "vídeo · mp4": MediaFormat.MP4,
    "áudio · mp3": MediaFormat.MP3,
}

ctk.set_appearance_mode("dark")


class MainWindow(ctk.CTk):
    def __init__(self, downloader: VideoDownloader) -> None:
        super().__init__(fg_color=theme.WINDOW_BG)
        self._downloader = downloader
        self._destination = DEFAULT_DOWNLOAD_DIR
        self._busy = False
        self._cancel_event = threading.Event()
        # Ações vindas da thread de download, executadas na thread da interface.
        self._ui_queue: queue.Queue[Callable[[], None]] = queue.Queue()

        self.title(APP_NAME)
        self.geometry("780x520")
        self.minsize(680, 460)

        self._build_layout()
        self._log_line("1. cole o link   2. escolha o formato   3. baixar", theme.MUTED)
        self.after(POLL_INTERVAL_MS, self._drain_ui_queue)
        self._entry.focus()

    # ------------------------------------------------------------------ layout

    def _build_layout(self) -> None:
        terminal = ctk.CTkFrame(self, fg_color=theme.TERMINAL_BG, corner_radius=14)
        terminal.pack(fill="both", expand=True, padx=12, pady=12)
        terminal.grid_columnconfigure(0, weight=1)
        terminal.grid_rowconfigure(5, weight=1)

        self._build_title_dots(terminal).grid(
            row=0, column=0, sticky="w", padx=20, pady=(18, 14))
        self._build_prompt(terminal).grid(row=1, column=0, sticky="ew", padx=20)
        self._build_options(terminal).grid(
            row=2, column=0, sticky="ew", padx=20, pady=(16, 0))
        self._build_actions(terminal).grid(
            row=3, column=0, sticky="ew", padx=20, pady=(16, 0))
        self._build_progress(terminal).grid(
            row=4, column=0, sticky="ew", padx=20, pady=(14, 0))
        # Escondida só depois de posicionada; antes, o grid() a mostraria de novo.
        self._progress_frame.grid_remove()

        self._log = ctk.CTkTextbox(
            terminal, fg_color=theme.TERMINAL_BG, font=theme.FONT_SMALL,
            border_width=0, wrap="word", state="disabled")
        self._log.grid(row=5, column=0, sticky="nsew", padx=14, pady=(8, 12))

    def _build_title_dots(self, parent: ctk.CTkFrame) -> TrafficLights:
        return TrafficLights(
            parent,
            on_close=self.destroy,
            on_minimize=self.iconify,
            on_toggle_maximize=self._toggle_maximize,
        )

    def _toggle_maximize(self) -> None:
        self.state("normal" if self.state() == "zoomed" else "zoomed")

    def _build_prompt(self, parent: ctk.CTkFrame) -> ctk.CTkFrame:
        """Linha `usuario ~ » [link]  [colar]  código ↵`."""
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid_columnconfigure(2, weight=1)

        ctk.CTkLabel(
            frame, text=PROMPT_USER, font=theme.FONT, text_color=theme.GREEN,
        ).grid(row=0, column=0)
        ctk.CTkLabel(
            frame, text=" ~ » ", font=theme.FONT, text_color=theme.TEXT,
        ).grid(row=0, column=1)

        self._entry = ctk.CTkEntry(
            frame, placeholder_text="cole seu texto aqui", font=theme.FONT,
            fg_color="transparent", border_width=0, height=28,
            text_color=theme.TEXT, placeholder_text_color=theme.MUTED)
        self._entry.grid(row=0, column=2, sticky="ew")
        # Cursor em bloco roxo que pisca, como num terminal de verdade.
        self._entry._entry.configure(
            insertbackground=theme.PURPLE, insertwidth=8,
            insertontime=CURSOR_ON_MS, insertofftime=CURSOR_OFF_MS)
        self._entry.bind("<Return>", lambda _event: self._start_download())

        self._paste_button = self._ghost_button(
            frame, "colar", self._paste_from_clipboard, width=64)
        self._paste_button.grid(row=0, column=3, padx=(8, 0))

        # Mostra "0 ↵" (verde) após sucesso ou "1 ↵" (vermelho) após falha.
        self._exit_code = ctk.CTkLabel(frame, text="", font=theme.FONT_SMALL, width=36)
        self._exit_code.grid(row=0, column=4, padx=(8, 0))
        return frame

    def _build_options(self, parent: ctk.CTkFrame) -> ctk.CTkFrame:
        """Escolha de formato e da pasta de destino, cada uma com seu rótulo."""
        frame = ctk.CTkFrame(parent, fg_color="transparent")

        ctk.CTkLabel(
            frame, text="formato", font=theme.FONT_SMALL, text_color=theme.MUTED,
        ).pack(side="left")
        self._format = ctk.CTkSegmentedButton(
            frame, values=list(FORMAT_LABELS), font=theme.FONT_SMALL,
            fg_color=theme.WINDOW_BG, unselected_color=theme.WINDOW_BG,
            selected_color=theme.PURPLE, selected_hover_color=theme.PURPLE,
            unselected_hover_color=theme.HOVER, text_color=theme.TEXT,
            width=230, height=30)
        self._format.set("vídeo · mp4")
        self._format.pack(side="left", padx=(10, 24))

        ctk.CTkLabel(
            frame, text="salvar em", font=theme.FONT_SMALL, text_color=theme.MUTED,
        ).pack(side="left")
        self._folder_button = self._ghost_button(
            frame, self._folder_text(), self._choose_folder, text_color=theme.TEXT)
        self._folder_button.pack(side="left", padx=(6, 0))
        return frame

    def _build_actions(self, parent: ctk.CTkFrame) -> ctk.CTkFrame:
        """Botão principal de download e atalho para abrir a pasta."""
        frame = ctk.CTkFrame(parent, fg_color="transparent")

        self._download_button = ctk.CTkButton(
            frame, text="baixar  ↵", font=(theme.FONT_FAMILY, 14, "bold"),
            fg_color=theme.PURPLE, hover_color=theme.PURPLE_HOVER,
            text_color="white", width=150, height=36,
            command=self._start_download)
        self._download_button.pack(side="left")

        # Só aparece durante o download.
        self._cancel_button = self._ghost_button(
            frame, "cancelar", self._cancel_download, text_color=theme.RED)

        # Só aparece depois de um download concluído.
        self._open_button = self._ghost_button(
            frame, "abrir pasta", self._open_destination, text_color=theme.GREEN)
        return frame

    def _build_progress(self, parent: ctk.CTkFrame) -> ctk.CTkFrame:
        """Barra fina + texto de andamento; fica escondida quando ocioso."""
        self._progress_frame = ctk.CTkFrame(parent, fg_color="transparent")
        self._progress_frame.grid_columnconfigure(0, weight=1)

        self._progress_bar = ctk.CTkProgressBar(
            self._progress_frame, height=6, fg_color=theme.WINDOW_BG,
            progress_color=theme.PURPLE)
        self._progress_bar.set(0)
        self._progress_bar.grid(row=0, column=0, sticky="ew")

        self._progress_label = ctk.CTkLabel(
            self._progress_frame, text="", font=theme.FONT_SMALL,
            text_color=theme.MUTED, anchor="w")
        self._progress_label.grid(row=1, column=0, sticky="w", pady=(4, 0))
        return self._progress_frame

    @staticmethod
    def _ghost_button(
        parent, text: str, command: Callable[[], None],
        width: int = 0, text_color: str = theme.MUTED,
    ) -> ctk.CTkButton:
        """Botão discreto, só texto, com destaque ao passar o mouse."""
        return ctk.CTkButton(
            parent, text=text, command=command, font=theme.FONT_SMALL,
            fg_color="transparent", hover_color=theme.HOVER,
            text_color=text_color, height=30, width=width, anchor="w")

    # ---------------------------------------------------------------- ações

    def _paste_from_clipboard(self) -> None:
        try:
            text = self.clipboard_get().strip()
        except TclError:  # área de transferência vazia ou sem texto
            return
        self._entry.delete(0, "end")
        self._entry.insert(0, text)
        self._entry.focus()

    def _choose_folder(self) -> None:
        folder = filedialog.askdirectory(title="Escolha onde salvar o arquivo")
        if folder:
            self._destination = Path(folder)
            self._folder_button.configure(text=self._folder_text())
            self._open_button.pack_forget()

    def _cancel_download(self) -> None:
        self._cancel_event.set()
        self._cancel_button.configure(state="disabled", text="cancelando...")

    def _open_destination(self) -> None:
        os.startfile(self._destination)  # noqa: S606 - abre no Explorer (Windows)

    def _start_download(self) -> None:
        url = self._entry.get().strip()
        if self._busy:
            return
        if not url.lower().startswith(("http://", "https://")):
            self._finish(error="cole um link válido (começando com http:// ou https://)")
            return

        request = DownloadRequest(
            url=url,
            media_format=FORMAT_LABELS[self._format.get()],
            destination=self._destination,
        )
        self._cancel_event = threading.Event()
        self._set_busy(True)
        self._open_button.pack_forget()
        self._exit_code.configure(text="")
        self._progress_bar.set(0)
        self._progress_label.configure(text="preparando...")
        self._progress_frame.grid()
        self._log_line(f"$ baixar {request.media_format.value} {url}", theme.TEXT)
        threading.Thread(
            target=self._run_download, args=(request,), daemon=True).start()

    def _run_download(self, request: DownloadRequest) -> None:
        """Executa na thread de trabalho: só agenda ações, nunca toca nos widgets."""
        try:
            self._downloader.download(
                request,
                on_progress=lambda p: self._post(lambda: self._show_progress(p)),
                on_processing=lambda: self._post(self._show_processing),
                cancel_event=self._cancel_event,
            )
        except DownloadCancelled:
            self._post(self._finish_cancelled)
        except DownloadFailed as error:
            self._post(lambda: self._finish(error=str(error)))
        except Exception as error:  # noqa: BLE001 - nada pode matar a thread em silêncio
            self._post(lambda: self._finish(error=f"erro inesperado: {error}"))
        else:
            self._post(lambda: self._finish(saved_to=request.destination))

    # ------------------------------------------------- atualização da interface

    def _show_progress(self, progress: Progress) -> None:
        self._progress_bar.set(progress.fraction)
        parts = [f"baixando {progress.fraction * 100:.0f}%"]
        if progress.speed_bytes:
            parts.append(f"{progress.speed_bytes / 1_048_576:.1f} MB/s")
        if progress.eta_seconds is not None:
            parts.append(f"faltam {progress.eta_seconds}s")
        self._progress_label.configure(text="  ·  ".join(parts))

    def _show_processing(self) -> None:
        self._progress_bar.set(1)
        self._progress_label.configure(text="processando arquivo...")

    def _finish(self, saved_to: Path | None = None, error: str | None = None) -> None:
        self._set_busy(False)
        self._progress_frame.grid_remove()
        if error:
            self._log_line(f"✗ {error}", theme.RED)
            self._exit_code.configure(text="1 ↵", text_color=theme.RED)
            return
        self._log_line(f"✓ salvo em {saved_to}", theme.GREEN)
        self._exit_code.configure(text="0 ↵", text_color=theme.GREEN)
        self._entry.delete(0, "end")
        self._open_button.pack(side="left", padx=(12, 0))

    def _finish_cancelled(self) -> None:
        self._set_busy(False)
        self._progress_frame.grid_remove()
        self._log_line("■ download cancelado", theme.MUTED)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        for widget in (
            self._entry, self._format, self._folder_button,
            self._paste_button, self._download_button,
        ):
            widget.configure(state=state)
        self._download_button.configure(text="baixando..." if busy else "baixar  ↵")
        if busy:
            self._cancel_button.configure(state="normal", text="cancelar")
            self._cancel_button.pack(side="left", padx=(12, 0))
        else:
            self._cancel_button.pack_forget()
            self._entry.focus()

    def _log_line(self, text: str, color: str) -> None:
        tag = f"color_{color}"
        self._log.tag_config(tag, foreground=color)
        self._log.configure(state="normal")
        self._log.insert("end", text + "\n", tag)
        self._log.configure(state="disabled")
        self._log.see("end")

    # ------------------------------------------------------------- utilitários

    def _post(self, action: Callable[[], None]) -> None:
        """Agenda `action` para rodar na thread da interface (seguro entre threads)."""
        self._ui_queue.put(action)

    def _drain_ui_queue(self) -> None:
        while True:
            try:
                self._ui_queue.get_nowait()()
            except queue.Empty:
                break
        self.after(POLL_INTERVAL_MS, self._drain_ui_queue)

    def _folder_text(self) -> str:
        text = str(self._destination)
        if len(text) > MAX_PATH_CHARS:
            text = "..." + text[-(MAX_PATH_CHARS - 3):]
        return text
