import tkinter as tk
from tkinter import ttk

from app.theme import COLORS, FONTS, StyledButton


def _center_over_parent(dialog: tk.Toplevel, parent: tk.Misc, width: int, height: int) -> None:
    dialog.update_idletasks()
    px = parent.winfo_rootx()
    py = parent.winfo_rooty()
    pw = parent.winfo_width()
    ph = parent.winfo_height()
    x = px + max(0, (pw - width) // 2)
    y = py + max(0, (ph - height) // 2)
    dialog.geometry(f"{width}x{height}+{x}+{y}")


def show_input_prompt(parent: tk.Misc, title: str, prompt_text: str, default_val: str = "") -> str | None:
    """Dark-themed modal single-line input dialog."""
    result: dict[str, str | None] = {"value": None}

    dlg = tk.Toplevel(parent)
    dlg.title(title)
    dlg.configure(bg=COLORS["bg"])
    dlg.resizable(False, False)
    dlg.transient(parent)

    body = tk.Frame(dlg, bg=COLORS["bg"], padx=16, pady=14)
    body.pack(fill=tk.BOTH, expand=True)

    tk.Label(
        body,
        text=prompt_text,
        bg=COLORS["bg"],
        fg=COLORS["text"],
        font=FONTS["ui_bold"],
        anchor="w",
    ).pack(fill=tk.X, pady=(0, 8))

    entry = tk.Entry(
        body,
        bg=COLORS["surface"],
        fg=COLORS["text"],
        insertbackground=COLORS["accent"],
        relief=tk.FLAT,
        highlightthickness=1,
        highlightbackground=COLORS["border"],
        highlightcolor=COLORS["accent"],
        font=FONTS["ui"],
    )
    entry.pack(fill=tk.X, ipady=5, pady=(0, 14))
    entry.insert(0, default_val)

    def confirm(_event=None) -> None:
        result["value"] = entry.get().strip()
        dlg.destroy()

    def cancel(_event=None) -> None:
        result["value"] = None
        dlg.destroy()

    btn_row = tk.Frame(body, bg=COLORS["bg"])
    btn_row.pack(fill=tk.X)

    StyledButton(btn_row, text="Cancel", command=cancel, width=9).pack(side=tk.RIGHT)
    StyledButton(
        btn_row,
        text="Confirm",
        command=confirm,
        bg=COLORS["accent"],
        fg=COLORS["crust"],
        hover_bg=COLORS["teal"],
        font=FONTS["ui_bold"],
        width=10,
    ).pack(side=tk.RIGHT, padx=(0, 8))

    dlg.bind("<Return>", confirm)
    dlg.bind("<Escape>", cancel)

    _center_over_parent(dlg, parent, 400, 155)
    dlg.grab_set()
    entry.focus_set()
    entry.select_range(0, tk.END)
    dlg.wait_window()
    return result["value"]


def show_transfer_dialog(
    parent: tk.Misc, item_title: str, tab_names: list[str], default_idx: int = 0
) -> tuple[str, int] | None:
    """Dark-themed modal dialog to Move or Copy an item to another tab."""
    result: dict[str, tuple[str, int] | None] = {"value": None}

    dlg = tk.Toplevel(parent)
    dlg.title("Move or Copy Item")
    dlg.configure(bg=COLORS["bg"])
    dlg.resizable(False, False)
    dlg.transient(parent)

    body = tk.Frame(dlg, bg=COLORS["bg"], padx=16, pady=14)
    body.pack(fill=tk.BOTH, expand=True)

    short_title = item_title if len(item_title) <= 45 else item_title[:42] + "..."
    tk.Label(
        body,
        text=f"Select destination tab for '{short_title}':",
        bg=COLORS["bg"],
        fg=COLORS["text"],
        font=FONTS["ui_bold"],
        anchor="w",
    ).pack(fill=tk.X, pady=(0, 8))

    cmb = ttk.Combobox(body, values=tab_names, state="readonly", style="Dark.TCombobox", font=FONTS["ui"])
    cmb.pack(fill=tk.X, pady=(0, 16))
    if tab_names:
        cmb.current(max(0, min(default_idx, len(tab_names) - 1)))

    def finish(action: str) -> None:
        idx = cmb.current()
        if idx >= 0:
            result["value"] = (action, idx)
        dlg.destroy()

    btn_row = tk.Frame(body, bg=COLORS["bg"])
    btn_row.pack(fill=tk.X)

    StyledButton(btn_row, text="Cancel", command=dlg.destroy, width=8).pack(side=tk.RIGHT)
    StyledButton(
        btn_row,
        text="📑 Copy to Tab",
        command=lambda: finish("Copy"),
        bg=COLORS["mauve"],
        fg=COLORS["crust"],
        hover_bg=COLORS["accent"],
        font=FONTS["small"],
    ).pack(side=tk.RIGHT, padx=(0, 8))
    StyledButton(
        btn_row,
        text="➡️ Move to Tab",
        command=lambda: finish("Move"),
        bg=COLORS["accent"],
        fg=COLORS["crust"],
        hover_bg=COLORS["teal"],
        font=FONTS["small"],
    ).pack(side=tk.RIGHT, padx=(0, 8))

    dlg.bind("<Escape>", lambda _e: dlg.destroy())

    _center_over_parent(dlg, parent, 410, 160)
    dlg.grab_set()
    cmb.focus_set()
    dlg.wait_window()
    return result["value"]