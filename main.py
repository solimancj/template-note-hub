import ctypes
import sys
import traceback
from tkinter import messagebox

from app.ui_main import TemplateNoteHubApp


def enable_dpi_awareness() -> None:
    """Keep fonts and UI crisp on high-DPI Windows displays."""
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


def main() -> None:
    enable_dpi_awareness()
    try:
        app = TemplateNoteHubApp()
        app.mainloop()
    except Exception as exc:
        details = traceback.format_exc()
        messagebox.showerror("Fatal Startup Error", f"Startup Error: {exc}\n\n{details}")


if __name__ == "__main__":
    main()