"""
alarm_form.py – Alarm popup window.

Replicates AlarmForm.cs:
  - 900 x 350 px, TopMost, FixedDialog, no Min/Max buttons
  - Company logo on the left (100 x 100 px)
  - Large "!!! Alarm !!!" label (42pt bold)
  - Mute button "🔇" at the bottom (height 80, 28pt)
  - Enter key = ACK (mute)
"""

import os
import tkinter as tk
from typing import Callable

from PIL import Image, ImageTk

LOGO_PATH = os.path.join(os.path.dirname(__file__), "img", "orimslav_logo_transparent.png")
LOGO_SIZE = 100  # px – displayed size in the window


class AlarmForm(tk.Toplevel):
    def __init__(self, parent: tk.Tk, on_ack: Callable[[], None], alarm_text: str = "!!! Alarm !!!") -> None:
        super().__init__(parent)
        self._on_ack = on_ack
        self._logo_imgs = []  # keep references so GC doesn't collect them

        self.title("ALARM")
        self.resizable(False, False)
        self.attributes("-topmost", True)

        self.geometry("900x350")
        self._center()

        # X button closes the visual window (sound keeps playing) – same as C# original.
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        # ---- Mute button (packed first so it anchors to bottom) ----
        btn = tk.Button(
            self,
            text="\U0001F507",  # 🔇
            font=("Segoe UI Emoji", 28),
            height=3,
            command=self._ack,
        )
        btn.pack(fill=tk.X, side=tk.BOTTOM)

        # ---- Content frame (logo + alarm text side by side) ----
        content = tk.Frame(self)
        content.pack(fill=tk.BOTH, expand=True)

        # Logo on the left
        self._load_logo(content, side=tk.LEFT)

        # Alarm text fills the middle
        label = tk.Label(
            content,
            text=alarm_text,
            font=("Arial", 42, "bold"),
            anchor="center",
        )
        label.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Logo on the right (mirrored)
        self._load_logo(content, side=tk.RIGHT)

        # Enter key = ACK
        self.bind("<Return>", lambda _e: self._ack())

        self.deiconify()
        self.focus_force()

    def _load_logo(self, parent: tk.Frame, side: str = tk.LEFT) -> None:
        try:
            img = Image.open(LOGO_PATH).convert("RGBA")
            img = img.resize((LOGO_SIZE, LOGO_SIZE), Image.LANCZOS)
            photo = ImageTk.PhotoImage(img)
            # Keep reference to prevent GC (store in a list to support two logos)
            if not hasattr(self, "_logo_imgs"):
                self._logo_imgs = []
            self._logo_imgs.append(photo)
            pad = (20, 10) if side == tk.LEFT else (10, 20)
            logo_label = tk.Label(parent, image=photo, bd=0)
            logo_label.pack(side=side, padx=pad, pady=10)
        except Exception:
            pass  # logo is optional – silently skip if file missing

    def _center(self) -> None:
        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw - 900) // 2
        y = (sh - 350) // 2
        self.geometry(f"900x350+{x}+{y}")

    def _ack(self) -> None:
        self._on_ack()

    def bring_to_front(self) -> None:
        self.lift()
        self.focus_force()
