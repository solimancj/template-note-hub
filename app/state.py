import uuid
from typing import Any

from app import storage


class AppState:
    """Manages profiles, tabs, items, filtering/sorting, and saved-state undo history."""

    SORT_DEFAULT = 0
    SORT_TITLE_ASC = 1
    SORT_TITLE_DESC = 2
    SORT_MOD_DESC = 3
    SORT_MOD_ASC = 4

    def __init__(self) -> None:
        self.profiles, self.current_profile_idx = storage.load_profiles()
        self.current_tab_idx: int = 0  # -1 represents "🔍 All Tabs"
        self.active_rows: list[dict[str, Any]] = []  # [{"entry": dict, "tab_name": str}]
        self.current_item_idx: int = -1
        self.undo_stack: list[dict[str, Any]] = []

    @property
    def current_profile(self) -> dict[str, Any]:
        return self.profiles[self.current_profile_idx]

    @property
    def tabs(self) -> list[dict[str, Any]]:
        return self.current_profile["tabs"]

    @property
    def current_item(self) -> dict[str, Any] | None:
        if 0 <= self.current_item_idx < len(self.active_rows):
            return self.active_rows[self.current_item_idx]["entry"]
        return None

    def save(self) -> None:
        storage.save_profiles(self.profiles, self.current_profile_idx)

    # --- Undo History ---
    def push_undo(self, entry: dict[str, Any]) -> None:
        self.undo_stack.append(
            {
                "profile_name": self.current_profile["name"],
                "entry": entry,
                "title": str(entry["title"]),
                "content": str(entry["content"]),
                "modified": str(entry["modified"]),
            }
        )
        if len(self.undo_stack) > 50:
            self.undo_stack.pop(0)

    def pop_undo_for_current_profile(self) -> dict[str, Any] | None:
        prof_name = self.current_profile["name"]
        for i in range(len(self.undo_stack) - 1, -1, -1):
            if self.undo_stack[i]["profile_name"] == prof_name:
                snap = self.undo_stack.pop(i)
                entry = snap["entry"]
                entry["title"] = snap["title"]
                entry["content"] = snap["content"]
                entry["modified"] = snap["modified"]
                self.save()
                return snap
        return None

    # --- Profiles ---
    def profile_exists(self, name: str) -> bool:
        return any(p["name"].lower() == name.lower() for p in self.profiles)

    def switch_profile(self, idx: int) -> None:
        if 0 <= idx < len(self.profiles):
            self.current_profile_idx = idx
            self.current_tab_idx = 0
            self.save()

    def add_profile(self, name: str) -> None:
        fresh_tabs = storage.convert_to_tab_list([{"name": "General", "items": []}])
        self.profiles.append({"name": name, "tabs": fresh_tabs})
        self.current_profile_idx = len(self.profiles) - 1
        self.current_tab_idx = 0
        self.save()

    def rename_profile(self, new_name: str) -> None:
        old_name = self.current_profile["name"]
        self.current_profile["name"] = new_name
        for snap in self.undo_stack:
            if snap["profile_name"] == old_name:
                snap["profile_name"] = new_name
        self.save()

    def delete_current_profile(self) -> bool:
        if len(self.profiles) <= 1:
            return False
        self.profiles.pop(self.current_profile_idx)
        self.current_profile_idx = max(0, self.current_profile_idx - 1)
        self.current_tab_idx = 0
        self.save()
        return True

    # --- Tabs ---
    def add_tab(self, name: str) -> None:
        self.tabs.append({"name": name, "items": []})
        self.current_tab_idx = len(self.tabs) - 1
        self.save()

    def rename_tab(self, tab_idx: int, new_name: str) -> bool:
        if 0 <= tab_idx < len(self.tabs) and new_name.strip() and new_name.strip() != self.tabs[tab_idx]["name"]:
            self.tabs[tab_idx]["name"] = new_name.strip()
            self.save()
            return True
        return False

    def move_tab(self, offset: int) -> bool:
        idx = self.current_tab_idx
        if idx < 0:
            return False
        new_idx = idx + offset
        if 0 <= new_idx < len(self.tabs):
            tab = self.tabs.pop(idx)
            self.tabs.insert(new_idx, tab)
            self.current_tab_idx = new_idx
            self.save()
            return True
        return False

    def delete_current_tab(self) -> bool:
        if self.current_tab_idx < 0 or len(self.tabs) <= 1:
            return False
        self.tabs.pop(self.current_tab_idx)
        self.current_tab_idx = max(0, self.current_tab_idx - 1)
        self.save()
        return True

    # --- Items ---
    def filter_and_sort_items(self, query: str, sort_mode: int) -> list[dict[str, Any]]:
        q = query.strip().lower()
        is_all = self.current_tab_idx == -1

        if is_all:
            tabs_to_scan = self.tabs
        elif 0 <= self.current_tab_idx < len(self.tabs):
            tabs_to_scan = [self.tabs[self.current_tab_idx]]
        else:
            tabs_to_scan = []

        rows: list[dict[str, Any]] = []
        for tab in tabs_to_scan:
            tab_match = is_all and bool(q) and (q in tab["name"].lower())
            for entry in tab["items"]:
                if (
                    not q
                    or tab_match
                    or (q in entry["title"].lower())
                    or (q in entry["content"].lower())
                ):
                    rows.append({"entry": entry, "tab_name": tab["name"]})

        if sort_mode == self.SORT_TITLE_ASC:
            rows.sort(key=lambda r: r["entry"]["title"].lower())
        elif sort_mode == self.SORT_TITLE_DESC:
            rows.sort(key=lambda r: r["entry"]["title"].lower(), reverse=True)
        elif sort_mode == self.SORT_MOD_DESC:
            rows.sort(key=lambda r: r["entry"]["modified"], reverse=True)
        elif sort_mode == self.SORT_MOD_ASC:
            rows.sort(key=lambda r: r["entry"]["modified"])

        self.active_rows = rows
        return rows

    def add_item(self) -> dict[str, Any] | None:
        target_idx = 0 if self.current_tab_idx < 0 else self.current_tab_idx
        if target_idx >= len(self.tabs):
            return None
        new_item = {
            "id": str(uuid.uuid4()),
            "title": "New Template / Note",
            "content": "Write your email template, prompt, or note here...",
            "modified": storage.now_str(),
            "isNew": True,
        }
        self.tabs[target_idx]["items"].append(new_item)
        self.save()
        return new_item

    def update_item(self, entry: dict[str, Any], new_title: str, new_content: str) -> None:
        self.push_undo(entry)
        entry["title"] = new_title.strip() or "(Untitled Item)"
        entry["content"] = new_content
        entry["modified"] = storage.now_str()
        entry["isNew"] = False
        self.save()

    def rename_item(self, entry: dict[str, Any], new_title: str) -> bool:
        cleaned = new_title.strip()
        if not cleaned or cleaned == entry["title"]:
            return False
        self.push_undo(entry)
        entry["title"] = cleaned
        entry["modified"] = storage.now_str()
        entry["isNew"] = False
        self.save()
        return True

    def delete_item(self, entry: dict[str, Any]) -> None:
        for tab in self.tabs:
            if entry in tab["items"]:
                tab["items"].remove(entry)
        self.save()

    def transfer_item(self, entry: dict[str, Any], target_tab_idx: int, action: str) -> tuple[bool, str]:
        target_tab = self.tabs[target_tab_idx]
        if action == "Copy":
            copy = {
                "id": str(uuid.uuid4()),
                "title": entry["title"],
                "content": entry["content"],
                "modified": storage.now_str(),
                "isNew": False,
            }
            target_tab["items"].append(copy)
            self.save()
            return True, f"Copied '{entry['title']}' to tab '{target_tab['name']}'"

        if action == "Move":
            if entry in target_tab["items"]:
                return False, f"Item is already in '{target_tab['name']}'."
            for tab in self.tabs:
                if entry in tab["items"]:
                    tab["items"].remove(entry)
            entry["modified"] = storage.now_str()
            target_tab["items"].append(entry)
            self.save()
            return True, f"Moved '{entry['title']}' to tab '{target_tab['name']}'"

        return False, ""

    def import_tabs(self, parsed_tabs: list[dict[str, Any]], merge: bool) -> int:
        count = 0
        if not merge:
            self.current_profile["tabs"] = parsed_tabs
            self.current_tab_idx = 0
            count = sum(len(t["items"]) for t in parsed_tabs)
        else:
            for incoming in parsed_tabs:
                existing = next((t for t in self.tabs if t["name"] == incoming["name"]), None)
                if existing is None:
                    existing = {"name": incoming["name"], "items": []}
                    self.tabs.append(existing)
                for entry in incoming["items"]:
                    entry["id"] = str(uuid.uuid4())
                    existing["items"].append(entry)
                    count += 1
        self.save()
        return count