import ctypes
import re
import sys
import time
import tkinter as tk
from ctypes import wintypes
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from app import storage
from app.dialogs import show_input_prompt, show_transfer_dialog
from app.state import AppState
from app.theme import COLORS, FONTS, StyledButton, configure_ttk_styles
from app.widgets import InlineEditableListbox, ScrollableTabBar, Tooltip

SEARCH_PLACEHOLDER = "🔍 Search templates & notes..."
SORT_OPTIONS = [
    "🕒 Sort: Default Order",
    "🔤 Sort: Title (A → Z)",
    "🔤 Sort: Title (Z → A)",
    "📅 Sort: Last Modified (Newest)",
    "📅 Sort: Last Modified (Oldest)",
]


# =============================================================================
# Fast Native Windows Clipboard Helpers (Zero Dependencies, 64-bit Safe)
# =============================================================================
def _open_win32_clipboard(user32, retries: int = 3) -> bool:
    for _ in range(retries):
        if user32.OpenClipboard(None):
            return True
        time.sleep(0.02)
    return False


def set_clipboard_fast(text: str) -> None:
    """Instant native Windows clipboard write for long text."""
    if sys.platform != "win32":
        raise RuntimeError("Non-Windows platform")

    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL
    kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.restype = wintypes.HGLOBAL

    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.argtypes = []
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = wintypes.BOOL

    normalized = text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
    buf = ctypes.create_unicode_buffer(normalized)
    size = ctypes.sizeof(buf)

    h_mem = kernel32.GlobalAlloc(GMEM_MOVEABLE, size)
    if not h_mem:
        raise MemoryError("GlobalAlloc failed")

    ptr = kernel32.GlobalLock(h_mem)
    if not ptr:
        kernel32.GlobalFree(h_mem)
        raise MemoryError("GlobalLock failed")

    ctypes.memmove(ptr, ctypes.addressof(buf), size)
    kernel32.GlobalUnlock(h_mem)

    if not _open_win32_clipboard(user32):
        kernel32.GlobalFree(h_mem)
        raise OSError("Clipboard busy")

    try:
        user32.EmptyClipboard()
        if not user32.SetClipboardData(CF_UNICODETEXT, h_mem):
            kernel32.GlobalFree(h_mem)
            raise OSError("SetClipboardData failed")
    finally:
        user32.CloseClipboard()


def get_clipboard_fast() -> str:
    """Instant native Windows clipboard read for long text."""
    if sys.platform != "win32":
        raise RuntimeError("Non-Windows platform")

    CF_UNICODETEXT = 13

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    user32.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
    user32.IsClipboardFormatAvailable.restype = wintypes.BOOL
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.GetClipboardData.argtypes = [wintypes.UINT]
    user32.GetClipboardData.restype = wintypes.HANDLE
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = wintypes.BOOL

    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL

    if not user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
        return ""

    if not _open_win32_clipboard(user32):
        raise OSError("Clipboard busy")

    try:
        h_data = user32.GetClipboardData(CF_UNICODETEXT)
        if not h_data:
            return ""
        ptr = kernel32.GlobalLock(h_data)
        if not ptr:
            return ""
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(h_data)
    finally:
        user32.CloseClipboard()


