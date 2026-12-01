import tkinter as tk
import tkinter.font as tkfont
from typing import Callable

from app.theme import COLORS, FONTS


def _draw_rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float = 8,
    **kwargs,
) -> int:
    """Draw a smooth rounded rectangle on a Tkinter Canvas."""
    r = max(0.0, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
    if r <= 0:
        return canvas.create_rectangle(x1, y1, x2, y2, **kwargs)

    points = [
        x1 + r, y1,
        x1 + r, y1,
        x2 - r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=12, **kwargs)


def _truncate_text(text: str, font: tkfont.Font, max_width: int) -> tuple[str, bool]:
    """Truncate text with an ellipsis to fit max_width pixels. Returns (display_text, was_truncated)."""
    if max_width <= 20:
        return "", bool(text)
    if font.measure(text) <= max_width:
        return text, False

    ellipsis = "…"
    ell_w = font.measure(ellipsis)
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if font.measure(text[:mid]) + ell_w <= max_width:
            lo = mid
        else:
            hi = mid - 1
    display = text[:lo].rstrip() + ellipsis if lo > 0 else ellipsis
    return display, True


class SlimScrollbar(tk.Canvas):
    """Sleek, dark, rounded vertical scrollbar that auto-hides when content fits."""

    MIN_THUMB = 28

    def __init__(
        self,
        parent,
        command: Callable,
        bg: str = COLORS["surface"],
        thumb_color: str = COLORS["control"],
        hover_color: str = COLORS["control_active"],
        width: int = 10,
    ) -> None:
        super().__init__(
            parent,
            width=width,
            bg=bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._command = command
        self._thumb_color = thumb_color
        self._hover_color = hover_color
        self._first = 0.0
        self._last = 1.0
        self._hovered = False
        self._dragging = False
        self._drag_start_y = 0
        self._drag_start_first = 0.0
        self._thumb_coords = (0.0, 0.0)

        self.bind("<Configure>", lambda _e: self._redraw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)

    def set(self, first: str | float, last: str | float) -> None:
        self._first = max(0.0, min(1.0, float(first)))
        self._last = max(0.0, min(1.0, float(last)))
        self._redraw()

    def _is_needed(self) -> bool:
        return self._first > 0.001 or self._last < 0.999

    def _redraw(self) -> None:
        self.delete("all")
        if not self._is_needed():
            self.configure(cursor="")
            return

        self.configure(cursor="hand2")
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 2 or h <= 4:
            return

        visible = max(0.01, self._last - self._first)
        max_first = max(1e-6, 1.0 - visible)
        thumb_h = max(self.MIN_THUMB, int(visible * (h - 4)))
        thumb_h = min(thumb_h, h - 4)
        travel = max(1, (h - 4) - thumb_h)

        y1 = 2 + (self._first / max_first) * travel
        y2 = y1 + thumb_h
        self._thumb_coords = (y1, y2)

        color = self._hover_color if (self._hovered or self._dragging) else self._thumb_color
        _draw_rounded_rect(self, 2, y1, w - 2, y2, radius=(w - 4) / 2, fill=color, outline="")

    def _on_enter(self, _event=None) -> None:
        self._hovered = True
        self._redraw()

    def _on_leave(self, _event=None) -> None:
        self._hovered = False
        self._redraw()

    def _on_press(self, event: tk.Event) -> None:
        if not self._is_needed():
            return
        y1, y2 = self._thumb_coords
        if y1 <= event.y <= y2:
            self._dragging = True
            self._drag_start_y = event.y
            self._drag_start_first = self._first
        else:
            h = self.winfo_height()
            thumb_h = y2 - y1
            travel = max(1, (h - 4) - thumb_h)
            visible = max(0.01, self._last - self._first)
            max_first = max(1e-6, 1.0 - visible)
            target_y = max(0.0, min(travel, event.y - 2 - thumb_h / 2))
            new_first = (target_y / travel) * max_first
            self._command("moveto", new_first)
            self._dragging = True
            self._drag_start_y = event.y
            self._drag_start_first = new_first
        self._redraw()

    def _on_drag(self, event: tk.Event) -> None:
        if not self._dragging or not self._is_needed():
            return
        h = self.winfo_height()
        y1, y2 = self._thumb_coords
        thumb_h = y2 - y1
        travel = max(1, (h - 4) - thumb_h)
        visible = max(0.01, self._last - self._first)
        max_first = max(1e-6, 1.0 - visible)

        delta_first = ((event.y - self._drag_start_y) / travel) * max_first
        new_first = max(0.0, min(max_first, self._drag_start_first + delta_first))
        self._command("moveto", new_first)

    def _on_release(self, _event=None) -> None:
        self._dragging = False
        self._redraw()


class Tooltip:
    """Lightweight dark hover tooltip with screen-edge clamping and flicker prevention."""

    def __init__(self, widget: tk.Widget, text_or_func: str | Callable[[tk.Event], str | None]) -> None:
        self.widget = widget
        self._source = text_or_func
        self._tip: tk.Toplevel | None = None
        self._after_id: str | None = None
        self._last_event: tk.Event | None = None
        self._last_text: str | None = None

        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Motion>", self._on_motion, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")

    def _schedule(self, event: tk.Event) -> None:
        self._last_event = event
        self._cancel()
        self._after_id = self.widget.after(420, self._show)

    def _on_motion(self, event: tk.Event) -> None:
        self._last_event = event
        if callable(self._source):
            current = self._source(event)
            if self._tip is not None:
                if current != self._last_text:
                    self.hide()
                    if current:
                        self._schedule(event)
            elif current and self._after_id is None:
                self._schedule(event)

    def _cancel(self) -> None:
        if self._after_id:
            try:
                self.widget.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _show(self) -> None:
        if self._last_event is None:
            return
        text = self._source(self._last_event) if callable(self._source) else self._source
        if not text:
            return

        self.hide()
        self._last_text = text

        tip = tk.Toplevel(self.widget)
        tip.wm_overrideredirect(True)
        tip.attributes("-topmost", True)
        tip.configure(bg=COLORS["border"])

        inner = tk.Label(
            tip,
            text=text,
            bg=COLORS["crust"],
            fg=COLORS["text"],
            font=FONTS["small"],
            justify=tk.LEFT,
            padx=9,
            pady=5,
        )
        inner.pack(padx=1, pady=1)

        tip.update_idletasks()
        tw = tip.winfo_reqwidth()
        th = tip.winfo_reqheight()
        sw = self.widget.winfo_screenwidth()
        sh = self.widget.winfo_screenheight()

        x = max(4, min(self._last_event.x_root + 14, sw - tw - 10))
        y = max(4, min(self._last_event.y_root + 18, sh - th - 10))
        tip.wm_geometry(f"+{x}+{y}")
        self._tip = tip

    def hide(self, _event=None) -> None:
        self._cancel()
        self._last_text = None
        if self._tip is not None:
            try:
                self._tip.destroy()
            except Exception:
                pass
            self._tip = None


class ScrollableTabBar(tk.Frame):
    """Horizontal scrollable rounded-pill tab strip with '🔍 All Tabs' and inline rename."""

    PILL_HEIGHT = 30
    PILL_RADIUS = 8
    PILL_PAD_X = 13
    PILL_GAP = 6
    HOVER_BG = "#2D2D44"

    def __init__(
        self,
        parent,
        on_select: Callable[[int], None],
        on_rename: Callable[[int, str], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["surface"])
        self._on_select = on_select
        self._on_rename = on_rename
        self._inline_entry: tk.Entry | None = None
        self._inline_win_id: int | None = None

        self._tabs: list[dict] = []
        self._selected_tab_idx = 0
        self._hover_pos = -1
        self._total_width = 0

        self._font_normal = tkfont.Font(family=FONTS["ui"][0], size=FONTS["ui"][1])
        self._font_bold = tkfont.Font(family=FONTS["ui_bold"][0], size=FONTS["ui_bold"][1], weight="bold")

        self.canvas = tk.Canvas(
            self,
            bg=COLORS["surface"],
            height=self.PILL_HEIGHT + 4,
            highlightthickness=0,
            bd=0,
            xscrollincrement=20,
        )
        self.canvas.pack(fill=tk.X, expand=True)

        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.canvas.bind("<Button-4>", lambda _e: self._scroll_x(-2))
        self.canvas.bind("<Button-5>", lambda _e: self._scroll_x(2))
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", self._on_leave)
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<Double-Button-1>", self._on_double_click)

        Tooltip(self.canvas, self._tooltip_for_event)

    def render(self, tab_names: list[str], selected_tab_idx: int) -> None:
        self._close_inline_editor()
        self.canvas.delete("all")
        self._tabs.clear()
        self._selected_tab_idx = selected_tab_idx
        self._hover_pos = -1

        entries = [
            {
                "label": "🔍 All Tabs",
                "tab_idx": -1,
                "renamable": False,
                "tooltip": "Search and browse items across all tabs in this profile",
            }
        ]
        for idx, name in enumerate(tab_names):
            entries.append(
                {
                    "label": name,
                    "tab_idx": idx,
                    "renamable": True,
                    "tooltip": "Double-click to rename",
                }
            )

        x = 2
        y1 = 2
        y2 = y1 + self.PILL_HEIGHT

        for info in entries:
            selected = info["tab_idx"] == selected_tab_idx
            font = self._font_bold if selected else self._font_normal
            text_w = font.measure(info["label"])
            pill_w = max(56, text_w + self.PILL_PAD_X * 2)
            x2 = x + pill_w

            fill = COLORS["accent"] if selected else COLORS["panel_item"]
            outline = COLORS["accent"] if selected else COLORS["border_subtle"]
            fg = COLORS["crust"] if selected else COLORS["text"]

            rect_id = _draw_rounded_rect(
                self.canvas,
                x,
                y1,
                x2,
                y2,
                radius=self.PILL_RADIUS,
                fill=fill,
                outline=outline,
                width=1,
            )
            text_id = self.canvas.create_text(
                (x + x2) / 2,
                (y1 + y2) / 2,
                text=info["label"],
                fill=fg,
                font=font,
                anchor="center",
            )

            self._tabs.append(
                {
                    **info,
                    "x1": x,
                    "x2": x2,
                    "y1": y1,
                    "y2": y2,
                    "rect_id": rect_id,
                    "text_id": text_id,
                }
            )
            x = x2 + self.PILL_GAP

        self._total_width = max(0, x - self.PILL_GAP + 2)
        self.canvas.configure(scrollregion=(0, 0, self._total_width, self.PILL_HEIGHT + 4))
        self.after_idle(self._scroll_selected_into_view)

    def _scroll_selected_into_view(self) -> None:
        view_w = self.canvas.winfo_width()
        if view_w <= 1 or self._total_width <= view_w:
            self.canvas.xview_moveto(0.0)
            return

        target = next((t for t in self._tabs if t["tab_idx"] == self._selected_tab_idx), None)
        if not target:
            return

        left_frac, right_frac = self.canvas.xview()
        view_left = left_frac * self._total_width
        view_right = right_frac * self._total_width

        if target["x1"] < view_left:
            self.canvas.xview_moveto(max(0.0, (target["x1"] - 4) / self._total_width))
        elif target["x2"] > view_right:
            self.canvas.xview_moveto(min(1.0, (target["x2"] + 4 - view_w) / self._total_width))

    def _pos_at_x(self, event_x: int) -> int:
        cx = self.canvas.canvasx(event_x)
        for pos, tab in enumerate(self._tabs):
            if tab["x1"] <= cx <= tab["x2"]:
                return pos
        return -1

    def _style_tab(self, pos: int) -> None:
        if not (0 <= pos < len(self._tabs)):
            return
        tab = self._tabs[pos]
        selected = tab["tab_idx"] == self._selected_tab_idx
        hovered = pos == self._hover_pos

        if selected:
            fill, outline, fg = COLORS["accent"], COLORS["accent"], COLORS["crust"]
        elif hovered:
            fill, outline, fg = self.HOVER_BG, COLORS["accent"], COLORS["text"]
        else:
            fill, outline, fg = COLORS["panel_item"], COLORS["border_subtle"], COLORS["text"]

        self.canvas.itemconfigure(tab["rect_id"], fill=fill, outline=outline)
        self.canvas.itemconfigure(tab["text_id"], fill=fg)

    def _scroll_x(self, units: int) -> None:
        if self._total_width > self.canvas.winfo_width():
            self.canvas.xview_scroll(units, "units")

    def _on_wheel(self, event: tk.Event) -> None:
        if self._total_width <= self.canvas.winfo_width():
            return
        step = -int(event.delta / 120) if abs(event.delta) >= 120 else (-1 if event.delta > 0 else 1)
        self._scroll_x(step * 2)

    def _on_motion(self, event: tk.Event) -> None:
        pos = self._pos_at_x(event.x)
        if pos != self._hover_pos:
            old = self._hover_pos
            self._hover_pos = pos
            self._style_tab(old)
            self._style_tab(pos)
        self.canvas.configure(cursor="hand2" if pos >= 0 else "")

    def _on_leave(self, _event=None) -> None:
        if self._hover_pos >= 0:
            old = self._hover_pos
            self._hover_pos = -1
            self._style_tab(old)
        self.canvas.configure(cursor="")

    def _on_click(self, event: tk.Event) -> None:
        pos = self._pos_at_x(event.x)
        if pos >= 0:
            self._on_select(self._tabs[pos]["tab_idx"])

    def _on_double_click(self, event: tk.Event) -> None:
        pos = self._pos_at_x(event.x)
        if pos >= 0 and self._tabs[pos]["renamable"]:
            self._start_inline_rename(self._tabs[pos])

    def _tooltip_for_event(self, event: tk.Event) -> str | None:
        pos = self._pos_at_x(event.x)
        return self._tabs[pos]["tooltip"] if pos >= 0 else None

    def _start_inline_rename(self, tab: dict) -> None:
        self._close_inline_editor()
        current_name = tab["label"]
        tab_idx = tab["tab_idx"]
        done = {"flag": False}

        entry = tk.Entry(
            self.canvas,
            bg=COLORS["bg"],
            fg=COLORS["text"],
            insertbackground=COLORS["accent"],
            selectbackground=COLORS["accent"],
            selectforeground=COLORS["crust"],
            font=FONTS["ui"],
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=COLORS["accent"],
            highlightcolor=COLORS["accent"],
        )
        entry.insert(0, current_name)

        width = max(105, int(tab["x2"] - tab["x1"]) + 14)
        self._inline_entry = entry
        self._inline_win_id = self.canvas.create_window(
            tab["x1"],
            (tab["y1"] + tab["y2"]) / 2,
            window=entry,
            anchor="w",
            width=width,
            height=self.PILL_HEIGHT - 2,
        )

        def finish(save: bool) -> None:
            if done["flag"]:
                return
            done["flag"] = True
            new_val = entry.get().strip()
            self._close_inline_editor()
            if save and new_val and new_val != current_name:
                self._on_rename(tab_idx, new_val)

        entry.bind("<Return>", lambda _e: finish(True))
        entry.bind("<Escape>", lambda _e: finish(False))
        entry.bind("<FocusOut>", lambda _e: finish(True))
        entry.bind("<Control-a>", lambda _e: (entry.select_range(0, tk.END), "break")[1])
        entry.bind("<Control-A>", lambda _e: (entry.select_range(0, tk.END), "break")[1])
        entry.focus_set()
        entry.select_range(0, tk.END)

    def _close_inline_editor(self) -> None:
        if self._inline_win_id is not None:
            try:
                self.canvas.delete(self._inline_win_id)
            except Exception:
                pass
            self._inline_win_id = None
        if self._inline_entry is not None:
            try:
                self._inline_entry.destroy()
            except Exception:
                pass
            self._inline_entry = None


class InlineEditableListbox(tk.Frame):
    """Modern rounded-card item list with smooth hover, sleek dark scrollbar, and inline rename."""

    CARD_HEIGHT = 38
    CARD_GAP = 6
    CARD_RADIUS = 8
    PAD_X = 2
    PAD_Y = 2
    TEXT_PAD_X = 12
    HOVER_BG = "#2D2D44"

    def __init__(
        self,
        parent,
        on_select: Callable[[int], None],
        on_rename: Callable[[int, str], None],
        get_raw_title: Callable[[int], str],
        get_tooltip: Callable[[int], str | None],
    ) -> None:
        super().__init__(parent, bg=COLORS["surface"])
        self._on_select = on_select
        self._on_rename = on_rename
        self._get_raw_title = get_raw_title
        self._get_tooltip = get_tooltip

        self._labels: list[str] = []
        self._truncated_flags: list[bool] = []
        self._card_items: list[tuple[int, int]] = []
        self._selected_idx = -1
        self._hover_idx = -1
        self._last_width = 0
        self._total_height = 0

        self._inline_entry: tk.Entry | None = None
        self._inline_win_id: int | None = None

        self._font_normal = tkfont.Font(family=FONTS["ui"][0], size=FONTS["ui"][1])
        self._font_bold = tkfont.Font(family=FONTS["ui_bold"][0], size=FONTS["ui_bold"][1], weight="bold")

        self.canvas = tk.Canvas(
            self,
            bg=COLORS["surface"],
            highlightthickness=0,
            bd=0,
            takefocus=True,
            yscrollincrement=14,
        )
        self.scrollbar = SlimScrollbar(self, command=self.canvas.yview, bg=COLORS["surface"])
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y, padx=(4, 0))

        self.canvas.bind("<Configure>", self._on_configure)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", self._on_leave)
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<Double-Button-1>", self._on_double_click)
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.canvas.bind("<Button-4>", lambda _e: self._scroll_y(-3))
        self.canvas.bind("<Button-5>", lambda _e: self._scroll_y(3))
        self.canvas.bind("<Up>", lambda _e: self._move_selection(-1))
        self.canvas.bind("<Down>", lambda _e: self._move_selection(1))
        self.canvas.bind("<F2>", self._on_f2_rename)

        Tooltip(self.canvas, self._tooltip_for_event)

    # ------------------------------------------------------------------
    # Public API (matches original InlineEditableListbox)
    # ------------------------------------------------------------------
    def set_items(self, labels: list[str], select_idx: int = -1) -> None:
        self._close_inline_editor()
        self._labels = list(labels)
        self._hover_idx = -1
        self._selected_idx = select_idx if 0 <= select_idx < len(self._labels) else -1
        self._redraw()
        if self._selected_idx >= 0:
            self.after_idle(lambda: self._see(self._selected_idx))

    def get_selected_index(self) -> int:
        return self._selected_idx

    # ------------------------------------------------------------------
    # Rendering & Geometry
    # ------------------------------------------------------------------
    def _card_bbox(self, idx: int, width: int | None = None) -> tuple[int, int, int, int]:
        w = width if width is not None else self.canvas.winfo_width()
        x1 = self.PAD_X
        x2 = max(x1 + 40, w - self.PAD_X)
        y1 = self.PAD_Y + idx * (self.CARD_HEIGHT + self.CARD_GAP)
        y2 = y1 + self.CARD_HEIGHT
        return x1, y1, x2, y2

    def _redraw(self) -> None:
        self.canvas.delete("all")
        self._card_items.clear()
        self._truncated_flags = [False] * len(self._labels)

        w = self.canvas.winfo_width()
        if w <= 1:
            return
        self._last_width = w

        if not self._labels:
            self._total_height = 80
            self.canvas.create_text(
                w / 2,
                38,
                text="No items found",
                fill=COLORS["muted"],
                font=FONTS["ui"],
                anchor="center",
            )
            self.canvas.configure(scrollregion=(0, 0, w, self._total_height))
            self.scrollbar.set(0.0, 1.0)
            return

        for idx, label in enumerate(self._labels):
            x1, y1, x2, y2 = self._card_bbox(idx, w)
            selected = idx == self._selected_idx
            hovered = idx == self._hover_idx

            fill, outline, fg, font = self._card_style(selected, hovered)
            max_text_w = max(20, (x2 - x1) - self.TEXT_PAD_X * 2)
            display, truncated = _truncate_text(label, font, max_text_w)
            self._truncated_flags[idx] = truncated

            rect_id = _draw_rounded_rect(
                self.canvas,
                x1,
                y1,
                x2,
                y2,
                radius=self.CARD_RADIUS,
                fill=fill,
                outline=outline,
                width=1,
            )
            text_id = self.canvas.create_text(
                x1 + self.TEXT_PAD_X,
                (y1 + y2) / 2,
                text=display,
                fill=fg,
                font=font,
                anchor="w",
            )
            self._card_items.append((rect_id, text_id))

        n = len(self._labels)
        self._total_height = self.PAD_Y * 2 + n * self.CARD_HEIGHT + max(0, n - 1) * self.CARD_GAP
        self.canvas.configure(scrollregion=(0, 0, w, self._total_height))

        # Clamp scroll position if list shrunk
        if self._total_height <= self.canvas.winfo_height():
            self.canvas.yview_moveto(0.0)

    def _card_style(self, selected: bool, hovered: bool) -> tuple[str, str, str, tkfont.Font]:
        if selected:
            return COLORS["accent"], COLORS["accent"], COLORS["crust"], self._font_bold
        if hovered:
            return self.HOVER_BG, COLORS["border"], COLORS["text"], self._font_normal
        return COLORS["panel_item"], COLORS["border_subtle"], COLORS["text"], self._font_normal

    def _update_card(self, idx: int) -> None:
        if not (0 <= idx < len(self._card_items)):
            return
        rect_id, text_id = self._card_items[idx]
        selected = idx == self._selected_idx
        hovered = idx == self._hover_idx
        fill, outline, fg, font = self._card_style(selected, hovered)

        x1, _y1, x2, _y2 = self._card_bbox(idx)
        max_text_w = max(20, (x2 - x1) - self.TEXT_PAD_X * 2)
        display, truncated = _truncate_text(self._labels[idx], font, max_text_w)
        self._truncated_flags[idx] = truncated

        self.canvas.itemconfigure(rect_id, fill=fill, outline=outline)
        self.canvas.itemconfigure(text_id, text=display, fill=fg, font=font)

    def _index_at_y(self, event_y: int) -> int:
        if not self._labels:
            return -1
        cy = self.canvas.canvasy(event_y)
        rel = cy - self.PAD_Y
        if rel < 0:
            return -1
        step = self.CARD_HEIGHT + self.CARD_GAP
        idx = int(rel // step)
        offset = rel - idx * step
        if 0 <= idx < len(self._labels) and 0 <= offset <= self.CARD_HEIGHT:
            return idx
        return -1

    def _see(self, idx: int) -> None:
        if not (0 <= idx < len(self._labels)):
            return
        view_h = self.canvas.winfo_height()
        if view_h <= 1 or self._total_height <= view_h:
            self.canvas.yview_moveto(0.0)
            return

        top_frac, bot_frac = self.canvas.yview()
        view_top = top_frac * self._total_height
        view_bot = bot_frac * self._total_height
        _x1, y1, _x2, y2 = self._card_bbox(idx)

        if y1 < view_top:
            self.canvas.yview_moveto(max(0.0, (y1 - self.PAD_Y) / self._total_height))
        elif y2 > view_bot:
            self.canvas.yview_moveto(min(1.0, (y2 + self.PAD_Y - view_h) / self._total_height))

    # ------------------------------------------------------------------
    # Event Handlers
    # ------------------------------------------------------------------
    def _on_configure(self, event: tk.Event) -> None:
        if event.width != self._last_width or (self._labels and not self._card_items):
            self._close_inline_editor()
            self._redraw()
            if self._selected_idx >= 0:
                self._see(self._selected_idx)
        elif self._total_height <= event.height:
            self.canvas.yview_moveto(0.0)

    def _on_motion(self, event: tk.Event) -> None:
        idx = self._index_at_y(event.y)
        if idx != self._hover_idx:
            old = self._hover_idx
            self._hover_idx = idx
            self._update_card(old)
            self._update_card(idx)
        self.canvas.configure(cursor="hand2" if idx >= 0 else "")

    def _on_leave(self, _event=None) -> None:
        if self._hover_idx >= 0:
            old = self._hover_idx
            self._hover_idx = -1
            self._update_card(old)
        self.canvas.configure(cursor="")

    def _select_index(self, idx: int, notify: bool = True) -> None:
        if not (0 <= idx < len(self._labels)):
            return
        old = self._selected_idx
        self._selected_idx = idx
        if old != idx:
            self._update_card(old)
            self._update_card(idx)
        self._see(idx)
        if notify:
            self._on_select(idx)

    def _on_click(self, event: tk.Event) -> None:
        self.canvas.focus_set()
        idx = self._index_at_y(event.y)
        if idx >= 0:
            self._select_index(idx, notify=True)

    def _move_selection(self, delta: int) -> str:
        if not self._labels:
            return "break"
        if self._selected_idx < 0:
            target = 0
        else:
            target = max(0, min(len(self._labels) - 1, self._selected_idx + delta))
        if target != self._selected_idx:
            self._select_index(target, notify=True)
        return "break"

    def _scroll_y(self, units: int) -> None:
        if self._total_height > self.canvas.winfo_height():
            self.canvas.yview_scroll(units, "units")

    def _on_wheel(self, event: tk.Event) -> str:
        if self._total_height <= self.canvas.winfo_height():
            return "break"
        step = -int(event.delta / 120) if abs(event.delta) >= 120 else (-1 if event.delta > 0 else 1)
        self._scroll_y(step * 3)
        return "break"

    def _tooltip_for_event(self, event: tk.Event) -> str | None:
        idx = self._index_at_y(event.y)
        if idx < 0:
            return None
        base_tip = self._get_tooltip(idx)
        if idx < len(self._truncated_flags) and self._truncated_flags[idx]:
            full_label = self._labels[idx]
            return f"{full_label}\n{base_tip}" if base_tip else full_label
        return base_tip

    def _on_double_click(self, event: tk.Event) -> None:
        idx = self._index_at_y(event.y)
        if idx >= 0:
            self._start_inline_rename(idx)

    def _on_f2_rename(self, _event=None) -> str:
        if 0 <= self._selected_idx < len(self._labels):
            self._start_inline_rename(self._selected_idx)
        return "break"

    def _start_inline_rename(self, idx: int) -> None:
        self._close_inline_editor()
        self._see(idx)

        x1, y1, x2, y2 = self._card_bbox(idx)
        current_title = self._get_raw_title(idx)
        done = {"flag": False}

        entry = tk.Entry(
            self.canvas,
            bg=COLORS["bg"],
            fg=COLORS["text"],
            insertbackground=COLORS["accent"],
            selectbackground=COLORS["accent"],
            selectforeground=COLORS["crust"],
            font=FONTS["ui"],
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=COLORS["accent"],
            highlightcolor=COLORS["accent"],
        )
        entry.insert(0, current_title)

        self._inline_entry = entry
        self._inline_win_id = self.canvas.create_window(
            x1 + 6,
            (y1 + y2) / 2,
            window=entry,
            anchor="w",
            width=max(80, (x2 - x1) - 12),
            height=self.CARD_HEIGHT - 8,
        )

        def finish(save: bool) -> None:
            if done["flag"]:
                return
            done["flag"] = True
            new_val = entry.get().strip()
            self._close_inline_editor()
            if save and new_val and new_val != current_title:
                self._on_rename(idx, new_val)

        entry.bind("<Return>", lambda _e: finish(True))
        entry.bind("<Escape>", lambda _e: finish(False))
        entry.bind("<FocusOut>", lambda _e: finish(True))
        entry.bind("<Control-a>", lambda _e: (entry.select_range(0, tk.END), "break")[1])
        entry.bind("<Control-A>", lambda _e: (entry.select_range(0, tk.END), "break")[1])
        entry.focus_set()
        entry.select_range(0, tk.END)

    def _close_inline_editor(self) -> None:
        if self._inline_win_id is not None:
            try:
                self.canvas.delete(self._inline_win_id)
            except Exception:
                pass
            self._inline_win_id = None
        if self._inline_entry is not None:
            try:
                self._inline_entry.destroy()
            except Exception:
                pass
            self._inline_entry = None