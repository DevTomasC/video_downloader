"""Os três botões de janela no estilo macOS (fechar, minimizar, maximizar)."""
import tkinter as tk
from typing import Callable

from video_downloader.ui import theme

DOT_SIZE = 14
DOT_GAP = 8


class TrafficLights(tk.Canvas):
    """Círculos coloridos; ao passar o mouse, os três mostram o ícone da ação.

    Usa Canvas (e não botões) para garantir círculos perfeitos: botões têm
    largura mínima e acabam virando pílulas.
    """

    def __init__(
        self,
        parent,
        on_close: Callable[[], None],
        on_minimize: Callable[[], None],
        on_toggle_maximize: Callable[[], None],
    ) -> None:
        width = 3 * DOT_SIZE + 2 * DOT_GAP
        super().__init__(
            parent, width=width, height=DOT_SIZE, bg=theme.TERMINAL_BG,
            highlightthickness=0, cursor="hand2")
        self._glyphs: list[int] = []
        # (cor, ícone mostrado no hover, ação)
        buttons = (
            (theme.DOT_RED, "×", on_close),
            (theme.DOT_YELLOW, "–", on_minimize),
            (theme.DOT_GREEN, "+", on_toggle_maximize),
        )
        for index, (color, glyph, action) in enumerate(buttons):
            self._add_dot(index, color, glyph, action)

        self.bind("<Enter>", lambda _e: self._show_glyphs(True))
        self.bind("<Leave>", lambda _e: self._show_glyphs(False))

    def _add_dot(
        self, index: int, color: str, glyph: str, action: Callable[[], None],
    ) -> None:
        x = index * (DOT_SIZE + DOT_GAP)
        center = (x + DOT_SIZE / 2, DOT_SIZE / 2)
        dot = self.create_oval(
            x, 0, x + DOT_SIZE - 1, DOT_SIZE - 1, fill=color, outline=color)
        text = self.create_text(
            *center, text=glyph, fill="#3a2a00", state="hidden",
            font=(theme.FONT_FAMILY, 10, "bold"))
        self._glyphs.append(text)
        for item in (dot, text):
            self.tag_bind(item, "<Button-1>", lambda _e, fn=action: fn())

    def _show_glyphs(self, visible: bool) -> None:
        for glyph in self._glyphs:
            self.itemconfigure(glyph, state="normal" if visible else "hidden")
