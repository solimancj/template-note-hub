import ctypes
import json
import shutil
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any


def get_documents_dir() -> Path:
    """Resolve the true Windows MyDocuments path (including OneDrive redirection)."""
    if sys.platform == "win32":
        try:
            CSIDL_PERSONAL = 5
            buf = ctypes.create_unicode_buffer(260)
            res = ctypes.windll.shell32.SHGetFolderPathW(None, CSIDL_PERSONAL, None, 0, buf)
            if res == 0 and buf.value:
                return Path(buf.value)
        except Exception:
            pass
    return Path.home() / "Documents"


DOC_DIR = get_documents_dir()
JSON_FILE = DOC_DIR / "TemplatesAndNotes.json"
LEGACY_JSON_FILE = DOC_DIR / "PromptTemplates.json"


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def convert_to_tab_list(raw_tabs: Any) -> list[dict[str, Any]]:
    """Normalize raw JSON tab structures (supports legacy 'prompts' and array titles)."""
    if not raw_tabs:
        return []
    if isinstance(raw_tabs, dict):
        raw_tabs = [raw_tabs]

    result: list[dict[str, Any]] = []
    for tab in raw_tabs:
        if not isinstance(tab, dict):
            continue

        raw_items = tab.get("items") if tab.get("items") is not None else tab.get("prompts", [])
        if isinstance(raw_items, dict):
            raw_items = [raw_items]

        items: list[dict[str, Any]] = []
        for entry in raw_items or []:
            if not isinstance(entry, dict):
                continue
            raw_title = entry.get("title", "")
            title = str(raw_title[-1]) if isinstance(raw_title, list) and raw_title else str(raw_title or "")
            items.append(
                {
                    "id": str(entry.get("id") or uuid.uuid4()),
                    "title": title,
                    "content": str(entry.get("content") or ""),
                    "modified": str(entry.get("modified") or "2025-01-01 00:00:00"),
                    "isNew": False,
                }
            )

        raw_name = tab.get("name", "")
        tab_name = str(raw_name[-1]) if isinstance(raw_name, list) and raw_name else str(raw_name or "")
        result.append(
            {
                "name": tab_name.strip() or "General",
                "items": items,
            }
        )
    return result


def get_starter_tabs() -> list[dict[str, Any]]:
    ts = now_str()
    starter = [
        {
            "name": "Emails",
            "items": [
                {
                    "title": "Follow-Up / Status Check",
                    "modified": ts,
                    "content": (
                        "Hi [Name],\n\n"
                        "I hope you're having a great week! I'm just following up on [Project/Topic] "
                        "to see if you had any questions or needed any additional information from my end.\n\n"
                        "Best regards,\n[Your Name]"
                    ),
                },
                {
                    "title": "Meeting Recap & Next Steps",
                    "modified": ts,
                    "content": (
                        "Hi everyone,\n\n"
                        "Thank you for your time today. Here is a quick summary of what we discussed:\n"
                        "- [Key Point 1]\n"
                        "- [Key Point 2]\n\n"
                        "Action Items:\n"
                        "- [Owner]: [Task] by [Date]\n\n"
                        "Best,\n[Your Name]"
                    ),
                },
            ],
        },
        {
            "name": "AI Prompts",
            "items": [
                {
                    "title": "Proofread & Polish Text",
                    "modified": ts,
                    "content": (
                        "Review the following text for grammar, flow, and clarity. Make it sound "
                        "polished and professional while preserving the original intent:\n\n[Paste draft here]"
                    ),
                },
                {
                    "title": "Summarize Key Takeaways",
                    "modified": ts,
                    "content": (
                        "Please analyze the following text and extract the top 3-5 core insights "
                        "in clear bullet points:\n\n[Paste text here]"
                    ),
                },
            ],
        },
        {
            "name": "Quick Notes",
            "items": [
                {
                    "title": "Daily Scratchpad / To-Do",
                    "modified": ts,
                    "content": "Priority Tasks:\n[ ] Task 1\n[ ] Task 2\n\nQuick Notes:\n- ",
                }
            ],
        },
    ]
    return convert_to_tab_list(starter)


def _serialize_tabs(tabs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "name": t["name"],
            "items": [
                {
                    "id": i["id"],
                    "title": i["title"],
                    "content": i["content"],
                    "modified": i["modified"],
                }
                for i in t["items"]
            ],
        }
        for t in tabs
    ]


def load_profiles() -> tuple[list[dict[str, Any]], int]:
    """Load profiles from JSON (migrating PromptTemplates.json if needed)."""
    if not JSON_FILE.exists() and LEGACY_JSON_FILE.exists():
        try:
            shutil.copy2(LEGACY_JSON_FILE, JSON_FILE)
        except OSError:
            pass

    profiles: list[dict[str, Any]] = []
    active_name = "Default"

    if JSON_FILE.exists():
        try:
            raw = json.loads(JSON_FILE.read_text(encoding="utf-8-sig"))
            if isinstance(raw, dict) and raw.get("profiles") is not None:
                active_name = str(raw.get("activeProfile") or "Default")
                raw_profiles = raw["profiles"]
                if isinstance(raw_profiles, dict):
                    raw_profiles = [raw_profiles]
                for p in raw_profiles or []:
                    if not isinstance(p, dict):
                        continue
                    t_list = convert_to_tab_list(p.get("tabs"))
                    if not t_list:
                        t_list = convert_to_tab_list([{"name": "General", "items": []}])
                    profiles.append(
                        {
                            "name": str(p.get("name") or "").strip() or "Default",
                            "tabs": t_list,
                        }
                    )
            elif isinstance(raw, dict) and raw.get("tabs") is not None:
                t_list = convert_to_tab_list(raw.get("tabs"))
                if t_list:
                    profiles.append({"name": "Default", "tabs": t_list})
        except Exception:
            pass

    if not profiles:
        profiles.append({"name": "Default", "tabs": get_starter_tabs()})

    active_idx = 0
    for idx, prof in enumerate(profiles):
        if prof["name"] == active_name:
            active_idx = idx
            break

    save_profiles(profiles, active_idx)
    return profiles, active_idx


def save_profiles(profiles: list[dict[str, Any]], active_idx: int) -> None:
    payload = {
        "activeProfile": profiles[active_idx]["name"],
        "profiles": [
            {
                "name": p["name"],
                "tabs": _serialize_tabs(p["tabs"]),
            }
            for p in profiles
        ],
    }
    JSON_FILE.parent.mkdir(parents=True, exist_ok=True)
    JSON_FILE.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def export_profile(filepath: Path, profile: dict[str, Any]) -> None:
    payload = {
        "version": "1.2",
        "profile": profile["name"],
        "exportedAt": now_str(),
        "tabs": _serialize_tabs(profile["tabs"]),
    }
    filepath.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def parse_import_file(filepath: Path) -> list[dict[str, Any]]:
    raw = json.loads(filepath.read_text(encoding="utf-8-sig"))
    if isinstance(raw, dict):
        if raw.get("tabs") is not None:
            source = raw["tabs"]
        elif raw.get("profiles"):
            profs = raw["profiles"]
            source = profs[0].get("tabs") if isinstance(profs, list) and profs else []
        else:
            source = raw
    else:
        source = raw
    return convert_to_tab_list(source)