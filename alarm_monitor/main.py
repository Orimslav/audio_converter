"""
main.py – Entry point for the Python Alarm Monitor application.

Usage:
    python main.py
"""

import tkinter as tk
from tray_app import TrayApp


def main() -> None:
    # Hidden root window – tkinter event loop must run on the main thread.
    # NOTE: root.withdraw() on Windows prevents child Toplevel windows from appearing,
    # so we make the root transparent and off-screen instead of withdrawing it.
    root = tk.Tk()
    root.overrideredirect(True)       # no title bar / taskbar button
    root.geometry("1x1+0+0")          # 1×1 pixel at top-left corner
    root.attributes("-alpha", 0.0)    # fully transparent

    app = TrayApp(root)  # noqa: F841 – kept alive by root.mainloop()

    try:
        root.mainloop()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
