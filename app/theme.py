import tkinter as tk
from tkinter import ttk

COLORS = {
    "bg": "#1E1E2E",          # Main window background
    "surface": "#181825",     # Cards / inputs / lists
    "panel_item": "#252538",  # Unselected list/tab items
    "control": "#313244",     # Default buttons / borders
    "control_hover": "#45475A",
    "control_active": "#585B70",
    "border": "#45475A",
    "border_subtle": "#313244",
    "text": "#CDD6F4",
    "subtext": "#A6ADC8",
    "muted": "#6C7086",
    "crust": "#11111B",       # Dark text on bright accent buttons
    "accent": "#89B4FA",      # Blue
    "green": "#A6E3A1",
    "teal": "#94E2D5",
    "yellow": "#F9E2AF",
    "mauve": "#CBA6F7",
    "red": "#F38BA8",
    "danger_bg": "#452434",
    "danger_hover": "#5E3147",
}

FONTS = {
    "header": ("Segoe UI", 14, "bold"),
    "section": ("Segoe UI", 9, "bold"),
    "title_input": ("Segoe UI", 11, "bold"),
    "ui": ("Segoe UI", 10),
    "ui_bold": ("Segoe UI", 10, "bold"),
    "small": ("Segoe UI", 9),
    "editor": ("Consolas", 11),
}


def configure_ttk_styles(root: tk.Tk) -> None:
    """Apply clean Catppuccin Mocha dark styling to ttk widgets."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    # Combobox dropdown popup colors
    root.option_add("*TCombobox*Listbox.background", COLORS["surface"])
    root.option_add("*TCombobox*Listbox.foreground", COLORS["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", COLORS["accent"])
    root.option_add("*TCombobox*Listbox.selectForeground", COLORS["crust"])
    root.option_add("*TCombobox*Listbox.font", FONTS["ui"])

    style.configure(
        "Dark.TCombobox",
        fieldbackground=COLORS["panel_item"],
        background=COLORS["panel_item"],
        foreground=COLORS["text"],
        arrowcolor=COLORS["accent"],
        bordercolor=COLORS["border_subtle"],
        lightcolor=COLORS["panel_item"],
        darkcolor=COLORS["panel_item"],
        padding=(8, 5),
        relief="flat",
    )
    style.map(
        "Dark.TCombobox",
        fieldbackground=[("readonly", COLORS["panel_item"]), ("active", COLORS["control"])],
        background=[("readonly", COLORS["panel_item"]), ("active", COLORS["control"])],
        foreground=[("readonly", COLORS["text"])],
        bordercolor=[("focus", COLORS["accent"]), ("hover", COLORS["accent"])],
    )

    # Clean arrowless vertical scrollbar for the Content editor
    try:
        style.layout(
            "Dark.Vertical.TScrollbar",
            [
                (
                    "Vertical.Scrollbar.trough",
                    {
                        "sticky": "ns",
                        "children": [
                            ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"}),
                        ],
                    },
                )
            ],
        )
    except tk.TclError:
        pass

    style.configure(
        "Dark.Vertical.TScrollbar",
        background=COLORS["control"],
        troughcolor=COLORS["bg"],
        bordercolor=COLORS["bg"],
        lightcolor=COLORS["control"],
        darkcolor=COLORS["control"],
        gripcount=0,
        width=10,
        relief="flat",
    )
    style.map(
        "Dark.Vertical.TScrollbar",
        background=[("pressed", COLORS["accent"]), ("active", COLORS["control_active"])],
    )


class StyledButton(tk.Button):
    """Flat dark-themed button with smooth hover transitions."""

    def __init__(
        self,
        parent,
        text: str = "",
        command=None,
        bg: str = COLORS["control"],
        fg: str = COLORS["text"],
        hover_bg: str | None = None,
        font=FONTS["small"],
        padx: int = 10,
        pady: int = 5,
        **kwargs,
    ):
        self._bg = bg
        self._fg = fg
        self._hover_bg = hover_bg or self._default_hover(bg)
        self._border_idle = COLORS["border_subtle"] if bg in (COLORS["control"], COLORS["danger_bg"]) else bg

        super().__init__(
            parent,
            text=text,
            command=command,
            bg=self._bg,
            fg=self._fg,
            activebackground=self._hover_bg,
            activeforeground=self._fg,
            font=font,
            relief=tk.FLAT,
            bd=0,
            highlightthickness=1,
            highlightbackground=self._border_idle,
            highlightcolor=COLORS["accent"],
            cursor="hand2",
            padx=padx,
            pady=pady,
            **kwargs,
        )
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    @staticmethod
    def _default_hover(bg: str) -> str:
        if bg == COLORS["control"]:
            return COLORS["control_hover"]
        if bg == COLORS["danger_bg"]:
            return COLORS["danger_hover"]
        return bg

    def set_colors(self, bg: str, fg: str | None = None, hover_bg: str | None = None) -> None:
        self._bg = bg
        if fg is not None:
            self._fg = fg
        self._hover_bg = hover_bg or self._default_hover(bg)
        self._border_idle = COLORS["border_subtle"] if bg in (COLORS["control"], COLORS["danger_bg"]) else bg
        self.configure(
            bg=self._bg,
            fg=self._fg,
            activebackground=self._hover_bg,
            activeforeground=self._fg,
            highlightbackground=self._border_idle,
        )

    def _on_enter(self, _event=None) -> None:
        self.configure(bg=self._hover_bg, highlightbackground=COLORS["accent"])

    def _on_leave(self, _event=None) -> None:
        self.configure(bg=self._bg, highlightbackground=self._border_idle)