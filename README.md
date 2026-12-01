# 🗂️ Template & Note Hub

A lightweight, fast, zero-dependency desktop application built with Python and Tkinter for managing reusable **email templates**, **AI prompts**, **snippets**, and **quick notes**. Styled in a custom **Catppuccin Mocha** dark theme with rounded cards, pill tabs, and native Windows optimizations.

<img width="1077" height="729" alt="image" src="https://github.com/user-attachments/assets/92bac50b-3b3c-4d36-bb58-8ee0a0563ec2" />

---

## ✨ Features

### 📋 Productivity & Clipboard
* **One-Click Copy:** Instantly copy the active template or note to your clipboard with visual confirmation (`✅ Copied!`).
* **Fast Native Win32 Clipboard:** Uses `ctypes` Win32 API calls on Windows for instant, lag-free copying and pasting of very long texts (with cross-platform Tkinter fallbacks).
* **Always-on-Top Pinning:** Toggle `📌 Pin` to keep the hub floating above your browser, IDE, or email client while you work.

### 🗂️ Organization
* **Isolated Profiles:** Maintain completely separate workspaces (e.g., *Work*, *Personal*, *Coding*) with independent tabs and notes.
* **Custom Scrollable Tabs:** Create, reorder (`◀` / `▶`), delete, or double-click any tab pill to rename it inline.
* **🔍 All Tabs View:** Browse and search across every category in your current profile at once.
* **Move or Copy Items:** Easily transfer or duplicate notes between tabs.

### 🔎 Search, Sort & Editing
* **Live Search:** Filter items instantly by title, body content, or tab name (in *All Tabs* view).
* **Flexible Sorting:** Sort by Default Order, Title (`A → Z` / `Z → A`), or Last Modified (`Newest` / `Oldest`).
* **Inline Renaming:** Double-click any item card (or press `F2`) to rename it directly in the list.
* **Safe Saving & Undo (`Ctrl+S` / `Ctrl+Z`):** Prompts before overwriting existing saved notes and keeps a per-profile undo stack (up to 50 saved snapshots), alongside native text-editor undo while typing.

### 💾 Local Storage & Portability
* **Zero External Dependencies:** Runs purely on Python 3's standard library.
* **Human-Readable JSON Storage:** Automatically saves to `Documents/TemplatesAndNotes.json` (resolving Windows OneDrive-redirected `Documents` folders automatically, and migrating legacy `PromptTemplates.json` files if present).
* **Starter Templates Included:** Automatically populates sample *Emails*, *AI Prompts*, and *Quick Notes* on first launch.
* **Import / Export:** Back up or share profiles as JSON files, with options to **Merge** into existing tabs or **Overwrite** the active profile.

---

## 🛠️ Project Structure

```text
Template-Note-Hub/
├── main.py              # Entry point & Windows high-DPI awareness setup
├── Launch_Hub.bat       # Windows silent launcher (pythonw / pyw / python)
└── app/
    ├── __init__.py
    ├── dialogs.py       # Dark-themed modal input & Move/Copy dialogs
    ├── state.py         # App state, filtering, sorting & undo stack
    ├── storage.py       # JSON persistence, migration & import/export
    ├── theme.py         # Catppuccin Mocha palette, fonts & ttk styling
    ├── ui_main.py       # Main window, shortcuts & Win32 clipboard helpers
    └── widgets.py       # Custom Canvas pill tabs, rounded cards, scrollbar & tooltips

## 🙏 Acknowledgments
* Built and documented with assistance from **Google Gemini Hydrogen and Neon**.