# =============================================================================
# Main Application Window
# =============================================================================
class TemplateNoteHubApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Template & Note Hub")
        self.geometry("1080x700")
        self.minsize(860, 540)
        self.configure(bg=COLORS["bg"])

        configure_ttk_styles(self)

        # Catch unexpected Tkinter callback exceptions safely
        self.report_callback_exception = self._handle_callback_exception

        self.state_mgr = AppState()
        self._pinned = False
        self._copy_after_id: str | None = None
        self._search_placeholder_active = True
        self._suppress_search = False

        self._build_ui()
        self._bind_shortcuts()

        self._refresh_profiles()
        self._refresh_tabs()
        self._set_status(f"Storage: {storage.JSON_FILE}")

    def _handle_callback_exception(self, _exc, val, _tb) -> None:
        messagebox.showwarning("Operation Error", f"An unexpected error occurred:\n{val}")

    # =========================================================================
    # UI Construction
    # =========================================================================
    def _build_ui(self) -> None:
        container = tk.Frame(self, bg=COLORS["bg"], padx=16, pady=14)
        container.pack(fill=tk.BOTH, expand=True)

        self._build_header(container)
        self._build_tab_bar(container)
        self._build_main_split(container)

        self.lbl_status = tk.Label(
            container,
            text="",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=FONTS["small"],
            anchor="w",
        )
        self.lbl_status.pack(fill=tk.X, pady=(8, 0))

    def _build_header(self, parent: tk.Frame) -> None:
        header = tk.Frame(parent, bg=COLORS["bg"])
        header.pack(fill=tk.X, pady=(0, 12))

        left = tk.Frame(header, bg=COLORS["bg"])
        left.pack(side=tk.LEFT, fill=tk.Y)

        tk.Label(
            left,
            text="🗂️ TEMPLATE & NOTE HUB",
            bg=COLORS["bg"],
            fg=COLORS["accent"],
            font=FONTS["header"],
        ).pack(side=tk.LEFT)

        tk.Label(
            left,
            text="Ctrl+S Save • Ctrl+Z Undo • Double-click to rename",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=FONTS["small"],
        ).pack(side=tk.LEFT, padx=(10, 0), pady=(4, 0))

        right = tk.Frame(header, bg=COLORS["bg"])
        right.pack(side=tk.RIGHT)

        tk.Label(
            right,
            text="👤 Profile:",
            bg=COLORS["bg"],
            fg=COLORS["subtext"],
            font=FONTS["small"],
        ).pack(side=tk.LEFT, padx=(0, 6))

        self.cmb_profile = ttk.Combobox(
            right, state="readonly", width=16, style="Dark.TCombobox", font=FONTS["small"]
        )
        self.cmb_profile.pack(side=tk.LEFT, padx=(0, 4))
        self.cmb_profile.bind("<<ComboboxSelected>>", self._on_profile_changed)
        Tooltip(self.cmb_profile, "Switch isolated user profile")

        btn_add_p = StyledButton(right, text="➕", command=self._on_add_profile, padx=7, pady=3)
        btn_add_p.pack(side=tk.LEFT, padx=(0, 3))
        Tooltip(btn_add_p, "Create New Fresh Profile")

        btn_ren_p = StyledButton(right, text="✏️", command=self._on_rename_profile, padx=7, pady=3)
        btn_ren_p.pack(side=tk.LEFT, padx=(0, 3))
        Tooltip(btn_ren_p, "Rename Current Profile")

        btn_del_p = StyledButton(
            right, text="🗑️", command=self._on_delete_profile, bg=COLORS["danger_bg"], padx=7, pady=3
        )
        btn_del_p.pack(side=tk.LEFT, padx=(0, 12))
        Tooltip(btn_del_p, "Delete Current Profile")

        btn_exp = StyledButton(right, text="📤 Export", command=self._on_export, padx=9, pady=4)
        btn_exp.pack(side=tk.LEFT, padx=(0, 6))
        Tooltip(btn_exp, "Export current profile to JSON")

        btn_imp = StyledButton(right, text="📥 Import", command=self._on_import, padx=9, pady=4)
        btn_imp.pack(side=tk.LEFT, padx=(0, 8))
        Tooltip(btn_imp, "Import templates into current profile")

        self.btn_pin = StyledButton(
            right, text="📌 Pin", command=self._on_toggle_pin, font=FONTS["small"], padx=10, pady=4
        )
        self.btn_pin.pack(side=tk.LEFT)
        Tooltip(self.btn_pin, "Keep window pinned on top")

    def _build_tab_bar(self, parent: tk.Frame) -> None:
        bar = tk.Frame(
            parent,
            bg=COLORS["surface"],
            padx=8,
            pady=6,
            highlightthickness=1,
            highlightbackground=COLORS["border_subtle"],
        )
        bar.pack(fill=tk.X, pady=(0, 12))

        self.tab_bar = ScrollableTabBar(
            bar,
            on_select=self._on_select_tab,
            on_rename=self._on_inline_rename_tab,
        )
        self.tab_bar.pack(side=tk.LEFT, fill=tk.X, expand=True)

        controls = tk.Frame(bar, bg=COLORS["surface"])
        controls.pack(side=tk.RIGHT, padx=(8, 0))

        StyledButton(controls, text="➕ Add Tab", command=self._on_add_tab).pack(side=tk.LEFT, padx=2)
        btn_ren = StyledButton(controls, text="✏️ Rename", command=self._on_rename_tab)
        btn_ren.pack(side=tk.LEFT, padx=2)
        Tooltip(btn_ren, "Or double-click any tab")

        btn_l = StyledButton(controls, text="◀", command=lambda: self._on_move_tab(-1), padx=8)
        btn_l.pack(side=tk.LEFT, padx=2)
        Tooltip(btn_l, "Move Tab Left")

        btn_r = StyledButton(controls, text="▶", command=lambda: self._on_move_tab(1), padx=8)
        btn_r.pack(side=tk.LEFT, padx=2)
        Tooltip(btn_r, "Move Tab Right")

        StyledButton(
            controls, text="🗑️ Delete", command=self._on_delete_tab, bg=COLORS["danger_bg"]
        ).pack(side=tk.LEFT, padx=(2, 0))

    def _build_main_split(self, parent: tk.Frame) -> None:
        paned = tk.PanedWindow(
            parent,
            orient=tk.HORIZONTAL,
            bg=COLORS["bg"],
            sashwidth=8,
            sashrelief=tk.FLAT,
            bd=0,
        )
        paned.pack(fill=tk.BOTH, expand=True)

        # --- Left Pane (Search, Sort, List, Add Item) ---
        left_card = tk.Frame(
            paned,
            bg=COLORS["surface"],
            padx=10,
            pady=10,
            highlightthickness=1,
            highlightbackground=COLORS["border_subtle"],
        )
        paned.add(left_card, minsize=240, width=330)

        self.txt_search = tk.Entry(
            left_card,
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            insertbackground=COLORS["accent"],
            selectbackground=COLORS["accent"],
            selectforeground=COLORS["crust"],
            selectborderwidth=0,
            exportselection=False,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["accent"],
            font=FONTS["ui"],
        )
        self.txt_search.pack(fill=tk.X, ipady=5, pady=(0, 6))
        self.txt_search.insert(0, SEARCH_PLACEHOLDER)
        self.txt_search.bind("<FocusIn>", self._on_search_focus_in)
        self.txt_search.bind("<FocusOut>", self._on_search_focus_out)
        self.txt_search.bind("<KeyRelease>", self._on_search_changed)
        self.txt_search.bind("<Control-a>", lambda e: self._select_all_entry(self.txt_search))
        self.txt_search.bind("<Control-A>", lambda e: self._select_all_entry(self.txt_search))

        self.cmb_sort = ttk.Combobox(
            left_card, values=SORT_OPTIONS, state="readonly", style="Dark.TCombobox", font=FONTS["small"]
        )
        self.cmb_sort.current(0)
        self.cmb_sort.pack(fill=tk.X, pady=(0, 8))
        self.cmb_sort.bind("<<ComboboxSelected>>", lambda _e: self._refresh_items())

        self.lst_items = InlineEditableListbox(
            left_card,
            on_select=self._on_select_item,
            on_rename=self._on_inline_rename_item,
            get_raw_title=self._get_raw_item_title,
            get_tooltip=self._get_item_tooltip,
        )
        self.lst_items.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        StyledButton(
            left_card,
            text="➕ New Item",
            command=self._on_add_item,
            bg=COLORS["accent"],
            fg=COLORS["crust"],
            hover_bg=COLORS["teal"],
            font=FONTS["ui_bold"],
            pady=7,
        ).pack(fill=tk.X)

        # --- Right Pane (Title, Toolbar, Content Editor) ---
        right_card = tk.Frame(
            paned,
            bg=COLORS["surface"],
            padx=14,
            pady=14,
            highlightthickness=1,
            highlightbackground=COLORS["border_subtle"],
        )
        paned.add(right_card, minsize=400)

        tk.Label(
            right_card,
            text="TITLE / SUBJECT",
            bg=COLORS["surface"],
            fg=COLORS["subtext"],
            font=FONTS["section"],
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 4))

        self.txt_title = tk.Entry(
            right_card,
            bg=COLORS["bg"],
            fg=COLORS["text"],
            insertbackground=COLORS["accent"],
            selectbackground=COLORS["accent"],
            selectforeground=COLORS["crust"],
            selectborderwidth=0,
            exportselection=False,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["accent"],
            font=FONTS["title_input"],
        )
        self.txt_title.pack(fill=tk.X, ipady=5, pady=(0, 10))
        self.txt_title.bind("<Control-a>", lambda e: self._select_all_entry(self.txt_title))
        self.txt_title.bind("<Control-A>", lambda e: self._select_all_entry(self.txt_title))

        toolbar = tk.Frame(right_card, bg=COLORS["surface"])
        toolbar.pack(fill=tk.X, pady=(0, 10))

        self.btn_copy = StyledButton(
            toolbar,
            text="📋 Copy Text",
            command=self._on_copy_item,
            bg=COLORS["green"],
            fg=COLORS["crust"],
            hover_bg=COLORS["teal"],
            font=FONTS["small"],
        )
        self.btn_copy.pack(side=tk.LEFT, padx=(0, 6))

        StyledButton(
            toolbar,
            text="💾 Save (Ctrl+S)",
            command=self._on_save_item,
            bg=COLORS["accent"],
            fg=COLORS["crust"],
            hover_bg=COLORS["teal"],
            font=FONTS["small"],
        ).pack(side=tk.LEFT, padx=(0, 6))

        btn_undo = StyledButton(
            toolbar,
            text="↩️ Undo (Ctrl+Z)",
            command=self._on_undo_saved,
            bg=COLORS["yellow"],
            fg=COLORS["crust"],
            hover_bg=COLORS["teal"],
            font=FONTS["small"],
        )
        btn_undo.pack(side=tk.LEFT, padx=(0, 6))
        Tooltip(btn_undo, "Restore previously saved version")

        btn_transfer = StyledButton(
            toolbar,
            text="📂 Move / Copy",
            command=self._on_transfer_item,
            bg=COLORS["mauve"],
            fg=COLORS["crust"],
            hover_bg=COLORS["accent"],
            font=FONTS["small"],
        )
        btn_transfer.pack(side=tk.LEFT, padx=(0, 6))
        Tooltip(btn_transfer, "Move or copy this item to another tab")

        StyledButton(
            toolbar,
            text="🗑️ Delete",
            command=self._on_delete_item,
            bg=COLORS["red"],
            fg=COLORS["crust"],
            hover_bg="#F5A3B8",
            font=FONTS["small"],
        ).pack(side=tk.LEFT)

        tk.Label(
            right_card,
            text="CONTENT / BODY",
            bg=COLORS["surface"],
            fg=COLORS["subtext"],
            font=FONTS["section"],
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 4))

        editor_frame = tk.Frame(
            right_card,
            bg=COLORS["bg"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["accent"],
        )
        editor_frame.pack(fill=tk.BOTH, expand=True)

        self.txt_content = tk.Text(
            editor_frame,
            bg=COLORS["bg"],
            fg=COLORS["text"],
            insertbackground=COLORS["accent"],
            selectbackground=COLORS["accent"],
            selectforeground=COLORS["crust"],
            inactiveselectbackground=COLORS["control_hover"],
            selectborderwidth=0,
            exportselection=False,
            relief=tk.FLAT,
            bd=0,
            wrap=tk.WORD,
            font=FONTS["editor"],
            padx=10,
            pady=8,
            undo=True,
            autoseparators=True,
            maxundo=100,
        )
        self.txt_content.tag_raise("sel")
        self.txt_content.bind("<Control-a>", self._on_editor_select_all)
        self.txt_content.bind("<Control-A>", self._on_editor_select_all)
        self.txt_content.bind("<<Copy>>", self._on_editor_copy)
        self.txt_content.bind("<<Cut>>", self._on_editor_cut)
        self.txt_content.bind("<<Paste>>", self._on_editor_paste)

        content_scroll = ttk.Scrollbar(
            editor_frame,
            orient=tk.VERTICAL,
            command=self.txt_content.yview,
            style="Dark.Vertical.TScrollbar",
        )
        self.txt_content.configure(yscrollcommand=content_scroll.set)
        self.txt_content.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        content_scroll.pack(side=tk.RIGHT, fill=tk.Y)

    def _bind_shortcuts(self) -> None:
        self.bind_all("<Control-s>", self._shortcut_save)
        self.bind_all("<Control-S>", self._shortcut_save)
        self.bind_all("<Control-z>", self._shortcut_undo)
        self.bind_all("<Control-Z>", self._shortcut_undo)

    # =========================================================================
    # Clipboard & Clean Selection Helpers
    # =========================================================================
    def _write_clipboard(self, text: str) -> None:
        try:
            set_clipboard_fast(text)
        except Exception:
            self.clipboard_clear()
            self.clipboard_append(text)

    def _read_clipboard(self) -> str:
        try:
            return get_clipboard_fast()
        except Exception:
            try:
                return self.clipboard_get()
            except tk.TclError:
                return ""

    @staticmethod
    def _select_all_entry(entry: tk.Entry) -> str:
        entry.select_range(0, tk.END)
        entry.icursor(tk.END)
        return "break"

    def _on_editor_select_all(self, _event=None) -> str:
        self.txt_content.tag_remove("sel", "1.0", tk.END)
        self.txt_content.tag_add("sel", "1.0", "end-1c")
        self.txt_content.mark_set("insert", "end-1c")
        self.txt_content.see("insert")
        return "break"

    def _on_editor_copy(self, _event=None) -> str:
        if self.txt_content.tag_ranges("sel"):
            text = self.txt_content.get("sel.first", "sel.last")
            try:
                self._write_clipboard(text)
            except Exception:
                self._set_status("Clipboard busy, please try copying again.")
        return "break"

    def _on_editor_cut(self, _event=None) -> str:
        if self.txt_content.tag_ranges("sel"):
            text = self.txt_content.get("sel.first", "sel.last")
            try:
                self._write_clipboard(text)
            except Exception:
                self._set_status("Clipboard busy, please try cutting again.")
                return "break"

            self.txt_content.configure(autoseparators=False)
            try:
                self.txt_content.edit_separator()
                self.txt_content.delete("sel.first", "sel.last")
                self.txt_content.edit_separator()
            finally:
                self.txt_content.configure(autoseparators=True)
        return "break"

    def _on_editor_paste(self, _event=None) -> str:
        clip = self._read_clipboard()
        if not clip:
            return "break"

        clip = clip.replace("\r\n", "\n").replace("\r", "\n")
        self.txt_content.configure(autoseparators=False)
        try:
            self.txt_content.edit_separator()
            if self.txt_content.tag_ranges("sel"):
                self.txt_content.delete("sel.first", "sel.last")
            self.txt_content.insert("insert", clip)
            self.txt_content.edit_separator()
        finally:
            self.txt_content.configure(autoseparators=True)
        self.txt_content.see("insert")
        return "break"

    # =========================================================================
    # Helpers & Refreshers
    # =========================================================================
    def _set_status(self, msg: str) -> None:
        self.lbl_status.configure(text=msg)

    def _get_search_query(self) -> str:
        return "" if self._search_placeholder_active else self.txt_search.get().strip()

    def _clear_search(self) -> None:
        self._suppress_search = True
        self.txt_search.delete(0, tk.END)
        self.txt_search.insert(0, SEARCH_PLACEHOLDER)
        self.txt_search.configure(fg=COLORS["muted"])
        self._search_placeholder_active = True
        self._suppress_search = False

    def _get_editor_content(self) -> str:
        return self.txt_content.get("1.0", "end-1c")

    def _set_editor_fields(self, title: str, content: str) -> None:
        self.txt_title.delete(0, tk.END)
        self.txt_title.insert(0, title)

        # Pause undo tracking during bulk loads for instant switching on long notes
        self.txt_content.configure(undo=False)
        self.txt_content.tag_remove("sel", "1.0", tk.END)
        self.txt_content.delete("1.0", tk.END)
        self.txt_content.insert("1.0", content)
        self.txt_content.configure(undo=True)
        self.txt_content.edit_reset()

    def _refresh_profiles(self) -> None:
        names = [p["name"] for p in self.state_mgr.profiles]
        self.cmb_profile.configure(values=names)
        self.cmb_profile.current(self.state_mgr.current_profile_idx)

    def _refresh_tabs(self) -> None:
        if self.state_mgr.current_tab_idx >= len(self.state_mgr.tabs):
            self.state_mgr.current_tab_idx = max(0, len(self.state_mgr.tabs) - 1)
        tab_names = [t["name"] for t in self.state_mgr.tabs]
        self.tab_bar.render(tab_names, self.state_mgr.current_tab_idx)
        self._refresh_items()

    def _refresh_items(self, select_id: str | None = None) -> None:
        if not self.state_mgr.tabs:
            self.lst_items.set_items([])
            self._set_editor_fields("", "")
            self.state_mgr.current_item_idx = -1
            return

        rows = self.state_mgr.filter_and_sort_items(
            query=self._get_search_query(),
            sort_mode=self.cmb_sort.current(),
        )
        is_all = self.state_mgr.current_tab_idx == -1

        labels: list[str] = []
        for row in rows:
            base = row["entry"]["title"].strip() or "(Untitled Item)"
            labels.append(f"[{row['tab_name']}] {base}" if is_all else base)

        if rows:
            target_idx = 0
            if select_id:
                for i, row in enumerate(rows):
                    if row["entry"]["id"] == select_id:
                        target_idx = i
                        break
            self.lst_items.set_items(labels, select_idx=target_idx)
            self._on_select_item(target_idx)
        else:
            self.lst_items.set_items([])
            self._set_editor_fields("", "")
            self.state_mgr.current_item_idx = -1

    def _get_raw_item_title(self, idx: int) -> str:
        if 0 <= idx < len(self.state_mgr.active_rows):
            return self.state_mgr.active_rows[idx]["entry"]["title"]
        return ""

    def _get_item_tooltip(self, idx: int) -> str | None:
        if 0 <= idx < len(self.state_mgr.active_rows):
            mod = self.state_mgr.active_rows[idx]["entry"]["modified"]
            return f"Modified: {mod} | Double-click to rename"
        return None

    # =========================================================================
    # Keyboard Shortcuts
    # =========================================================================
    def _shortcut_save(self, _event=None) -> str:
        self._on_save_item()
        return "break"

    def _shortcut_undo(self, _event=None):
        entry = self.state_mgr.current_item
        has_unsaved = False
        if entry is not None:
            has_unsaved = (
                entry["title"] != self.txt_title.get().strip()
                or entry["content"] != self._get_editor_content()
            )

        # Allow native text editor undo while actively typing unsaved edits
        if has_unsaved and self.focus_get() is self.txt_content:
            return None

        self._on_undo_saved()
        return "break"

    # =========================================================================
    # Search Box Handlers
    # =========================================================================
    def _on_search_focus_in(self, _event=None) -> None:
        if self._search_placeholder_active:
            self._search_placeholder_active = False
            self.txt_search.delete(0, tk.END)
            self.txt_search.configure(fg=COLORS["text"])

    def _on_search_focus_out(self, _event=None) -> None:
        if not self.txt_search.get().strip():
            self._clear_search()

    def _on_search_changed(self, _event=None) -> None:
        if not self._suppress_search and not self._search_placeholder_active:
            self._refresh_items()

    # =========================================================================
    # Profile Handlers
    # =========================================================================
    def _on_profile_changed(self, _event=None) -> None:
        idx = self.cmb_profile.current()
        if idx < 0 or idx == self.state_mgr.current_profile_idx:
            return
        self.state_mgr.switch_profile(idx)
        self._clear_search()
        self._refresh_tabs()
        self._set_status(f"Switched to profile '{self.state_mgr.current_profile['name']}'")

    def _on_add_profile(self) -> None:
        default_name = f"Profile {len(self.state_mgr.profiles) + 1}"
        name = show_input_prompt(self, "New Profile", "Enter name for the new isolated profile:", default_name)
        if not name:
            return
        if self.state_mgr.profile_exists(name):
            messagebox.showwarning("Duplicate Profile", f"A profile named '{name}' already exists.")
            return
        self.state_mgr.add_profile(name)
        self._clear_search()
        self._refresh_profiles()
        self._refresh_tabs()
        self._set_status(f"Created fresh profile '{name}'")

    def _on_rename_profile(self) -> None:
        cur_name = self.state_mgr.current_profile["name"]
        new_name = show_input_prompt(self, "Rename Profile", f"Enter new name for profile '{cur_name}':", cur_name)
        if not new_name or new_name == cur_name:
            return
        if self.state_mgr.profile_exists(new_name):
            messagebox.showwarning("Duplicate Profile", f"A profile named '{new_name}' already exists.")
            return
        self.state_mgr.rename_profile(new_name)
        self._refresh_profiles()
        self._set_status(f"Renamed profile to '{new_name}'")

    def _on_delete_profile(self) -> None:
        if len(self.state_mgr.profiles) <= 1:
            messagebox.showwarning("Notice", "You must keep at least one profile.")
            return
        cur_name = self.state_mgr.current_profile["name"]
        if messagebox.askyesno(
            "Confirm Profile Delete",
            f"Delete profile '{cur_name}' and all its tabs and notes?",
            icon="warning",
        ):
            self.state_mgr.delete_current_profile()
            self._clear_search()
            self._refresh_profiles()
            self._refresh_tabs()
            self._set_status(f"Deleted profile '{cur_name}'")

    # =========================================================================
    # Pin / Export / Import Handlers
    # =========================================================================
    def _on_toggle_pin(self) -> None:
        self._pinned = not self._pinned
        self.attributes("-topmost", self._pinned)
        if self._pinned:
            self.btn_pin.configure(text="📌 Pinned")
            self.btn_pin.set_colors(COLORS["green"], COLORS["crust"], COLORS["teal"])
        else:
            self.btn_pin.configure(text="📌 Pin")
            self.btn_pin.set_colors(COLORS["control"], COLORS["text"], COLORS["control_hover"])

    def _on_export(self) -> None:
        prof = self.state_mgr.current_profile
        safe_prof = re.sub(r'[\\/:*?"<>|]', "_", prof["name"]).strip() or "Profile"
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = filedialog.asksaveasfilename(
            title=f"Export Profile '{prof['name']}' Templates & Notes",
            initialdir=str(storage.DOC_DIR),
            initialfile=f"Templates_{safe_prof}_{ts}.json",
            defaultextension=".json",
            filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")],
        )
        if not filepath:
            return
        try:
            path = Path(filepath)
            storage.export_profile(path, prof)
            self._set_status(f"Exported profile '{prof['name']}' to {path.name}")
            messagebox.showinfo("Export Complete", f"Profile '{prof['name']}' exported successfully to:\n{path}")
        except Exception as exc:
            messagebox.showerror("Export Error", f"Failed to export items: {exc}")

    def _on_import(self) -> None:
        filepath = filedialog.askopenfilename(
            title="Import Templates & Notes into Current Profile",
            initialdir=str(storage.DOC_DIR),
            filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")],
        )
        if not filepath:
            return
        try:
            path = Path(filepath)
            parsed_tabs = storage.parse_import_file(path)
            if not parsed_tabs:
                messagebox.showwarning("Import Warning", "No valid templates or notes found in the selected file.")
                return

            prof_name = self.state_mgr.current_profile["name"]
            choice = messagebox.askyesnocancel(
                "Import Option",
                f"How would you like to import into profile '{prof_name}'?\n\n"
                "• Click [Yes] to MERGE with current tabs.\n"
                "• Click [No] to OVERWRITE current profile.\n"
                "• Click [Cancel] to abort.",
            )
            if choice is None:
                return

            count = self.state_mgr.import_tabs(parsed_tabs, merge=bool(choice))
            self._refresh_tabs()
            self._set_status(f"Imported {count} item(s) from {path.name}")
            messagebox.showinfo("Import Complete", f"Successfully imported {count} item(s)!")
        except Exception as exc:
            messagebox.showerror("Import Error", f"Failed to import file: {exc}")

    # =========================================================================
    # Tab Handlers
    # =========================================================================
    def _on_select_tab(self, tab_idx: int) -> None:
        self.state_mgr.current_tab_idx = tab_idx
        self._refresh_tabs()

    def _on_add_tab(self) -> None:
        name = show_input_prompt(
            self, "Create New Tab", "Enter tab/category name (e.g., Emails, Notes):", "New Category"
        )
        if name:
            self.state_mgr.add_tab(name)
            self._refresh_tabs()

    def _on_rename_tab(self) -> None:
        if self.state_mgr.current_tab_idx < 0:
            messagebox.showinfo("Notice", "Select a category tab to rename.")
            return
        cur_name = self.state_mgr.tabs[self.state_mgr.current_tab_idx]["name"]
        new_name = show_input_prompt(self, "Rename Tab", "Enter new tab name:", cur_name)
        if new_name and self.state_mgr.rename_tab(self.state_mgr.current_tab_idx, new_name):
            self._refresh_tabs()

    def _on_inline_rename_tab(self, tab_idx: int, new_name: str) -> None:
        if self.state_mgr.rename_tab(tab_idx, new_name):
            self._refresh_tabs()

    def _on_move_tab(self, offset: int) -> None:
        if self.state_mgr.move_tab(offset):
            self._refresh_tabs()

    def _on_delete_tab(self) -> None:
        if self.state_mgr.current_tab_idx < 0:
            messagebox.showinfo("Notice", "The 'All Tabs' search view cannot be deleted.")
            return
        if len(self.state_mgr.tabs) <= 1:
            messagebox.showwarning("Notice", "You must keep at least one category tab.")
            return
        tab_name = self.state_mgr.tabs[self.state_mgr.current_tab_idx]["name"]
        if messagebox.askyesno(
            "Confirm Delete", f"Delete category '{tab_name}' and all items inside it?", icon="warning"
        ):
            self.state_mgr.delete_current_tab()
            self._refresh_tabs()

    # =========================================================================
    # Item & Editor Handlers
    # =========================================================================
    def _on_select_item(self, idx: int) -> None:
        if 0 <= idx < len(self.state_mgr.active_rows):
            self.state_mgr.current_item_idx = idx
            entry = self.state_mgr.active_rows[idx]["entry"]
            self._set_editor_fields(entry["title"], entry["content"])

    def _on_inline_rename_item(self, idx: int, new_title: str) -> None:
        if not (0 <= idx < len(self.state_mgr.active_rows)):
            return
        entry = self.state_mgr.active_rows[idx]["entry"]
        if self.state_mgr.rename_item(entry, new_title):
            self._refresh_items(select_id=entry["id"])
            self._set_status(f"Renamed item to '{entry['title']}'")

    def _on_add_item(self) -> None:
        new_item = self.state_mgr.add_item()
        if new_item is None:
            return
        self._clear_search()
        self._refresh_items(select_id=new_item["id"])
        self.txt_title.focus_set()
        self.txt_title.select_range(0, tk.END)

    def _on_save_item(self) -> None:
        entry = self.state_mgr.current_item
        if entry is None:
            return
        new_title = self.txt_title.get().strip()
        new_content = self._get_editor_content()

        if entry["title"] == new_title and entry["content"] == new_content:
            self._set_status("No changes to save.")
            return

        if not entry.get("isNew", False):
            confirm = messagebox.askyesno(
                "Confirm Overwrite",
                f"Overwrite existing note '{entry['title']}' with your new changes?",
                icon="warning",
            )
            if not confirm:
                return

        self.state_mgr.update_item(entry, new_title, new_content)
        self._refresh_items(select_id=entry["id"])
        self._set_status(
            f"Saved '{entry['title']}' at {datetime.now().strftime('%H:%M:%S')} (Press Ctrl+Z to undo overwrite)"
        )

    def _on_undo_saved(self) -> None:
        snap = self.state_mgr.pop_undo_for_current_profile()
        if snap is None:
            self._set_status(f"Nothing to undo in profile '{self.state_mgr.current_profile['name']}'.")
            return
        self._refresh_items(select_id=snap["entry"]["id"])
        self._set_status(f"Undid overwrite -> Restored '{snap['title']}'")

    def _on_transfer_item(self) -> None:
        entry = self.state_mgr.current_item
        if entry is None:
            return
        tab_names = [t["name"] for t in self.state_mgr.tabs]
        res = show_transfer_dialog(self, entry["title"], tab_names, max(0, self.state_mgr.current_tab_idx))
        if res is None:
            return
        action, target_idx = res
        changed, msg = self.state_mgr.transfer_item(entry, target_idx, action)
        if changed:
            self._refresh_items(select_id=entry["id"] if action == "Copy" else None)
        if msg:
            self._set_status(msg)

    def _on_delete_item(self) -> None:
        entry = self.state_mgr.current_item
        if entry is None:
            return
        if messagebox.askyesno("Confirm Delete", f"Delete '{entry['title']}'?"):
            self.state_mgr.delete_item(entry)
            self._refresh_items()

    def _on_copy_item(self) -> None:
        text = self._get_editor_content()
        if not text:
            return
        try:
            self._write_clipboard(text)

            self.btn_copy.configure(text="✅ Copied!")
            self.btn_copy.set_colors(COLORS["teal"], COLORS["crust"], COLORS["teal"])

            if self._copy_after_id:
                self.after_cancel(self._copy_after_id)
            self._copy_after_id = self.after(1200, self._reset_copy_button)
        except Exception:
            self._set_status("Clipboard busy, please try copying again.")

    def _reset_copy_button(self) -> None:
        self._copy_after_id = None
        self.btn_copy.configure(text="📋 Copy Text")
        self.btn_copy.set_colors(COLORS["green"], COLORS["crust"], COLORS["teal"])