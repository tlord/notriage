# name=notriage.py
#!/usr/bin/env bash
# Header Prefatory Block
# Base Name: notriage
# Version: 0.0.4 (aaf)
# Functional Summary: Python/Tkinter GUI application for ingesting, categorizing, search-indexing, and browsing unstructured plain-text notes.
# Note: As of this note (but subject to possible change), notes are stored in:
# /home/your_username/.config/notriage/notes.yaml
#
# --- Python Executable Wrapper ---
""":"
exec python3 "$0" "$@"
"""

import sys
import os
import re
import random
import shutil
import socket
import datetime
import traceback

if sys.version_info < (3, 9):
    sys.exit(f"[ERROR] Notriage requires Python 3.9 or newer (found {sys.version.split()[0]}).")

missing = []
try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, simpledialog
except ImportError:
    missing.append("Tkinter (Arch/CachyOS: 'sudo pacman -S tk' | Debian/Ubuntu: 'sudo apt install python3-tk')")

try:
    import yaml
except ImportError:
    missing.append("PyYAML (Arch/CachyOS: 'sudo pacman -S python-yaml' | pip: 'pip install pyyaml')")

if missing:
    print("\n[ERROR] Notriage cannot start because required dependencies are missing:\n")
    for item in missing:
        print(f"  • {item}")
    print("\nInstall the missing package(s) above and run Notriage again.\n")
    sys.exit(1)


AUTOSAVE_INTERVAL_MS = 45000


def restart_notriage(root):
    """
    Safely restarts the application by replacing the current process.
    Requires passing the main Tkinter root window for clean destruction.
    """
    if messagebox.askokcancel("Restart Notriage", "Are you sure you want to restart? Any unsaved edits will be lost."):
        print("[Info] Initiating Notriage restart sequence...")

        try:
            root.destroy()
            print("[Info] Main window destroyed successfully.")
        except Exception as e:
            print(f"[Warning] Non-fatal error closing Tkinter window: {e}")

        try:
            os.execv(sys.executable, ["python"] + sys.argv)
        except Exception as e:
            print(f"[Fatal Error] Failed to execute restart using os.execv: {e}")
            sys.exit(1)


# Import local helpers
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "n3_helpers"))

from splash_helper import SplashHelper
from export_helper import ExportHelper
from edit_helper import EditHelper, select_all_in_widget
from recent_helper import RecentHelper
from info_helper import InfoHelper
from date_helper import normalize_date
from search_helper import SearchHelper
from private_note_helper import PrivateNoteHelper, LOCKED_CONTENT_PLACEHOLDER
from primer_helper import PrimerHelper
from tag_helper import TagHelper
from link_helper import LinkHelper
from flag_helper import FlagHelper, DEFAULT_CATEGORY_SLUG, UNSET_CATEGORY_LABEL


APP_NAME = "Notriage"
APP_VERSION = "0.0.4"
APP_COUNTER = "aaf"
CONFIG_DIR = os.path.expanduser("~/.config/notriage")
DATA_FILE = os.path.join(CONFIG_DIR, "notes.yaml")
LOG_DIR = os.path.join(CONFIG_DIR, "logs")

SETTINGS_FILE = os.path.join(CONFIG_DIR, "settings.yaml")
DAILY_ID_COUNTER_FILE = os.path.join(CONFIG_DIR, "daily_id_counter.yaml")

N3_FILENAME_PATTERN = re.compile(r"^n3-\d{7}[a-z]{2}-[a-z0-9-]{7}-[a-z0-9-]{4}\.yaml$")

FILE_HEADER_COMMENT = """# This file contains notes formatted for the notetaking utility called 'Notriage.' However, each entry (note) is intended for easy reading by humans or software. The exact formatting may vary, but each entry should contain at least the following:
# - A title (which may be a placeholder, like "No title provided" -- them's the breaks).
# - The content of the note itself
# - At least one tag (which again may be a placeholder)
# - The time the note was first created
# - A date relevant to the note -- this might be a note tied to the content, like July 4, 1776, or -- more likely -- the same date as the note's creation
# - A (probably) unique ID. This is meant to reduce the possibility of clashing, duplication, or overwriting if multiple files are combined. You shouldn't have to worry about it.
#
# It would be best not to hand-edit this file unless you don't mind the risk of data loss. If you feel you must edit it, working on a copy would be a good idea.
"""


def normalize_disposition(raw_val):
    """Normalizes disposition text to a single-line trimmed string, or '' when blank."""
    if raw_val is None:
        return ""
    collapsed = re.sub(r"\s+", " ", str(raw_val)).strip()
    return collapsed


def normalize_host7(raw_host=None):
    host_source = raw_host if raw_host is not None else socket.gethostname()
    short_host = str(host_source or "").split(".")[0].strip().lower()
    cleaned = re.sub(r"[^a-z0-9]", "", short_host)[:7]
    if not cleaned:
        cleaned = "host"
    return cleaned.ljust(7, "-")


def normalize_topic4(raw_topic=None):
    cleaned = re.sub(r"[^a-z0-9]", "", str(raw_topic or "").strip().lower())[:4]
    if not cleaned:
        return "genl"
    return cleaned.ljust(4, "-") if len(cleaned) < 4 else cleaned


def _next_same_day_xx(directory, yyyyddd, host7, topic4):
    target_dir = directory or CONFIG_DIR
    for idx in range(26 ** 2):
        xx = _encode_base26_two(idx)
        candidate = f"n3-{yyyyddd}{xx}-{host7}-{topic4}.yaml"
        if not os.path.exists(os.path.join(target_dir, candidate)):
            return xx
    return "zz"


def build_n3_note_filename(
    dt_obj=None,
    directory=None,
    hostname=None,
    topic_slug="genl",
    xx_code=None,
):
    d = dt_obj or datetime.date.today()
    yyyyddd = f"{d.year}{d.timetuple().tm_yday:03d}"
    host7 = normalize_host7(hostname)
    topic4 = normalize_topic4(topic_slug)
    xx = xx_code if xx_code else _next_same_day_xx(directory or CONFIG_DIR, yyyyddd, host7, topic4)
    return f"n3-{yyyyddd}{xx}-{host7}-{topic4}.yaml"


def is_standard_n3_filename(file_path):
    base = os.path.basename(str(file_path or "").strip())
    return bool(N3_FILENAME_PATTERN.match(base))


def create_timestamped_backup(file_path):
    if not file_path or not os.path.exists(file_path):
        return None
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = f"{file_path}.bak_{stamp}"
    shutil.copy2(file_path, backup_path)
    return backup_path


def _canonical_note_signature(note):
    if not isinstance(note, dict):
        return repr(note)
    sig_obj = {k: v for k, v in note.items() if k not in ("viewed_at",)}
    return repr(sorted(sig_obj.items()))


def merge_note_lists(existing_notes, incoming_notes):
    """
    Merges incoming_notes into existing_notes by note 'id'.
    Skips exact duplicates and keeps both entries when two records share an 'id'
    with different content/fields so no edits are lost.
    """
    merged = []
    seen_exact = set()
    by_id = {}

    def add_record(rec):
        if not isinstance(rec, dict):
            return
        sig = _canonical_note_signature(rec)
        if sig in seen_exact:
            return
        seen_exact.add(sig)
        nid = str(rec.get("id") or "").strip()
        if nid:
            by_id.setdefault(nid, []).append(rec)
        merged.append(rec)

    for item in (existing_notes or []):
        add_record(item)
    for item in (incoming_notes or []):
        add_record(item)

    return merged


def _format_ordinal_unix_stamp(value):
    if value is None or value == "":
        return value
    s = str(value).strip()
    if re.match(r"^\d{7}-\d+$", s):
        return s
    dt_obj = None
    if re.match(r"^\d+(\.\d+)?$", s):
        try:
            dt_obj = datetime.datetime.fromtimestamp(float(s))
        except Exception:
            dt_obj = None
    if dt_obj is None:
        try:
            dt_obj = datetime.datetime.fromisoformat(s)
        except Exception:
            return value
    d_val = dt_obj.date()
    unix_ts = int(dt_obj.timestamp())
    return f"{d_val.year}{d_val.timetuple().tm_yday:03d}-{unix_ts}"


def _order_note_for_yaml(note):
    if not isinstance(note, dict):
        return note
    ordered = {}
    disp_val = normalize_disposition(note.get("disposition"))
    for key in ("title", "date", "created_at", "category", "tags", "disposition", "content", "id"):
        if key == "disposition":
            if disp_val:
                ordered[key] = disp_val
            continue
        if key in note:
            if key == "created_at":
                ordered[key] = _format_ordinal_unix_stamp(note[key])
            else:
                ordered[key] = note[key]
    for key, val in note.items():
        if key == "primary_tag" or key in ordered:
            continue
        if key in ("updated_at", "viewed_at"):
            ordered[key] = _format_ordinal_unix_stamp(val)
        else:
            ordered[key] = val
    return ordered


def _dump_notes_yaml(notes_list, file_obj):
    prepared = [_order_note_for_yaml(n) for n in (notes_list or [])]
    dumped = yaml.safe_dump(prepared, default_flow_style=False, allow_unicode=True, sort_keys=False)
    spaced = re.sub(r"(?m)^(- title:)", r"\n\n\1", dumped)
    if spaced.startswith("\n\n"):
        spaced = spaced[2:]
    file_obj.write(FILE_HEADER_COMMENT)
    file_obj.write("\n")
    file_obj.write(spaced)


def load_settings():
    """Loads user settings, auto-creating the file with defaults if it doesn't exist."""
    default_settings = {
        "visual_feedback": True,
        "flash_duration": 300,
        "inline_expand_lines": 25,
        "links_clickable": True,
        "link_display_style": "bold",
        "link_color": "#1a5fb4",
    }

    os.makedirs(CONFIG_DIR, exist_ok=True)

    if not os.path.exists(SETTINGS_FILE):
        save_settings(default_settings)
        return default_settings

    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            loaded = yaml.safe_load(f)
            if isinstance(loaded, dict):
                default_settings.update(loaded)
    except Exception:
        pass

    return default_settings


def save_settings(settings_dict):
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            yaml.dump(settings_dict, f, default_flow_style=False)
    except Exception:
        pass


SPLASHIN_DIR = os.path.join(PROJECT_ROOT, "n3_assets", "splashin")
SPLASHOUT_DIR = os.path.join(PROJECT_ROOT, "n3_assets", "splashout")

os.makedirs(CONFIG_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

USAGE_COUNTER_FILE = os.path.join(CONFIG_DIR, "counter.txt")

INSTALL_ID_FILE = os.path.join(CONFIG_DIR, "install_id.txt")


def normalize_install_code(raw_val):
    cleaned = re.sub(r"[^a-z0-9]", "", (raw_val or "").strip().lower())
    if len(cleaned) >= 3:
        return cleaned[:3]
    alphabet = "abcdefghijklmnopqrstuvwxyz0123456789"
    while len(cleaned) < 3:
        cleaned += random.choice(alphabet)
    return cleaned


def get_or_create_install_id():
    if os.path.exists(INSTALL_ID_FILE):
        try:
            with open(INSTALL_ID_FILE, "r", encoding="utf-8") as f:
                existing = f.read().strip().lower()
                if re.match(r"^[a-z0-9]{3}$", existing):
                    return existing
        except Exception:
            pass
    install_id = normalize_install_code("")
    try:
        with open(INSTALL_ID_FILE, "w", encoding="utf-8") as f:
            f.write(install_id)
    except Exception:
        pass
    return install_id


def set_install_id(raw_val):
    code = normalize_install_code(raw_val)
    try:
        with open(INSTALL_ID_FILE, "w", encoding="utf-8") as f:
            f.write(code)
    except Exception:
        pass
    return code


def _encode_base26_two(num):
    val = max(0, int(num)) % (26 ** 2)
    first = chr(97 + (val // 26))
    second = chr(97 + (val % 26))
    return f"{first}{second}"


def _next_utc_day_counter_code(tag5="-----"):
    utc_day_key = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    state = {"utc_day": utc_day_key, "counts": {}}
    if os.path.exists(DAILY_ID_COUNTER_FILE):
        try:
            with open(DAILY_ID_COUNTER_FILE, "r", encoding="utf-8") as f:
                loaded = yaml.safe_load(f)
                if isinstance(loaded, dict):
                    if loaded.get("utc_day") == utc_day_key and isinstance(loaded.get("counts"), dict):
                        state["counts"] = dict(loaded["counts"])
        except Exception:
            pass

    cur_val = int(state["counts"].get(tag5, 0))
    code = _encode_base26_two(cur_val)
    state["counts"][tag5] = (cur_val + 1) % (26 ** 2)

    try:
        with open(DAILY_ID_COUNTER_FILE, "w", encoding="utf-8") as f:
            yaml.dump(state, f, default_flow_style=False, allow_unicode=True)
    except Exception:
        pass

    return code


def _format_tag5(tags, parent=None, interactive=False, category=None):
    if category is not None:
        return FlagHelper.normalize_note_category(category)
    code5, _, _ = TagHelper.resolve_tag5(tags, parent=parent, interactive=interactive)
    return code5


def _to_ordinal_yyyyddd(date_str=None, created_at_str=None):
    if created_at_str:
        s = str(created_at_str).strip()
        m_stamp = re.match(r"^(\d{7})-\d+$", s)
        if m_stamp:
            return m_stamp.group(1)
        try:
            dt_obj = datetime.datetime.fromisoformat(s)
            d_val = dt_obj.date()
            return f"{d_val.year}{d_val.timetuple().tm_yday:03d}"
        except Exception:
            pass

    if date_str:
        m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", str(date_str).strip())
        if m:
            try:
                d_val = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                return f"{d_val.year}{d_val.timetuple().tm_yday:03d}"
            except Exception:
                pass

    now_utc = datetime.datetime.now(datetime.timezone.utc).date()
    return f"{now_utc.year}{now_utc.timetuple().tm_yday:03d}"


def get_username_slug():
    raw_user = os.environ.get("USER") or os.environ.get("LOGNAME") or "user"
    slug = re.sub(r"[^a-z0-9]+", "-", raw_user.strip().lower()).strip("-")
    return slug or "user"


def format_ordinal_alpha_day(dt_obj=None, directory=None, prefix="", suffix=""):
    d = dt_obj or datetime.date.today()
    yday = f"{d.timetuple().tm_yday:03d}"
    base = f"{d.year}{yday}"
    for ch in "abcdefghijklmnopqrstuvwxyz":
        token = f"{base}{ch}"
        candidate = f"{prefix}{token}{suffix}"
        if not directory or not os.path.exists(os.path.join(directory, candidate)):
            return token
    return f"{base}z"


def build_new_pool_filename(pool_name="notes", directory=None):
    return build_n3_note_filename(
        dt_obj=datetime.date.today(),
        directory=directory,
        topic_slug=pool_name,
    )


def _read_notes_and_meta(file_path):
    default_meta = {
        "app": "notriage",
        "pool": "notes",
        "install_id": get_or_create_install_id(),
        "created_at": datetime.datetime.now().isoformat(),
        "updated_at": datetime.datetime.now().isoformat(),
    }
    if not os.path.exists(file_path):
        return [], dict(default_meta)
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            loaded = yaml.safe_load(f)
    except Exception:
        return [], dict(default_meta)

    if isinstance(loaded, list):
        return loaded, dict(default_meta)
    if isinstance(loaded, dict) and isinstance(loaded.get("notes"), list):
        meta = dict(default_meta)
        for k in ("app", "pool", "install_id", "created_at", "updated_at"):
            if k in loaded and loaded[k]:
                meta[k] = loaded[k]
        return loaded["notes"], meta
    return [], dict(default_meta)


def _write_notes_with_meta(file_path, notes_list, meta=None, pool_name="notes"):
    now_iso = datetime.datetime.now().isoformat()
    base_meta = dict(meta) if isinstance(meta, dict) else {}
    doc = {
        "app": base_meta.get("app") or "notriage",
        "pool": base_meta.get("pool") or pool_name or "notes",
        "install_id": base_meta.get("install_id") or get_or_create_install_id(),
        "created_at": base_meta.get("created_at") or now_iso,
        "updated_at": now_iso,
        "notes": [_order_note_for_yaml(n) for n in (notes_list or [])],
    }
    with open(file_path, "w", encoding="utf-8") as f:
        yaml.dump(doc, f, default_flow_style=False, allow_unicode=True, sort_keys=False)


def get_next_counter():
    if not os.path.exists(USAGE_COUNTER_FILE):
        val = 0
    else:
        try:
            with open(USAGE_COUNTER_FILE, "r") as f:
                val = int(f.read().strip())
        except Exception:
            val = 0

    val = (val + 1) % (26 ** 5)
    with open(USAGE_COUNTER_FILE, "w") as f:
        f.write(str(val))

    s = ""
    temp = val
    for _ in range(5):
        s = chr(97 + (temp % 26)) + s
        temp //= 26
    return s


def crash_handler(exctype, value, tb):
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = os.path.join(LOG_DIR, f"crash_{timestamp}.log")
    with open(log_path, "w") as f:
        f.write(f"Notriage Crash Log - Version {APP_VERSION} ({APP_COUNTER})\n")
        f.write(f"Timestamp: {datetime.datetime.now().isoformat()}\n")
        f.write("=" * 60 + "\n")
        traceback.print_exception(exctype, value, tb, file=f)
    print(f"\n[CRITICAL ERROR] Notriage crash logged to: {log_path}\n")
    sys.exit(1)


sys.excepthook = crash_handler

SHORTHAND_DICT = {
    "w/": "with", "w/o": "without", "b/t": "between", "ppl": "people",
    "psn": "person", "n": "and", "ZG": "Zagreb", "HR": "Croatia",
    "pct": "percent", "tf": "therefore", "hhold": "household", "lang": "language",
}


def expand_shorthand(text):
    words = text.split()
    return " ".join([SHORTHAND_DICT.get(w, w) for w in words])


def attach_context_menu(widget):
    """Adds a right-click context menu, keyboard selection/undo/redo wiring, and visual flash feedback."""
    menu = tk.Menu(widget, tearoff=0)

    def do_cut():
        widget.event_generate("<<Cut>>")
        flash_widget(widget)

    def do_copy():
        widget.event_generate("<<Copy>>")
        flash_widget(widget)

    def do_paste():
        widget.event_generate("<<Paste>>")

    menu.add_command(label="Cut", command=do_cut)
    menu.add_command(label="Copy", command=do_copy)
    menu.add_command(label="Paste", command=do_paste)

    def show_popup(event):
        widget.focus_set()
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    widget.bind("<Button-3>", show_popup)
    widget.bind("<Control-a>", lambda e, w=widget: select_all_in_widget(w))
    widget.bind("<Control-A>", lambda e, w=widget: select_all_in_widget(w))

    if isinstance(widget, tk.Text):
        widget.bind("<Control-z>", lambda e: (widget.edit_undo(), "break")[1])
        widget.bind("<Control-Z>", lambda e: (widget.edit_undo(), "break")[1])
        widget.bind("<Control-y>", lambda e: (widget.edit_redo(), "break")[1])
        widget.bind("<Control-Y>", lambda e: (widget.edit_redo(), "break")[1])

        widget.bind("<Control-c>", lambda e: widget.after_idle(lambda: flash_widget(widget)))
        widget.bind("<Control-C>", lambda e: widget.after_idle(lambda: flash_widget(widget)))
        widget.bind("<Control-x>", lambda e: widget.after_idle(lambda: flash_widget(widget)))
        widget.bind("<Control-X>", lambda e: widget.after_idle(lambda: flash_widget(widget)))


def flash_widget(widget):
    """Flashes the text widget background color briefly if enabled in preferences."""
    settings = load_settings()
    if not settings.get("visual_feedback", True):
        return

    duration = settings.get("flash_duration", 300)
    try:
        old_bg = widget.cget("background")
        widget.config(background="#e0f7fa")
        widget.after(duration, lambda: widget.config(background=old_bg))
    except Exception:
        pass


def format_approx_line_count(line_count):
    """Formats visual line count for 'Expand here (~XX total lines)' button text."""
    n = max(1, int(line_count))
    if n >= 1000:
        k_val = int(round(n / 1000.0))
        return f"~{max(1, k_val)}k"
    return f"~{n}"


def parse_date_string(date_str):
    return normalize_date(date_str)


def generate_note_id(content=None, date_str=None, tags=None, created_at_str=None, existing_ids=None, seq_index=None, parent=None, interactive=False, category=DEFAULT_CATEGORY_SLUG):
    yyyyddd = _to_ordinal_yyyyddd(date_str=date_str, created_at_str=created_at_str)
    xxx = get_or_create_install_id()
    tag5 = _format_tag5(tags or [], parent=parent, interactive=interactive, category=category)
    taken = set(existing_ids or ())

    if seq_index is not None:
        for offset in range(26 ** 2):
            zz = _encode_base26_two(seq_index + offset)
            candidate = f"n3-{yyyyddd}-{xxx}-{zz}-{tag5}"
            if candidate not in taken:
                return candidate

    for _ in range(26 ** 2):
        zz = _next_utc_day_counter_code(tag5=tag5)
        candidate = f"n3-{yyyyddd}-{xxx}-{zz}-{tag5}"
        if candidate not in taken:
            return candidate

    return f"n3-{yyyyddd}-{xxx}-zz-{tag5}"


def _extract_quoted_title(line):
    """Returns unquoted title string if line is wrapped in matching single or double quotes, else None."""
    s = line.strip()
    if len(s) >= 2 and s[0] in ('"', "'") and s[-1] == s[0]:
        return s[1:-1].strip()
    return None


def _extract_tag_tokens(line, allow_single_unlabeled=False):
    s = line.strip()
    if not s:
        return None, False

    has_comma = "," in s
    raw_tokens = [t.strip().lower() for t in re.split(r"[,\s]+", s) if t.strip()]
    if not raw_tokens:
        return None, False

    if not all(re.match(r"^[a-zA-Z0-9_-]+$", t) for t in raw_tokens):
        return None, False

    if len(raw_tokens) == 1 and not has_comma and not allow_single_unlabeled:
        return None, False

    is_single_unlabeled = (len(raw_tokens) == 1 and not has_comma)
    return raw_tokens, is_single_unlabeled


def parse_note_chunk(chunk):
    raw_lines = [
        line.rstrip()
        for line in chunk.splitlines()
        if not line.lstrip().startswith("###")
    ]
    if not raw_lines:
        return None

    today_iso = datetime.date.today().strftime("%Y-%m-%d")
    date_str = today_iso
    has_date = False
    has_tags = False
    has_title = False
    tags = []
    title = ""

    idx = 0
    n_lines = len(raw_lines)
    header_fields_found = 0

    while idx < n_lines and header_fields_found < 3:
        line = raw_lines[idx].strip()
        if not line:
            idx += 1
            continue

        if re.match(r"^(?:-30-|#{1,2}30#{1,2})$", line):
            break

        matched_header = False

        m_date = re.match(r"^date\s*:?\s+(.+)$", line, re.IGNORECASE)
        m_tags = re.match(r"^tags\s*:?\s+(.+)$", line, re.IGNORECASE)
        m_title = re.match(r"^title\s*:?\s+(.+)$", line, re.IGNORECASE)

        if m_date and not has_date:
            parsed_d, ok = parse_date_string(m_date.group(1))
            if ok:
                date_str = parsed_d
                has_date = True
                header_fields_found += 1
                idx += 1
                matched_header = True

        elif m_tags and not has_tags:
            parsed_t, _ = _extract_tag_tokens(m_tags.group(1), allow_single_unlabeled=True)
            if parsed_t:
                tags.extend(parsed_t)
                has_tags = True
                header_fields_found += 1
                idx += 1
                matched_header = True

        elif m_title and not has_title:
            raw_t = m_title.group(1).strip()
            unquoted = _extract_quoted_title(raw_t)
            title = unquoted if unquoted is not None else raw_t
            has_title = True
            header_fields_found += 1
            idx += 1
            matched_header = True

        if not matched_header:
            if not has_title:
                unquoted = _extract_quoted_title(line)
                if unquoted is not None:
                    title = unquoted
                    has_title = True
                    header_fields_found += 1
                    idx += 1
                    matched_header = True

        if not matched_header:
            if not has_date:
                parsed_d, ok = parse_date_string(line)
                if ok:
                    date_str = parsed_d
                    has_date = True
                    header_fields_found += 1
                    idx += 1
                    matched_header = True

        if not matched_header:
            if not has_tags:
                parsed_t, is_single_unlabeled = _extract_tag_tokens(line, allow_single_unlabeled=True)
                if parsed_t:
                    tags.extend(parsed_t)
                    has_tags = True
                    header_fields_found += 1
                    if not is_single_unlabeled:
                        idx += 1
                    matched_header = True

        if not matched_header:
            break

    while idx < n_lines and not raw_lines[idx].strip():
        idx += 1

    content = "\n".join(raw_lines[idx:]).strip()
    if not content:
        return None

    if not has_tags:
        tags.append("untagged")

    if not has_date:
        tags.append("undated")
        content = f"(entered {today_iso}; original note undated)\n" + content

    if not (has_date and has_tags and has_title):
        tags.append("sort")

    if has_date and date_str != "YYYY-MM-DD":
        parts = date_str.split("-")
        if len(parts) >= 1 and parts[0] != "YYYY":
            tags.append(parts[0])
        if len(parts) >= 2 and parts[1] != "MM":
            tags.append(f"{parts[0]}-{parts[1]}")
        if len(parts) == 3 and parts[2] != "DD":
            tags.append(date_str)

    deduped_tags = TagHelper.expand_auto_tags(list(dict.fromkeys(tags)))
    created_ts = _format_ordinal_unix_stamp(datetime.datetime.now().isoformat())
    cat_slug = DEFAULT_CATEGORY_SLUG
    note_id = generate_note_id(
        content=content,
        date_str=date_str,
        tags=deduped_tags,
        created_at_str=created_ts,
        category=cat_slug,
    )
    return {
        "title": title or "(No title provided)",
        "date": date_str,
        "created_at": created_ts,
        "category": cat_slug,
        "tags": deduped_tags,
        "content": content,
        "id": note_id,
    }


def ingest_file(file_path, app_instance=None):
    if not os.path.exists(file_path):
        return 0, "File does not exist."
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        raw_text = f.read()

    raw_text = re.split(r"(?m)^\s*(?:-30-|#{1,2}30#{1,2})\s*$", raw_text, maxsplit=1)[0]

    chunks = re.split(r"(?m)^\s*(?:\$\$\$|///)\s*$", raw_text)
    parsed_notes = [parse_note_chunk(c) for c in chunks if c.strip()]
    parsed_notes = [n for n in parsed_notes if n]

    if not parsed_notes:
        return 0, "No valid notes found in file."

    priv_helper = getattr(app_instance, "private_helper", None) if app_instance is not None else None
    if priv_helper is not None and any(priv_helper.has_protected_tag(n) for n in parsed_notes):
        if not priv_helper.ensure_unlocked(
            parent=app_instance,
            reason_text="Enter your password or PIN to ingest notes tagged 'private' or 'hush'.",
        ):
            return 0, "Ingestion canceled because 'private' or 'hush' notes were not unlocked."

    target_path = getattr(app_instance, "active_notes_file", None) or DATA_FILE
    existing_notes = []
    if os.path.exists(target_path):
        try:
            with open(target_path, "r", encoding="utf-8") as f:
                existing_notes = yaml.safe_load(f) or []
        except Exception:
            existing_notes = []

    existing_notes.extend(parsed_notes)
    to_write = (
        priv_helper.prepare_for_disk_write(existing_notes, parent=app_instance)
        if priv_helper is not None
        else existing_notes
    )
    with open(target_path, "w", encoding="utf-8") as f:
        _dump_notes_yaml(to_write, f)

    FlagHelper.save_category_counts(FlagHelper.compute_category_counts(existing_notes))

    today_iso = datetime.date.today().strftime("%Y-%m-%d")
    try:
        with open(file_path, "a", encoding="utf-8") as f:
            f.write(f"\n# Note: the contents of this file have been added to Notriage as of {today_iso}\n")
    except Exception:
        pass

    return len(parsed_notes), f"Successfully ingested {len(parsed_notes)} notes from {os.path.basename(file_path)}."


class NotriageApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.withdraw()

        self.title("Notriage — Note & Data Organizing Utility")
        self.geometry("900x650")
        self.minsize(800, 520)

        style = ttk.Style()
        style.theme_use("default")

        style.configure("Card.TFrame", background="#ffffff", relief="flat", borderwidth=0)
        style.configure("CardHeader.TLabel", background="#ffffff", font=("Helvetica", 10, "bold"))
        style.configure("CardMeta.TLabel", background="#ffffff", font=("Helvetica", 8, "italic"), foreground="#555555")
        style.configure("CardBody.TLabel", background="#ffffff", font=("Helvetica", 9), foreground="#111111")
        style.configure("Card.TButton", font=("Helvetica", 9), padding=(8, 1))
        style.configure("Sidebar.TButton", anchor="w", padding=(10, 5))

        self.expand_shorthand_var = tk.BooleanVar(value=False)
        self.notes_data = []
        self._add_note_leave_guard = None
        self.active_note_windows = {}
        self.active_notes_file = self._resolve_initial_notes_file()
        self.notes_loaded_label = None

        self.private_helper = PrivateNoteHelper(self)
        self.load_data()
        FlagHelper.save_category_counts(FlagHelper.compute_category_counts(self.notes_data))
        self.setup_ui()

        splash = SplashHelper.show_splash(
            self, SPLASHIN_DIR, duration_ms=2500,
            title_text="Notriage", subtitle_text=f"Version {APP_VERSION} ({APP_COUNTER})"
        )
        self.after(2500, lambda: self.finish_splash(splash))

    def _resolve_initial_notes_file(self):
        if os.path.exists(DATA_FILE):
            return DATA_FILE
        n3_files = sorted(
            f for f in os.listdir(CONFIG_DIR)
            if N3_FILENAME_PATTERN.match(f)
        )
        if n3_files:
            return os.path.join(CONFIG_DIR, n3_files[-1])
        return os.path.join(CONFIG_DIR, build_n3_note_filename(directory=CONFIG_DIR))

    def finish_splash(self, splash_win):
        splash_win.destroy()
        self.deiconify()

    def _refresh_header_status(self):
        notes_count = len(self.notes_data) if hasattr(self, "notes_data") else 0
        if self.notes_loaded_label and self.notes_loaded_label.winfo_exists():
            self.notes_loaded_label.config(text=f"Notes loaded: {notes_count}")

    def _ui_open_note_file(self, return_to_prefs=False):
        if callable(self._add_note_leave_guard):
            if not self._add_note_leave_guard():
                return
        initial_dir = os.path.dirname(getattr(self, "active_notes_file", None) or DATA_FILE) or CONFIG_DIR
        chosen = filedialog.askopenfilename(
            parent=self,
            title="Open YAML note file",
            initialdir=initial_dir,
            filetypes=[("YAML files", "*.yaml *.yml"), ("All files", "*.*")],
        )
        if not chosen:
            return
        ok, msg = self.open_note_file(chosen)
        self._refresh_header_status()
        if ok:
            messagebox.showinfo("Note file opened", msg, parent=self)
            if return_to_prefs:
                self.show_prefs_page()
            else:
                self.show_recent_page()
        else:
            messagebox.showerror("Open failed", msg, parent=self)

    def _ui_merge_note_files(self, return_to_prefs=False):
        if callable(self._add_note_leave_guard):
            if not self._add_note_leave_guard():
                return
        initial_dir = os.path.dirname(getattr(self, "active_notes_file", None) or DATA_FILE) or CONFIG_DIR
        incoming = filedialog.askopenfilename(
            parent=self,
            title="Select YAML note file to merge",
            initialdir=initial_dir,
            filetypes=[("YAML files", "*.yaml *.yml"), ("All files", "*.*")],
        )
        if not incoming:
            return
        topic_input = simpledialog.askstring(
            "Merged file topic",
            "Enter a topic slug for the new merged file (4 chars, default: genl):",
            initialvalue="genl",
            parent=self,
        )
        if topic_input is None:
            return
        topic4 = normalize_topic4(topic_input)
        ok, msg, _ = self.merge_note_files(incoming, topic_slug=topic4, output_dir=CONFIG_DIR)
        self._refresh_header_status()
        if ok:
            messagebox.showinfo("Merge complete", msg, parent=self)
            if return_to_prefs:
                self.show_prefs_page()
            else:
                self.show_recent_page()
        else:
            messagebox.showerror("Merge failed", msg, parent=self)

    def _is_n3_id_format(self, note_id):
        return bool(re.match(r"^n3-\d{7}-[a-z0-9]{3}-[a-z]{2}-[a-z0-9-]{1,16}$", str(note_id or "").strip()))

    def _migrate_note_ids_if_needed(self):
        changed = False
        seen_ids = set()
        group_seq = {}

        for note in self.notes_data:
            if not isinstance(note, dict):
                continue
            orig_tags = list(note.get("tags", []))
            updated_tags = list(orig_tags)
            cat_slug = FlagHelper.normalize_note_category(note.get("category"))
            note["category"] = cat_slug

            cur_id = str(note.get("id") or "").strip()
            if self._is_n3_id_format(cur_id) and cur_id not in seen_ids:
                seen_ids.add(cur_id)
                continue

            yyyyddd = _to_ordinal_yyyyddd(
                date_str=note.get("date"),
                created_at_str=note.get("created_at"),
            )
            group_key = (yyyyddd, cat_slug)
            seq_idx = group_seq.get(group_key, 0)
            new_id = generate_note_id(
                content=note.get("content", ""),
                date_str=note.get("date"),
                tags=updated_tags,
                created_at_str=note.get("created_at"),
                existing_ids=seen_ids,
                seq_index=seq_idx,
                parent=self,
                interactive=False,
                category=cat_slug,
            )
            group_seq[group_key] = seq_idx + 1
            note["id"] = new_id
            seen_ids.add(new_id)
            changed = True

        if changed:
            self.save_data()

    def load_data(self):
        target_path = getattr(self, "active_notes_file", None) or DATA_FILE
        if os.path.exists(target_path):
            try:
                with open(target_path, "r", encoding="utf-8") as f:
                    loaded = yaml.safe_load(f) or []
                    if isinstance(loaded, list):
                        self.notes_data = loaded
                    elif isinstance(loaded, dict) and isinstance(loaded.get("notes"), list):
                        self.notes_data = loaded["notes"]
                    else:
                        self.notes_data = []
            except Exception:
                self.notes_data = []
        else:
            self.notes_data = []

        for note in self.notes_data:
            if isinstance(note, dict):
                if "primary_tag" not in note:
                    tags = note.get("tags", ["sort"])
                    note["primary_tag"] = tags[0] if tags else "sort"
                if "category" not in note:
                    note["category"] = DEFAULT_CATEGORY_SLUG
                if "disposition" in note:
                    note["disposition"] = normalize_disposition(note.get("disposition"))
                if self.private_helper.has_protected_tag(note) and not note.get("content"):
                    note["content"] = LOCKED_CONTENT_PLACEHOLDER

        self._migrate_note_ids_if_needed()

    def save_data(self):
        target_path = getattr(self, "active_notes_file", None) or DATA_FILE
        os.makedirs(os.path.dirname(target_path) or CONFIG_DIR, exist_ok=True)
        to_write = self.private_helper.prepare_for_disk_write(self.notes_data, parent=self)
        with open(target_path, "w", encoding="utf-8") as f:
            _dump_notes_yaml(to_write, f)

    def open_note_file(self, file_path, topic_slug="genl"):
        if not file_path or not os.path.exists(file_path):
            return False, "Selected YAML note file does not exist."
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                loaded = yaml.safe_load(f)
        except Exception as exc:
            return False, f"Could not parse YAML file: {exc}"

        if isinstance(loaded, list):
            notes_list = loaded
        elif isinstance(loaded, dict) and isinstance(loaded.get("notes"), list):
            notes_list = loaded["notes"]
        elif loaded is None:
            notes_list = []
        else:
            return False, "File is not a valid Notriage YAML note list."

        self.active_notes_file = file_path
        self.notes_data = notes_list
        for note in self.notes_data:
            if isinstance(note, dict):
                if "category" not in note:
                    note["category"] = DEFAULT_CATEGORY_SLUG
                if "disposition" in note:
                    note["disposition"] = normalize_disposition(note.get("disposition"))
                if self.private_helper.has_protected_tag(note) and not note.get("content"):
                    note["content"] = LOCKED_CONTENT_PLACEHOLDER

        FlagHelper.save_category_counts(FlagHelper.compute_category_counts(self.notes_data))

        suggested_name = build_n3_note_filename(directory=os.path.dirname(file_path), topic_slug=topic_slug)
        naming_note = ""
        if not is_standard_n3_filename(file_path):
            naming_note = f" (Tip: preferred format is {suggested_name})"
        return True, f"Opened {os.path.basename(file_path)} ({len(self.notes_data)} notes){naming_note}."

    def create_new_n3_note_file(self, topic_slug="genl", directory=None):
        target_dir = directory or CONFIG_DIR
        os.makedirs(target_dir, exist_ok=True)
        filename = build_n3_note_filename(
            dt_obj=datetime.date.today(),
            directory=target_dir,
            topic_slug=topic_slug,
        )
        new_path = os.path.join(target_dir, filename)
        self.active_notes_file = new_path
        self.notes_data = []
        self.save_data()
        FlagHelper.save_category_counts(FlagHelper.compute_category_counts(self.notes_data))
        return new_path

    def merge_note_files(self, incoming_file_path, topic_slug="genl", output_dir=None):
        if not incoming_file_path or not os.path.exists(incoming_file_path):
            return False, "Incoming YAML note file does not exist.", None

        active_path = getattr(self, "active_notes_file", None) or DATA_FILE
        dest_dir = output_dir or CONFIG_DIR
        os.makedirs(dest_dir, exist_ok=True)

        create_timestamped_backup(active_path)
        create_timestamped_backup(incoming_file_path)

        existing_notes, _ = _read_notes_and_meta(active_path)
        incoming_notes, _ = _read_notes_and_meta(incoming_file_path)

        merged_notes = merge_note_lists(existing_notes, incoming_notes)
        merged_filename = build_n3_note_filename(
            dt_obj=datetime.date.today(),
            directory=dest_dir,
            topic_slug=topic_slug,
        )
        merged_path = os.path.join(dest_dir, merged_filename)

        to_write = self.private_helper.prepare_for_disk_write(merged_notes, parent=self)
        with open(merged_path, "w", encoding="utf-8") as f:
            _dump_notes_yaml(to_write, f)

        self.active_notes_file = merged_path
        self.notes_data = merged_notes
        FlagHelper.save_category_counts(FlagHelper.compute_category_counts(self.notes_data))
        return True, f"Merged {len(merged_notes)} notes into {merged_filename} (backups created).", merged_path

    def _get_exportable_notes(self, notes_list):
        protected = [n for n in notes_list if self.private_helper.has_protected_tag(n)]
        if not protected:
            return list(notes_list), True

        if not self.private_helper.ensure_unlocked(
            parent=self,
            reason_text="Enter your password or PIN to include 'private' or 'hush' notes in export.",
        ):
            return None, False

        exported = []
        for n in notes_list:
            rec = dict(n)
            if self.private_helper.has_protected_tag(rec):
                plain = self.private_helper.reveal_note_content(rec, parent=self)
                if plain is None:
                    return None, False
                rec["content"] = plain
            rec.pop("_plain_content", None)
            rec.pop("private_payload", None)
            exported.append(rec)
        return exported, True

    def setup_ui(self):
        header_frame = ttk.Frame(self, padding=10)
        header_frame.pack(side=tk.TOP, fill=tk.X)

        left_stack = ttk.Frame(header_frame)
        left_stack.pack(side=tk.LEFT, anchor=tk.W)

        title_label = ttk.Label(left_stack, text="Notriage", font=("Helvetica", 14, "bold"))
        title_label.pack(anchor=tk.W)

        version_label = ttk.Label(left_stack, text=f"v{APP_VERSION}", font=("Helvetica", 9, "italic"), foreground="#555555")
        version_label.pack(anchor=tk.W)

        right_stack = ttk.Frame(header_frame)
        right_stack.pack(side=tk.RIGHT, anchor=tk.E)

        run_label = ttk.Label(right_stack, text=f"Run counter: {APP_COUNTER}", font=("Helvetica", 10, "italic"))
        run_label.pack(anchor=tk.E)

        notes_count = len(self.notes_data) if hasattr(self, "notes_data") else 0
        self.notes_loaded_label = ttk.Label(right_stack, text=f"Notes loaded: {notes_count}", font=("Helvetica", 9, "italic"), foreground="#555555")
        self.notes_loaded_label.pack(anchor=tk.E)

        ttk.Separator(self, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=10, pady=2)

        main_container = ttk.Frame(self, padding=10)
        main_container.pack(fill=tk.BOTH, expand=True)

        nav_frame = ttk.Frame(main_container, padding=(0, 0, 10, 0))
        nav_frame.pack(side=tk.LEFT, fill=tk.Y)

        right_pane = ttk.Frame(main_container)
        right_pane.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        self.content_frame = ttk.Frame(right_pane, padding=0)
        self.content_frame.pack(fill=tk.BOTH, expand=True)

        menu_items = [
            ("[1] Add a note", self.show_add_page),
            ("[2] Search", self.show_search_page),
            ("[3] Browse notes", self.show_recent_page),
            ("[4] Browse tags", self.show_tags_page),
            ("[5] Ingest file", self.show_ingest_page),
            ("[6] About & Help", self.show_help_page),
            ("[7] Admin", self.show_prefs_page),
            ("[8] Quit", self.quit_app),
            ("[9] Restart", self.restart_app),
        ]

        def invoke_menu_cmd(cmd):
            if callable(self._add_note_leave_guard) and cmd is not self.show_add_page:
                if not self._add_note_leave_guard():
                    return
            cmd()

        ttk.Label(nav_frame, text="Main menu", font=("Helvetica", 12, "bold")).pack(anchor=tk.W, pady=(0, 6))

        for text, cmd in menu_items:
            ttk.Button(nav_frame, text=text, style="Sidebar.TButton", command=lambda c=cmd: invoke_menu_cmd(c)).pack(fill=tk.X, pady=2)

        def handle_num_shortcut(event, cmd):
            focused_widget = self.focus_get()
            if isinstance(focused_widget, (tk.Entry, ttk.Entry, tk.Text)):
                return
            invoke_menu_cmd(cmd)

        for idx, (_, command) in enumerate(menu_items, start=1):
            self.bind(str(idx), lambda event, cmd=command: handle_num_shortcut(event, cmd))

        self.show_recent_page()

    def clear_content(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()

    def create_scrollable_card_container(self):
        container = ttk.Frame(self.content_frame)
        container.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(container, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)

        scrollable_frame = tk.Frame(canvas)

        scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas_window = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")

        canvas.bind("<Configure>", lambda e: (
            canvas.itemconfig(canvas_window, width=e.width),
            scrollable_frame.config(width=e.width),
        ))

        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        return scrollable_frame

    def delete_note(self, note_id, refresh_callback=None, confirm=True, parent_win=None):
        target_note = next((n for n in self.notes_data if n.get("id") == note_id), None)
        if target_note is not None and self.private_helper.has_protected_tag(target_note):
            if not self.private_helper.ensure_unlocked(
                parent=parent_win or self,
                reason_text="Enter your password or PIN to delete this private/hush note.",
            ):
                return False

        if confirm:
            if not messagebox.askyesno(
                "Confirm deletion",
                f"Are you sure you want to permanently delete note {note_id}? This cannot be undone.",
                parent=parent_win or self,
            ):
                return False

        self.load_data()
        self.notes_data = [n for n in self.notes_data if n.get("id") != note_id]
        self.save_data()
        FlagHelper.save_category_counts(FlagHelper.compute_category_counts(self.notes_data))
        self._refresh_header_status()
        messagebox.showinfo("Deleted", f"Note {note_id} has been deleted.", parent=self)
        if refresh_callback:
            refresh_callback()
        else:
            self.show_recent_page()
        return True

    def open_note_editor(self, note, refresh_callback=None):
        RecentHelper.record_viewed(self, note)
        EditHelper.open_editor(
            self,
            note,
            lambda updated, prev_id=None: self.update_note_in_db(updated, refresh_callback, previous_id=prev_id),
            private_helper=self.private_helper,
            delete_callback=lambda nid: self.delete_note(nid, refresh_callback=refresh_callback, confirm=False),
        )

    def autosave_note_in_db(self, updated_note, previous_id=None):
        """Lightweight in-memory update + disk write during background autosave."""
        lookup_id = previous_id or updated_note.get("id")
        replaced = False
        for idx, note in enumerate(self.notes_data):
            if isinstance(note, dict) and (note.get("id") == lookup_id or note.get("id") == updated_note.get("id")):
                self.notes_data[idx] = updated_note
                replaced = True
                break
        if not replaced:
            self.notes_data.insert(0, updated_note)
        self.save_data()
        FlagHelper.save_category_counts(FlagHelper.compute_category_counts(self.notes_data))
        self._refresh_header_status()

    def update_note_in_db(self, updated_note, refresh_callback=None, previous_id=None):
        RecentHelper.record_edited(updated_note)
        lookup_id = previous_id or updated_note.get("id")
        self.load_data()
        for idx, note in enumerate(self.notes_data):
            if note.get("id") == lookup_id or note.get("id") == updated_note.get("id"):
                self.notes_data[idx] = updated_note
                break
        self.save_data()
        FlagHelper.save_category_counts(FlagHelper.compute_category_counts(self.notes_data))
        self._refresh_header_status()
        if refresh_callback:
            refresh_callback()
        else:
            self.show_recent_page()

    def open_full_viewer(self, note, refresh_callback=None):
        if self.private_helper.has_protected_tag(note):
            revealed = self.private_helper.reveal_note_content(
                note,
                parent=self,
                reason_text="Enter your password or PIN to view this private/hush note.",
            )
            if revealed is None:
                return
            body_source = revealed
        else:
            body_source = note["content"]

        RecentHelper.record_viewed(self, note)
        note_id = note["id"]

        if note_id in self.active_note_windows:
            existing_window = self.active_note_windows[note_id]
            try:
                existing_window.lift()
                existing_window.focus_set()
                return
            except Exception:
                del self.active_note_windows[note_id]

        top = tk.Toplevel(self)

        self.active_note_windows[note_id] = top
        top.protocol("WM_DELETE_WINDOW", lambda: (self.active_note_windows.pop(note_id, None), top.destroy()))

        top.title(f"Note viewer — {note['id']}")
        top.geometry("750x550")

        display_content = expand_shorthand(body_source) if self.expand_shorthand_var.get() else body_source
        disp_val = normalize_disposition(note.get("disposition"))

        top_bar = ttk.Frame(top, padding=8)
        top_bar.pack(side=tk.TOP, fill=tk.X)
        ttk.Label(top_bar, text=f"ID: {note['id']}", font=("Helvetica", 9, "bold")).pack(side=tk.LEFT)

        def open_edit_or_delete():
            self.active_note_windows.pop(note_id, None)
            top.destroy()
            self.open_note_editor(note, refresh_callback=refresh_callback)

        ttk.Button(top_bar, text="Edit or delete", command=open_edit_or_delete).pack(side=tk.RIGHT)

        prefix_header = (
            f"Date: {note['date']}\nTitle: {note.get('title', '(No title provided)')}\nTags: {', '.join(note.get('tags', []))}\n"
            + "=" * 60
            + "\n\n"
        )

        txt = tk.Text(top, wrap=tk.WORD, padx=10, pady=10)
        txt.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        txt.insert(tk.END, prefix_header)

        if disp_val:
            disp_box = self._render_disposition_row(txt, disp_val)
            if disp_box is not None:
                disp_box.pack_forget()
                txt.window_create(tk.END, window=disp_box, pady=2)
                txt.insert(tk.END, "\n\n")

        body_start_index = txt.index("end-1c")
        txt.insert(tk.END, display_content)

        settings = load_settings()
        LinkHelper.apply_links_to_text_widget(
            txt,
            display_content,
            clickable=bool(settings.get("links_clickable", True)),
            style_mode=settings.get("link_display_style", "bold"),
            link_color=settings.get("link_color", "#1a5fb4"),
            start_index=body_start_index,
            parent=top,
        )

        txt.config(state=tk.NORMAL)
        txt.bind("<Key>", lambda e: "break" if e.keysym not in ("Control_L", "Control_R", "c", "C", "x", "X", "z", "Z", "Insert") else None)

        attach_context_menu(txt)



        # display_content = expand_shorthand(body_source) if self.expand_shorthand_var.get() else body_source
        # disp_val = normalize_disposition(note.get("disposition"))
        # disp_line = f"[Disposition: {disp_val}]\n\n" if disp_val else ""
        #
        # top_bar = ttk.Frame(top, padding=8)
        # top_bar.pack(side=tk.TOP, fill=tk.X)
        # ttk.Label(top_bar, text=f"ID: {note['id']}", font=("Helvetica", 9, "bold")).pack(side=tk.LEFT)
        #
        # def open_edit_or_delete():
        #     self.active_note_windows.pop(note_id, None)
        #     top.destroy()
        #     self.open_note_editor(note, refresh_callback=refresh_callback)
        #
        # ttk.Button(top_bar, text="Edit or delete", command=open_edit_or_delete).pack(side=tk.RIGHT)
        #
        # prefix_header = (
        #     f"Date: {note['date']}\nTitle: {note.get('title', '(No title provided)')}\nTags: {', '.join(note.get('tags', []))}\n"
        #     + "=" * 60
        #     + "\n\n"
        # )
        #
        # txt = tk.Text(top, wrap=tk.WORD, padx=10, pady=10)
        # txt.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        # txt.insert(tk.END, prefix_header + disp_line + display_content)
        #
        # if disp_val:
        #     disp_start = f"1.0 + {len(prefix_header)} chars"
        #     disp_end = f"{disp_start} + {len(f'[Disposition: {disp_val}]')} chars"
        #     txt.tag_configure("viewer_disp_bold", font=("Helvetica", 9, "bold"))
        #     txt.tag_add("viewer_disp_bold", f"{disp_start} + 1 chars", f"{disp_start} + {1 + len('Disposition')} chars")
        #     txt.tag_add("notriage_disp_line", disp_start, disp_end)
        #
        # settings = load_settings()
        # body_start_index = f"1.0 + {len(prefix_header) + len(disp_line)} chars"
        # LinkHelper.apply_links_to_text_widget(
        #     txt,
        #     display_content,
        #     clickable=bool(settings.get("links_clickable", True)),
        #     style_mode=settings.get("link_display_style", "bold"),
        #     link_color=settings.get("link_color", "#1a5fb4"),
        #     start_index=body_start_index,
        #     parent=top,
        # )
        #
        # txt.config(state=tk.NORMAL)
        # txt.bind("<Key>", lambda e: "break" if e.keysym not in ("Control_L", "Control_R", "c", "C", "x", "X", "z", "Z", "Insert") else None)
        #
        # attach_context_menu(txt)

    def _render_disposition_row(self, parent_card, disposition_text):
        clean_disp = normalize_disposition(disposition_text)
        if not clean_disp:
            return None

        box_bg = "#f5f7fa"
        border_col = "#c5cedb"

        box = tk.Frame(
            parent_card,
            bg=box_bg,
            highlightbackground=border_col,
            highlightcolor=border_col,
            highlightthickness=1,
            bd=0,
            padx=6,
            pady=3,
        )
        box.pack(anchor=tk.W, pady=(2, 5))

        tk.Label(
            box,
            text="[",
            bg=box_bg,
            fg="#111111",
            font=("Helvetica", 9),
        ).pack(side=tk.LEFT)

        tk.Label(
            box,
            text="Disposition",
            bg=box_bg,
            fg="#111111",
            font=("Helvetica", 9, "bold"),
        ).pack(side=tk.LEFT)

        tk.Label(
            box,
            text=f": {clean_disp}]",
            bg=box_bg,
            fg="#111111",
            font=("Helvetica", 9),
        ).pack(side=tk.LEFT)

        return box


    # def _render_disposition_row(self, parent_card, disposition_text):
    #     clean_disp = normalize_disposition(disposition_text)
    #     if not clean_disp:
    #         return None
    #
    #     row = tk.Frame(parent_card, bg="#ffffff")
    #     row.pack(anchor=tk.W, fill=tk.X, pady=(0, 4))
    #
    #     tk.Label(
    #         row,
    #         text="[",
    #         bg="#ffffff",
    #         fg="#111111",
    #         font=("Helvetica", 9),
    #     ).pack(side=tk.LEFT)
    #
    #     tk.Label(
    #         row,
    #         text="Disposition",
    #         bg="#ffffff",
    #         fg="#111111",
    #         font=("Helvetica", 9, "bold"),
    #     ).pack(side=tk.LEFT)
    #
    #     tk.Label(
    #         row,
    #         text=f": {clean_disp}]",
    #         bg="#ffffff",
    #         fg="#111111",
    #         font=("Helvetica", 9),
    #     ).pack(side=tk.LEFT)
    #
    #     return row

    def _confirm_tag_navigation_if_editing(self):
        if not callable(self._add_note_leave_guard):
            return True

        proceed = {"ok": False}
        dlg = tk.Toplevel(self)
        dlg.title("Unsaved edit")
        dlg.transient(self)
        dlg.grab_set()
        dlg.resizable(False, False)

        frame = ttk.Frame(dlg, padding=16)
        frame.pack(fill=tk.BOTH, expand=True)

        msg = "Suggestion: Save or cancel the current edit before clicking through to a tag. You'll lose data if you proceed."
        ttk.Label(frame, text=msg, wraplength=380, justify=tk.LEFT).pack(anchor=tk.W, pady=(0, 14))

        btn_row = ttk.Frame(frame)
        btn_row.pack(fill=tk.X)

        def choose_ok(event=None):
            proceed["ok"] = False
            dlg.destroy()

        def choose_proceed():
            proceed["ok"] = True
            dlg.destroy()

        ttk.Button(btn_row, text="Understood; proceed anyway", command=choose_proceed).pack(side=tk.RIGHT, padx=(8, 0))
        ok_btn = ttk.Button(btn_row, text="OK", command=choose_ok)
        ok_btn.pack(side=tk.RIGHT)
        ok_btn.focus_set()

        dlg.bind("<Return>", choose_ok)
        dlg.bind("<Escape>", choose_ok)
        dlg.protocol("WM_DELETE_WINDOW", choose_ok)

        dlg.update_idletasks()
        px = self.winfo_rootx() + max(20, (self.winfo_width() - dlg.winfo_reqwidth()) // 2)
        py = self.winfo_rooty() + max(20, (self.winfo_height() - dlg.winfo_reqheight()) // 2)
        dlg.geometry(f"+{px}+{py}")
        self.wait_window(dlg)
        return proceed["ok"]

    def _handle_note_tag_click(self, tag_name):
        if not self._confirm_tag_navigation_if_editing():
            return
        self._add_note_leave_guard = None
        self._current_add_content_text = None
        self.filter_notes_by_tag(tag_name)

    def _render_clickable_note_tags(self, parent_card, note, flag_cfg=None):
        cfg = flag_cfg if isinstance(flag_cfg, dict) else FlagHelper.load_config()
        meta_row = tk.Frame(parent_card, bg="#ffffff")
        meta_row.pack(fill=tk.X, pady=(0, 6))

        prefix_lbl = tk.Label(
            meta_row,
            text="Tags:",
            bg="#ffffff",
            fg="#555555",
            font=("Helvetica", 8, "italic"),
        )
        prefix_lbl.pack(side=tk.LEFT, anchor=tk.N)

        tags_wrap_frame = tk.Frame(meta_row, bg="#ffffff")
        tags_wrap_frame.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))

        tags_list = [
            t for t in note.get("tags", [])
            if not TagHelper.is_padded_id_token(t) and not FlagHelper.is_valid_flag_tag(t, cfg=cfg)
        ]
        tag_widgets = []

        normal_font = ("Helvetica", 8, "underline")
        hover_font = ("Helvetica", 8, "bold", "underline")
        normal_fg = "#1a5fb4"
        hover_fg = "#0b3d91"

        for tag_text in tags_list:
            lbl = tk.Label(
                tags_wrap_frame,
                text=str(tag_text),
                bg="#ffffff",
                fg=normal_fg,
                font=normal_font,
                cursor="hand2",
                padx=2,
                pady=0,
            )

            def on_enter(event, w=lbl):
                w.config(fg=hover_fg, font=hover_font)

            def on_leave(event, w=lbl):
                w.config(fg=normal_fg, font=normal_font)

            def on_click(event, t=str(tag_text)):
                self._handle_note_tag_click(t)

            lbl.bind("<Enter>", on_enter)
            lbl.bind("<Leave>", on_leave)
            lbl.bind("<Button-1>", on_click)
            tag_widgets.append(lbl)

        layout_state = {"last_width": -1}

        def layout_tags(event=None):
            if not tags_wrap_frame.winfo_exists():
                return
            avail_width = tags_wrap_frame.winfo_width()
            if avail_width <= 1:
                avail_width = parent_card.winfo_width() - 80
            if avail_width <= 20:
                return
            if abs(avail_width - layout_state["last_width"]) < 6 and layout_state["last_width"] > 0:
                return
            layout_state["last_width"] = avail_width

            tags_wrap_frame.update_idletasks()
            gap_x = 6
            gap_y = 2
            cur_x = 0
            cur_y = 0
            row_h = 0

            for w in tag_widgets:
                w_req = w.winfo_reqwidth()
                h_req = w.winfo_reqheight()
                if cur_x > 0 and (cur_x + w_req) > avail_width:
                    cur_x = 0
                    cur_y += row_h + gap_y
                    row_h = 0
                w.place(x=cur_x, y=cur_y)
                cur_x += w_req + gap_x
                if h_req > row_h:
                    row_h = h_req

            total_h = max(row_h + cur_y + gap_y, 16)
            tags_wrap_frame.config(height=total_h)

        tags_wrap_frame.bind("<Configure>", layout_tags)
        tags_wrap_frame.after_idle(layout_tags)

    def _forward_wheel_to_ancestor_canvas(self, widget, event):
        cur = widget.master
        while cur is not None:
            if isinstance(cur, tk.Canvas):
                if getattr(event, "num", None) == 4:
                    cur.yview_scroll(-3, "units")
                    return "break"
                if getattr(event, "num", None) == 5:
                    cur.yview_scroll(3, "units")
                    return "break"
                if getattr(event, "delta", 0):
                    steps = int(-1 * (event.delta / 120)) or (-1 if event.delta > 0 else 1)
                    cur.yview_scroll(steps, "units")
                    return "break"
            cur = cur.master
        return None

    def render_note_card(self, parent_frame, note, refresh_callback=None):
        card = ttk.Frame(parent_frame, style="Card.TFrame", padding=12)
        card.pack(fill=tk.X, pady=6, padx=4)

        flag_cfg = FlagHelper.load_config()
        if flag_cfg.get("enabled", True) and flag_cfg.get("placement") == "above_header":
            above_row = FlagHelper.render_note_flag_row(card, note, cfg=flag_cfg)
            if above_row is not None:
                above_row.pack(anchor=tk.W, pady=(0, 4))

        is_protected = self.private_helper.has_protected_tag(note)
        header_str = f"[{note['date']}]  {note.get('title', '(No title provided)')}"
        ttk.Label(card, text=header_str, style="CardHeader.TLabel").pack(anchor=tk.W, pady=(0, 2))

        self._render_clickable_note_tags(card, note, flag_cfg=flag_cfg)
        self._render_disposition_row(card, note.get("disposition"))

        if is_protected and not self.private_helper.is_unlocked():
            raw_body = LOCKED_CONTENT_PLACEHOLDER
        elif is_protected and self.private_helper.is_unlocked():
            revealed = self.private_helper.reveal_note_content(note, parent=self)
            raw_body = revealed if revealed is not None else LOCKED_CONTENT_PLACEHOLDER
        else:
            raw_body = note["content"]

        display_content = expand_shorthand(raw_body) if self.expand_shorthand_var.get() else raw_body
        expanded_state = {"expanded": False}
        long_note_state = {"is_long": False}
        total_lines_state = {"count": 1}
        expand_btn_ref = {"btn": None}

        try:
            max_expand_lines = int(load_settings().get("inline_expand_lines", 25))
            if max_expand_lines < 0:
                max_expand_lines = 25
        except Exception:
            max_expand_lines = 25

        body_text = tk.Text(
            card,
            wrap=tk.WORD,
            bg="#ffffff",
            fg="#111111",
            font=("Helvetica", 9),
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            padx=0,
            pady=0,
            height=1,
            undo=False,
        )
        body_text.pack(anchor=tk.W, fill=tk.X, expand=True, pady=(2, 8))

        for seq in ("<Button-4>", "<Button-5>", "<MouseWheel>"):
            body_text.bind(seq, lambda e, w=body_text: self._forward_wheel_to_ancestor_canvas(w, e))

        def count_visual_lines(text_str):
            if not text_str:
                return 1
            if not body_text.winfo_exists():
                return max(1, len(text_str.splitlines()))
            body_text.update_idletasks()
            try:
                raw_counts = body_text.count("1.0", "end-1c", "displaylines")
            except Exception:
                raw_counts = None
            if raw_counts and len(raw_counts) > 0 and raw_counts[0] is not None:
                return max(1, int(raw_counts[0]))
            return max(1, len(text_str.splitlines()))

        def truncate_to_display_lines(text_str, max_vis_lines):
            lo, hi = 0, len(text_str)
            best = 0
            while lo <= hi:
                mid = (lo + hi) // 2
                candidate = text_str[:mid]
                body_text.delete("1.0", tk.END)
                body_text.insert("1.0", candidate)
                if count_visual_lines(candidate) <= max_vis_lines:
                    best = mid
                    lo = mid + 1
                else:
                    hi = mid - 1
            trimmed = text_str[:best].rstrip()
            base_part = trimmed if trimmed else text_str[:best]
            if not base_part.endswith("..."):
                return f"{base_part} ..."
            return base_part

        def refresh_card_body_content():
            if not body_text.winfo_exists():
                return
            current_settings = load_settings()
            try:
                cur_max_expand = int(current_settings.get("inline_expand_lines", 25))
                if cur_max_expand < 0:
                    cur_max_expand = 25
            except Exception:
                cur_max_expand = max_expand_lines

            body_text.config(state=tk.NORMAL)
            body_text.delete("1.0", tk.END)
            body_text.insert("1.0", display_content)
            LinkHelper.apply_links_to_text_widget(
                body_text,
                display_content,
                clickable=bool(current_settings.get("links_clickable", True)),
                style_mode=current_settings.get("link_display_style", "bold"),
                link_color=current_settings.get("link_color", "#1a5fb4"),
                start_index="1.0",
                parent=self,
            )

            total_visual_lines = count_visual_lines(display_content)
            total_lines_state["count"] = total_visual_lines
            is_long = total_visual_lines > 10
            long_note_state["is_long"] = is_long

            if not is_long:
                final_str = display_content
            elif not expanded_state["expanded"]:
                clipped = truncate_to_display_lines(display_content, 10)
                final_str = f"{clipped}\n[... truncated (exceeds 10 lines) ...]"
            else:
                if cur_max_expand > 0 and total_visual_lines > cur_max_expand:
                    clipped = truncate_to_display_lines(display_content, cur_max_expand)
                    final_str = f"{clipped}\n[... inline limit reached ({cur_max_expand} lines); use Pop out for full note ...]"
                else:
                    final_str = display_content

            body_text.delete("1.0", tk.END)
            body_text.insert("1.0", final_str)

            LinkHelper.apply_links_to_text_widget(
                body_text,
                final_str,
                clickable=bool(current_settings.get("links_clickable", True)),
                style_mode=current_settings.get("link_display_style", "bold"),
                link_color=current_settings.get("link_color", "#1a5fb4"),
                start_index="1.0",
                parent=self,
            )
            body_text.bind("<Key>", lambda e: "break" if e.keysym not in ("Control_L", "Control_R", "c", "C", "Insert") else None)
            attach_context_menu(body_text)

            measured_lines = count_visual_lines(final_str)
            line_count = measured_lines + (0 if is_long else 1)
            body_text.config(height=line_count)

            btn_w = expand_btn_ref["btn"]
            if btn_w is not None and btn_w.winfo_exists():
                if is_long:
                    if not btn_w.winfo_manager():
                        btn_w.pack(side=tk.LEFT, padx=(0, 5))
                    approx_str = format_approx_line_count(total_lines_state["count"])
                    btn_w.config(
                        text="Collapse" if expanded_state["expanded"] else f"Expand here ({approx_str} total lines)"
                    )
                elif btn_w.winfo_manager():
                    btn_w.pack_forget()

        refresh_card_body_content()

        if flag_cfg.get("enabled", True) and flag_cfg.get("placement", "above_buttons") != "above_header":
            below_row = FlagHelper.render_note_flag_row(card, note, cfg=flag_cfg)
            if below_row is not None:
                below_row.pack(anchor=tk.W, padx=4, pady=(2, 2))

        btn_frame = ttk.Frame(card, style="Card.TFrame")
        btn_frame.pack(anchor=tk.W, fill=tk.X, padx=4, pady=(6, 4))

        tk.Button(btn_frame, text="Pop out", font=("Helvetica", 9), padx=8, pady=2, command=lambda: self.open_full_viewer(note, refresh_callback)).pack(side=tk.LEFT, padx=(0, 5))

        def toggle_expand_here():
            if not expanded_state["expanded"] and is_protected:
                revealed = self.private_helper.reveal_note_content(
                    note,
                    parent=self,
                    reason_text="Enter your password or PIN to expand this private/hush note.",
                )
                if revealed is None:
                    return
            expanded_state["expanded"] = not expanded_state["expanded"]
            if expanded_state["expanded"]:
                RecentHelper.record_viewed(self, note)
            refresh_card_body_content()
            card.update_idletasks()

        initial_approx = format_approx_line_count(total_lines_state["count"])
        expand_btn = tk.Button(
            btn_frame,
            text=f"Expand here ({initial_approx} total lines)",
            font=("Helvetica", 9),
            padx=8,
            pady=2,
            command=toggle_expand_here,
        )
        expand_btn_ref["btn"] = expand_btn
        if long_note_state["is_long"]:
            expand_btn.pack(side=tk.LEFT, padx=(0, 5))

        tk.Button(
            btn_frame,
            text="Edit or delete",
            font=("Helvetica", 9),
            padx=8,
            pady=2,
            command=lambda: self.open_note_editor(note, refresh_callback=refresh_callback),
        ).pack(side=tk.LEFT)

        ttk.Label(card, text=f"ID: {note['id']}", style="CardMeta.TLabel").pack(anchor=tk.W, padx=4, pady=(4, 6))

    def show_search_page(self):
        SearchHelper.show_search_page(self)

    def show_recent_page(self):
        RecentHelper.show_recent_page(self)

    def show_add_page(self):
        if callable(self._add_note_leave_guard):
            if not self._add_note_leave_guard():
                return

        self.clear_content()
        ttk.Label(self.content_frame, text="Add a note", font=("Helvetica", 12, "bold")).pack(anchor=tk.W, pady=(0, 6))

        form_frame = ttk.Frame(self.content_frame)
        form_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        today_str = datetime.date.today().strftime("%Y-%m-%d")
        selectable_cats = FlagHelper.get_selectable_categories()
        unset_label = UNSET_CATEGORY_LABEL
        cat_label_to_slug = {unset_label: DEFAULT_CATEGORY_SLUG}
        cat_labels = [unset_label]
        for c_item in selectable_cats:
            lbl = c_item["label"]
            cat_label_to_slug[lbl] = c_item["slug"]
            cat_labels.append(lbl)

        label_pad_x = (0, 10)

        ttk.Label(form_frame, text="Date").grid(row=0, column=0, sticky=tk.W, padx=label_pad_x, pady=2)
        date_entry = ttk.Entry(form_frame)
        date_entry.insert(0, today_str)
        date_entry.grid(row=0, column=1, sticky=tk.EW, pady=2)

        ttk.Label(form_frame, text="Tags").grid(row=1, column=0, sticky=tk.W, padx=label_pad_x, pady=2)
        tags_entry = ttk.Entry(form_frame)
        tags_entry.insert(0, "sort")
        tags_entry.grid(row=1, column=1, sticky=tk.EW, pady=2)

        ttk.Label(form_frame, text="Category").grid(row=2, column=0, sticky=tk.W, padx=label_pad_x, pady=2)
        category_var = tk.StringVar(value=unset_label)
        category_combo = ttk.Combobox(
            form_frame,
            textvariable=category_var,
            values=cat_labels,
            state="readonly",
            height=len(cat_labels),
        )
        category_combo.grid(row=2, column=1, sticky=tk.EW, pady=2)

        ttk.Label(form_frame, text="Title").grid(row=3, column=0, sticky=tk.W, padx=label_pad_x, pady=2)
        title_entry = ttk.Entry(form_frame)
        title_entry.grid(row=3, column=1, sticky=tk.EW, pady=2)

        ttk.Label(form_frame, text="Note").grid(row=4, column=0, sticky=tk.NW, padx=label_pad_x, pady=2)
        content_text = tk.Text(form_frame, wrap=tk.WORD, height=14, undo=True)
        self._current_add_content_text = content_text

        content_text.grid(row=4, column=1, sticky=tk.NSEW, pady=2)
        form_frame.columnconfigure(1, weight=1)

        attach_context_menu(date_entry)
        attach_context_menu(tags_entry)
        attach_context_menu(title_entry)
        attach_context_menu(content_text)

        has_unsaved_changes = {"modified": False}
        autosave_var = tk.BooleanVar(value=True)
        autosave_timer_id = {"id": None}
        toast_timer_id = {"id": None}
        toast_win_ref = {"win": None}
        draft_note_id = {"id": None}
        draft_category_slug = {"slug": None}
        page_active = {"active": True}

        status_label = ttk.Label(form_frame, text="", font=("Helvetica", 9, "italic"), foreground="#555555")
        status_label.grid(row=5, column=1, sticky=tk.W, pady=(4, 0))

        def format_saved_message(raw_title_str):
            cleaned = (raw_title_str or "").strip()
            if not cleaned or cleaned == "(No title provided)":
                return "Untitled note saved"
            return f'Note "{cleaned}" saved'

        def show_momentary_toast(message_text):
            if not page_active["active"] or not self.winfo_exists():
                return
            if toast_timer_id["id"] is not None:
                try:
                    self.after_cancel(toast_timer_id["id"])
                except Exception:
                    pass
                toast_timer_id["id"] = None

            if toast_win_ref["win"] is not None:
                try:
                    toast_win_ref["win"].destroy()
                except Exception:
                    pass
                toast_win_ref["win"] = None

            try:
                toast = tk.Toplevel(self)
                toast.overrideredirect(True)
                lbl = tk.Label(
                    toast,
                    text=message_text,
                    bg="#222222",
                    fg="#ffffff",
                    font=("Helvetica", 9),
                    padx=12,
                    pady=6,
                )
                lbl.pack()
                toast.update_idletasks()

                self.update_idletasks()
                tx = self.winfo_rootx() + max(10, self.winfo_width() - toast.winfo_reqwidth() - 20)
                ty = self.winfo_rooty() + max(10, self.winfo_height() - toast.winfo_reqheight() - 55)
                toast.geometry(f"+{tx}+{ty}")
                toast_win_ref["win"] = toast

                def close_toast():
                    toast_timer_id["id"] = None
                    if toast_win_ref["win"] is not None:
                        try:
                            toast_win_ref["win"].destroy()
                        except Exception:
                            pass
                        toast_win_ref["win"] = None

                toast_timer_id["id"] = self.after(1000, close_toast)
            except Exception:
                pass

        def mark_modified(event=None):
            has_unsaved_changes["modified"] = True

        date_entry.bind("<Key>", mark_modified)
        tags_entry.bind("<Key>", mark_modified)
        category_combo.bind("<<ComboboxSelected>>", mark_modified)
        title_entry.bind("<Key>", mark_modified)
        content_text.bind("<Key>", mark_modified)

        def has_draft_activity():
            c_val = content_text.get("1.0", tk.END).strip()
            t_val = title_entry.get().strip()
            g_val = tags_entry.get().strip()
            d_val = date_entry.get().strip()
            cat_slug = cat_label_to_slug.get(category_var.get(), DEFAULT_CATEGORY_SLUG)
            non_default_meta = (
                bool(t_val)
                or (g_val and g_val != "sort")
                or (d_val and d_val != today_str)
                or (cat_slug != DEFAULT_CATEGORY_SLUG)
            )
            return bool(c_val) or (has_unsaved_changes["modified"] and (bool(c_val) or non_default_meta))

        def stop_add_timers(destroy_toast=True):
            if autosave_timer_id["id"] is not None:
                try:
                    self.after_cancel(autosave_timer_id["id"])
                except Exception:
                    pass
                autosave_timer_id["id"] = None
            if destroy_toast:
                if toast_timer_id["id"] is not None:
                    try:
                        self.after_cancel(toast_timer_id["id"])
                    except Exception:
                        pass
                    toast_timer_id["id"] = None
                if toast_win_ref["win"] is not None:
                    try:
                        toast_win_ref["win"].destroy()
                    except Exception:
                        pass
                    toast_win_ref["win"] = None

        def save_new_note(silent_empty=False, navigate_after=True, is_autosave=False):
            date_val = date_entry.get().strip() or today_str
            tags_val = tags_entry.get().strip()
            cat_slug = cat_label_to_slug.get(category_var.get(), DEFAULT_CATEGORY_SLUG)
            title_val = title_entry.get().strip()
            content_val = content_text.get("1.0", tk.END).strip()

            if not content_val:
                if not silent_empty:
                    messagebox.showwarning("Validation error", "Note content cannot be empty.")
                return False

            raw_tags_list = [t.strip().lower() for t in tags_val.replace(",", " ").split() if t.strip()]
            if not raw_tags_list:
                raw_tags_list = ["sort"]
            tags_list = TagHelper.expand_auto_tags(raw_tags_list)

            if self.private_helper.has_protected_tag(tags_list):
                if is_autosave and not self.private_helper.is_unlocked():
                    return False
                if not self.private_helper.ensure_unlocked(
                    parent=self,
                    reason_text="Enter your password or PIN to tag a note as 'private' or 'hush'.",
                ):
                    return False

            existing_idx = (
                next(
                    (i for i, n in enumerate(self.notes_data) if isinstance(n, dict) and n.get("id") == draft_note_id["id"]),
                    None,
                )
                if draft_note_id["id"] is not None
                else None
            )
            created_ts = (
                self.notes_data[existing_idx].get("created_at")
                if existing_idx is not None and self.notes_data[existing_idx].get("created_at")
                else _format_ordinal_unix_stamp(datetime.datetime.now().isoformat())
            )
            if draft_note_id["id"] is None or draft_category_slug["slug"] != cat_slug:
                draft_note_id["id"] = generate_note_id(
                    content=content_val,
                    date_str=date_val,
                    tags=tags_list,
                    created_at_str=created_ts,
                    existing_ids={n.get("id") for n in self.notes_data if isinstance(n, dict)},
                    parent=self,
                    interactive=False,
                    category=cat_slug,
                )
            prev_cat_slug = draft_category_slug["slug"]
            draft_category_slug["slug"] = cat_slug

            note_record = {
                "title": title_val,
                "date": date_val,
                "created_at": created_ts,
                "category": cat_slug,
                "tags": tags_list,
                "content": content_val,
                "id": draft_note_id["id"],
            }
            if self.private_helper.has_protected_tag(tags_list):
                note_record["_plain_content"] = content_val

            if existing_idx is not None:
                self.notes_data[existing_idx] = note_record
                if prev_cat_slug and prev_cat_slug != cat_slug:
                    FlagHelper.increment_category_count(prev_cat_slug, delta=-1)
                    FlagHelper.increment_category_count(cat_slug, delta=1)
            else:
                self.notes_data.insert(0, note_record)
                FlagHelper.increment_category_count(cat_slug, delta=1)

            self.save_data()
            self._refresh_header_status()
            has_unsaved_changes["modified"] = False

            saved_msg = format_saved_message(title_val)
            if status_label.winfo_exists():
                status_label.config(text=saved_msg)
            if not is_autosave:
                show_momentary_toast(saved_msg)

            if navigate_after:
                page_active["active"] = False
                self._add_note_leave_guard = None
                self._current_add_content_text = None
                stop_add_timers(destroy_toast=False)
                self.show_recent_page()
            return True

        def ask_save_in_progress():
            choice = {"val": "keep"}
            dlg = tk.Toplevel(self)
            dlg.title("Save the note in progress?")
            dlg.transient(self)
            dlg.grab_set()
            dlg.resizable(False, False)

            body = ttk.Frame(dlg, padding=16)
            body.pack(fill=tk.BOTH, expand=True)
            ttk.Label(body, text="Save the note in progress?", font=("Helvetica", 11, "bold")).pack(anchor=tk.W, pady=(0, 12))

            btn_row = ttk.Frame(body)
            btn_row.pack(fill=tk.X)

            def choose_yes():
                choice["val"] = "yes"
                dlg.destroy()

            def choose_no():
                choice["val"] = "no"
                dlg.destroy()

            def choose_keep():
                choice["val"] = "keep"
                dlg.destroy()

            ttk.Button(btn_row, text="Oops! Keep editing this note.", command=choose_keep).pack(side=tk.RIGHT, padx=(6, 0))
            ttk.Button(btn_row, text="No -- close without saving", command=choose_no).pack(side=tk.RIGHT, padx=(6, 0))
            ttk.Button(btn_row, text="Yes, save", command=choose_yes).pack(side=tk.RIGHT)

            dlg.protocol("WM_DELETE_WINDOW", choose_keep)
            dlg.update_idletasks()
            px = self.winfo_rootx() + max(20, (self.winfo_width() - dlg.winfo_reqwidth()) // 2)
            py = self.winfo_rooty() + max(20, (self.winfo_height() - dlg.winfo_reqheight()) // 2)
            dlg.geometry(f"+{px}+{py}")
            self.wait_window(dlg)
            return choice["val"]

        def on_leave_add_page():
            if not page_active["active"]:
                return True
            if has_unsaved_changes["modified"] and has_draft_activity():
                decision = ask_save_in_progress()
                if decision == "yes":
                    if not content_text.get("1.0", tk.END).strip():
                        messagebox.showwarning("Validation error", "Note content cannot be empty.")
                        return False
                    if not save_new_note(silent_empty=False, navigate_after=False, is_autosave=False):
                        return False
                    page_active["active"] = False
                    self._add_note_leave_guard = None
                    self._current_add_content_text = None
                    stop_add_timers(destroy_toast=True)
                    return True
                elif decision == "no":
                    page_active["active"] = False
                    self._add_note_leave_guard = None
                    self._current_add_content_text = None
                    stop_add_timers(destroy_toast=True)
                    return True
                else:
                    return False

            page_active["active"] = False
            self._add_note_leave_guard = None
            self._current_add_content_text = None
            stop_add_timers(destroy_toast=True)
            return True

        self._add_note_leave_guard = on_leave_add_page

        def autosave_tick():
            autosave_timer_id["id"] = None
            if not page_active["active"] or not self.winfo_exists():
                return
            if autosave_var.get() and has_unsaved_changes["modified"]:
                save_new_note(silent_empty=True, navigate_after=False, is_autosave=True)
            if autosave_var.get() and page_active["active"] and self.winfo_exists():
                autosave_timer_id["id"] = self.after(AUTOSAVE_INTERVAL_MS, autosave_tick)

        def on_autosave_toggle():
            if autosave_timer_id["id"] is not None:
                try:
                    self.after_cancel(autosave_timer_id["id"])
                except Exception:
                    pass
                autosave_timer_id["id"] = None
            if autosave_var.get() and page_active["active"]:
                autosave_timer_id["id"] = self.after(AUTOSAVE_INTERVAL_MS, autosave_tick)

        form_frame.rowconfigure(4, weight=1)

        btn_frame = ttk.Frame(form_frame)
        btn_frame.grid(row=5, column=1, sticky=tk.E, pady=(10, 0))

        ttk.Checkbutton(
            btn_frame,
            text="Autosave",
            variable=autosave_var,
            command=on_autosave_toggle,
        ).pack(side=tk.LEFT, padx=(0, 10))

        save_btn = ttk.Button(
            btn_frame,
            text="Save note",
            command=lambda: save_new_note(silent_empty=False, navigate_after=True, is_autosave=False),
        )
        save_btn.pack(side=tk.RIGHT)

        autosave_timer_id["id"] = self.after(AUTOSAVE_INTERVAL_MS, autosave_tick)

    def show_ingest_page(self):
        self.clear_content()
        ttk.Label(self.content_frame, text="Ingest file", font=("Helvetica", 12, "bold")).pack(anchor=tk.W, pady=(0, 6))
        ttk.Label(self.content_frame, text="Select a plain-text or markdown file containing notes separated by '$$$' or '///'.", wraplength=500).pack(anchor=tk.W, pady=(0, 10))
        status_lbl = ttk.Label(self.content_frame, text="", font=("Helvetica", 10, "italic"))

        def select_and_ingest():
            file_path = filedialog.askopenfilename(title="Select note source file", filetypes=[("Text files", "*.txt"), ("Markdown files", "*.md"), ("All files", "*.*")])
            if file_path:
                count, msg = ingest_file(file_path, app_instance=self)
                self._refresh_header_status()
                status_lbl.config(text=msg)
                if count > 0:
                    messagebox.showinfo("Ingestion complete", msg)

        ttk.Button(self.content_frame, text="Browse & ingest file", command=select_and_ingest).pack(anchor=tk.W, pady=5)
        status_lbl.pack(anchor=tk.W, pady=10)

    def show_tags_page(self):
        self.clear_content()
        self.load_data()
        flag_cfg = FlagHelper.load_config()
        tag_colors = flag_cfg.get("tag_colors", {})
        flags_enabled = bool(flag_cfg.get("enabled", True))

        ttk.Label(self.content_frame, text="Browse tags", font=("Helvetica", 12, "bold")).pack(anchor=tk.W, pady=(0, 6))

        tag_counts = {}
        for note in self.notes_data:
            for tag in note.get("tags", []):
                if not TagHelper.is_padded_id_token(tag) and not FlagHelper.is_valid_flag_tag(tag, cfg=flag_cfg):
                    tag_counts[tag] = tag_counts.get(tag, 0) + 1

        ttk.Label(
            self.content_frame,
            text=f"{len(tag_counts)} active tags",
            font=("Helvetica", 9, "italic"),
            foreground="#555555",
        ).pack(anchor=tk.W, pady=(0, 6))

        if not tag_counts:
            ttk.Label(self.content_frame, text="No tags found in storage.").pack(anchor=tk.W)
            return

        sort_bar = ttk.Frame(self.content_frame)
        sort_bar.pack(anchor=tk.W, fill=tk.X, pady=(0, 6))

        sort_mode_var = tk.StringVar(value="Frequency")
        random_order_ref = {"items": []}
        current_cols_ref = {"cols": 3}
        sort_buttons = {}

        def update_sort_button_styles():
            cur_mode = sort_mode_var.get()
            for mode_key, btn in sort_buttons.items():
                if mode_key == cur_mode:
                    btn.config(relief=tk.SUNKEN, bg="#d9e8f5", font=("Helvetica", 9, "bold"))
                else:
                    btn.config(relief=tk.RAISED, bg="#f0f0f0", font=("Helvetica", 9))

        def build_sorted_tag_items():
            mode = sort_mode_var.get()
            if mode == "Alphabetical":
                return sorted(tag_counts.items(), key=lambda x: x[0].lower())
            if mode == "Recency":
                dated_notes = []
                undated_notes = []
                for note in self.notes_data:
                    d_str = note.get("date", "")
                    if d_str and d_str != "YYYY-MM-DD" and not d_str.startswith("YYYY"):
                        dated_notes.append(note)
                    else:
                        undated_notes.append(note)
                dated_notes.sort(key=lambda x: (x.get("date", ""), x.get("created_at", "")), reverse=True)
                undated_notes.sort(key=lambda x: x.get("created_at", ""), reverse=True)
                ordered_notes = dated_notes + undated_notes

                seen_tags = []
                seen_set = set()
                for note in ordered_notes:
                    for t in note.get("tags", []):
                        if t in tag_counts and t not in seen_set:
                            seen_set.add(t)
                            seen_tags.append((t, tag_counts[t]))
                for t, cnt in sorted(tag_counts.items(), key=lambda x: x[0].lower()):
                    if t not in seen_set:
                        seen_tags.append((t, cnt))
                return seen_tags
            if mode == "Random":
                if not random_order_ref["items"]:
                    items = list(tag_counts.items())
                    random.shuffle(items)
                    random_order_ref["items"] = items
                return list(random_order_ref["items"])
            return sorted(tag_counts.items(), key=lambda x: (-x[1], x[0].lower()))

        scroll_frame = self.create_scrollable_card_container()

        grid_container = ttk.Frame(scroll_frame)
        grid_container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        def compute_column_count(available_width):
            min_col_width = 140
            if available_width <= 0:
                return 3
            return max(1, available_width // min_col_width)

        def render_tag_grid(force=False):
            cols = compute_column_count(grid_container.winfo_width())
            if not force and cols == current_cols_ref["cols"] and grid_container.winfo_children():
                return
            current_cols_ref["cols"] = cols

            for widget in grid_container.winfo_children():
                widget.destroy()

            for c in range(max(cols, 12)):
                grid_container.columnconfigure(c, weight=0)

            sorted_items = build_sorted_tag_items()
            for index, (tag, count) in enumerate(sorted_items):
                row_num = index // cols
                col_num = index % cols

                cell = ttk.Frame(grid_container)
                cell.grid(row=row_num, column=col_num, padx=4, pady=4, sticky="ew")

                assigned_col = tag_colors.get(str(tag).lower()) if flags_enabled else None
                sw = FlagHelper.create_swatch_canvas(
                    cell,
                    color_name=assigned_col,
                    size_str=flag_cfg.get("size", "10x10"),
                    cfg=flag_cfg,
                    bg="#f0f0f0",
                )
                sw.pack(side=tk.LEFT, padx=(0, 4))

                btn = ttk.Button(cell, text=f"{tag} ({count})", command=lambda t=tag: self.filter_notes_by_tag(t))
                btn.pack(side=tk.LEFT, fill=tk.X, expand=True)

            for c in range(cols):
                grid_container.columnconfigure(c, weight=1)

        def select_sort_mode(mode_key):
            sort_mode_var.set(mode_key)
            if mode_key == "Random":
                items = list(tag_counts.items())
                random.shuffle(items)
                random_order_ref["items"] = items
            update_sort_button_styles()
            render_tag_grid(force=True)

        button_specs = [
            ("Frequency", "By frequency"),
            ("Recency", "By recency"),
            ("Alphabetical", "Alphabetically"),
            ("Random", "Random!"),
        ]
        for mode_key, btn_label in button_specs:
            btn = tk.Button(
                sort_bar,
                text=btn_label,
                padx=10,
                pady=2,
                command=lambda m=mode_key: select_sort_mode(m),
            )
            btn.pack(side=tk.LEFT, padx=(0, 6))
            sort_buttons[mode_key] = btn

        update_sort_button_styles()
        grid_container.bind("<Configure>", lambda e: render_tag_grid(force=False))

        render_tag_grid(force=True)

    def filter_notes_by_tag(self, target_tag):
        self.clear_content()

        header_row = ttk.Frame(self.content_frame)
        header_row.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(
            header_row,
            text=f"Notes tagged '{target_tag}':",
            font=("Helvetica", 12, "bold"),
        ).pack(side=tk.LEFT, anchor=tk.W)

        assign_btn = tk.Button(
            header_row,
            text="Assign color flag",
            font=("Helvetica", 8),
            padx=6,
            pady=1,
            command=lambda: FlagHelper.open_assign_flag_dialog(
                self,
                target_tag,
                on_saved=lambda: self.filter_notes_by_tag(target_tag),
            ),
        )
        assign_btn.pack(side=tk.RIGHT, anchor=tk.E)

        matching_notes = [] if TagHelper.is_padded_id_token(target_tag) else [n for n in self.notes_data if target_tag in n.get("tags", [])]
        if not matching_notes:
            ttk.Label(self.content_frame, text="No notes found with this tag.").pack(anchor=tk.W)
            return

        def do_export_tag():
            exportable_notes, ok = self._get_exportable_notes(matching_notes)
            if not ok:
                return
            counter_str = get_next_counter()
            success, msg = ExportHelper.export_notes(exportable_notes, "tag", target_tag, counter_str)
            if success:
                messagebox.showinfo("Export successful", msg)
            else:
                messagebox.showerror("Export failed", msg)

        bottom_bar = ttk.Frame(self.content_frame)
        bottom_bar.pack(side=tk.BOTTOM, fill=tk.X, pady=(8, 0))
        ttk.Button(bottom_bar, text="Export", command=do_export_tag).pack(side=tk.LEFT, anchor=tk.W)

        scroll_frame = self.create_scrollable_card_container()

        for note in matching_notes:
            self.render_note_card(scroll_frame, note, refresh_callback=lambda: self.filter_notes_by_tag(target_tag))

    def show_random_note(self):
        self.clear_content()
        self.load_data()
        ttk.Label(self.content_frame, text="Random note", font=("Helvetica", 12, "bold")).pack(anchor=tk.W, pady=(0, 6))
        if not self.notes_data:
            ttk.Label(self.content_frame, text="Storage pool is currently empty.").pack(anchor=tk.W)
            return
        scroll_frame = self.create_scrollable_card_container()
        self.render_note_card(scroll_frame, random.choice(self.notes_data), refresh_callback=self.show_random_note)

    def show_help_page(self):
        InfoHelper.show_help_page(self)

    def show_prefs_page(self):
        self.clear_content()
        settings = load_settings()
        flag_cfg = FlagHelper.load_config()

        scroll_container = self.create_scrollable_card_container()
        prefs_frame = ttk.Frame(scroll_container)
        prefs_frame.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        ttk.Label(prefs_frame, text="Admin options", font=("Helvetica", 12, "bold")).pack(anchor=tk.W, pady=(0, 10))
        ttk.Label(prefs_frame, text="Cut & paste behavior", font=("Helvetica", 11, "bold")).pack(anchor=tk.W, pady=(0, 4))

        feedback_var = tk.BooleanVar(value=settings.get("visual_feedback", True))
        chk = ttk.Checkbutton(prefs_frame, text="Show visual feedback on Cut / Copy / Paste", variable=feedback_var)
        chk.pack(anchor=tk.W, pady=5)

        dur_frame = ttk.Frame(prefs_frame)
        dur_frame.pack(anchor=tk.W, pady=5)
        ttk.Label(dur_frame, text="Flash duration (milliseconds):").pack(side=tk.LEFT, padx=(0, 5))

        dur_entry = ttk.Entry(dur_frame, width=10)
        dur_entry.insert(0, str(settings.get("flash_duration", 300)))
        dur_entry.pack(side=tk.LEFT)

        expand_frame = ttk.Frame(prefs_frame)
        expand_frame.pack(anchor=tk.W, pady=5)
        ttk.Label(expand_frame, text="Inline expand max lines (0 = full note):").pack(side=tk.LEFT, padx=(0, 5))

        expand_entry = ttk.Entry(expand_frame, width=10)
        expand_entry.insert(0, str(settings.get("inline_expand_lines", 25)))
        expand_entry.pack(side=tk.LEFT)

        ttk.Separator(prefs_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=8)
        ttk.Label(prefs_frame, text="Hyperlink display", font=("Helvetica", 11, "bold")).pack(anchor=tk.W, pady=(0, 4))

        links_clickable_var = tk.BooleanVar(value=bool(settings.get("links_clickable", True)))
        ttk.Checkbutton(
            prefs_frame,
            text="Make detected links clickable in reading views",
            variable=links_clickable_var,
        ).pack(anchor=tk.W, pady=4)

        style_row = ttk.Frame(prefs_frame)
        style_row.pack(anchor=tk.W, pady=4)
        ttk.Label(style_row, text="Link display style:").pack(side=tk.LEFT, padx=(0, 5))

        link_style_var = tk.StringVar(value=str(settings.get("link_display_style", "bold")))
        link_style_combo = ttk.Combobox(
            style_row,
            textvariable=link_style_var,
            values=["plain", "bold", "italic", "underline", "color"],
            width=12,
            state="readonly",
        )
        link_style_combo.pack(side=tk.LEFT, padx=(0, 10))

        ttk.Label(style_row, text="Color (when 'color'):").pack(side=tk.LEFT, padx=(0, 4))
        link_color_entry = ttk.Entry(style_row, width=10)
        link_color_entry.insert(0, str(settings.get("link_color", "#1a5fb4")))
        link_color_entry.pack(side=tk.LEFT)

        ttk.Separator(prefs_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=8)
        ttk.Label(prefs_frame, text="Color flags", font=("Helvetica", 11, "bold")).pack(anchor=tk.W, pady=(0, 4))

        flags_enabled_var = tk.BooleanVar(value=bool(flag_cfg.get("enabled", True)))
        ttk.Checkbutton(
            prefs_frame,
            text="Activate color flags",
            variable=flags_enabled_var,
        ).pack(anchor=tk.W, pady=3)

        flag_opts_row = ttk.Frame(prefs_frame)
        flag_opts_row.pack(anchor=tk.W, pady=4)

        ttk.Label(flag_opts_row, text="Position on note:").pack(side=tk.LEFT, padx=(0, 5))
        placement_labels = {
            "above_buttons": "Above buttons",
            "above_header": "Above note header",
        }
        inv_placement_labels = {v: k for k, v in placement_labels.items()}
        cur_place_label = placement_labels.get(flag_cfg.get("placement", "above_buttons"), "Above buttons")
        flag_placement_var = tk.StringVar(value=cur_place_label)
        flag_placement_combo = ttk.Combobox(
            flag_opts_row,
            textvariable=flag_placement_var,
            values=["Above buttons", "Above note header"],
            width=18,
            state="readonly",
        )
        flag_placement_combo.pack(side=tk.LEFT, padx=(0, 14))

        ttk.Label(flag_opts_row, text="Color flag size:").pack(side=tk.LEFT, padx=(0, 5))
        flag_size_var = tk.StringVar(value=str(flag_cfg.get("size", "10x10")))
        flag_size_combo = ttk.Combobox(
            flag_opts_row,
            textvariable=flag_size_var,
            values=["10x10", "12x12", "16x16"],
            width=8,
            state="readonly",
        )
        flag_size_combo.pack(side=tk.LEFT)

        ttk.Label(prefs_frame, text="Palette hex codes (ordered leftmost to rightmost):").pack(anchor=tk.W, pady=(6, 4))
        palette_grid = ttk.Frame(prefs_frame)
        palette_grid.pack(anchor=tk.W, pady=(0, 6))

        hex_entries = []
        for idx, item in enumerate(flag_cfg.get("palette", [])):
            cname = item.get("name", "")
            chex = item.get("hex", "#000000")
            col_group = idx // 10
            row_in_col = idx % 10

            sub = ttk.Frame(palette_grid)
            sub.grid(row=row_in_col, column=col_group, sticky=tk.W, padx=(0, 18), pady=1)

            sw = FlagHelper.create_swatch_canvas(sub, color_name=cname, size_str="12x12", cfg=flag_cfg, bg="#f0f0f0")
            sw.pack(side=tk.LEFT, padx=(0, 4))

            ttk.Label(sub, text=f"{cname}:", width=11).pack(side=tk.LEFT)
            ent = ttk.Entry(sub, width=9)
            ent.insert(0, chex)
            ent.pack(side=tk.LEFT)
            hex_entries.append((cname, chex, ent))

        ttk.Separator(prefs_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=8)
        ttk.Label(prefs_frame, text="Auto tags (one rule per line: source -> target)", font=("Helvetica", 11, "bold")).pack(anchor=tk.W, pady=(0, 4))
        ttk.Label(
            prefs_frame,
            text="Automatically adds target tags when saving or ingesting notes (chains follow through, such as maryland -> usamd and usamd -> usa).",
            font=("Helvetica", 9, "italic"),
            wraplength=520,
            justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(0, 4))

        auto_tags_text = tk.Text(prefs_frame, height=5, width=48, wrap=tk.WORD)
        auto_tags_text.insert("1.0", TagHelper.format_auto_tag_rules_text(TagHelper.load_auto_tags()))
        auto_tags_text.pack(anchor=tk.W, pady=(0, 6))
        attach_context_menu(auto_tags_text)

        ttk.Separator(prefs_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=8)

        install_frame = ttk.Frame(prefs_frame)
        install_frame.pack(anchor=tk.W, pady=5)
        ttk.Label(install_frame, text="Persistent 3-char ID (xxx):").pack(side=tk.LEFT, padx=(0, 5))

        install_entry = ttk.Entry(install_frame, width=8)
        install_entry.insert(0, get_or_create_install_id())
        install_entry.pack(side=tk.LEFT)

        hints_holder = {"widget": None}

        def save_current_prefs():
            parsed_rules, bad_lines = TagHelper.parse_auto_tag_rules_text(auto_tags_text.get("1.0", tk.END))
            if bad_lines:
                bad_preview = ", ".join(f"line {ln} ('{txt}')" for ln, txt in bad_lines[:4])
                messagebox.showwarning(
                    "Auto-tag rule format",
                    f"Could not read {bad_preview}. Use 'source -> target' (one rule per line).",
                    parent=self,
                )
                return

            try:
                new_dur = int(dur_entry.get().strip())
            except ValueError:
                new_dur = 300

            try:
                new_expand_lines = int(expand_entry.get().strip())
                if new_expand_lines < 0:
                    new_expand_lines = 25
            except ValueError:
                new_expand_lines = 25

            chosen_link_style = link_style_var.get().strip().lower()
            if chosen_link_style not in LinkHelper.VALID_STYLES:
                chosen_link_style = "bold"
            chosen_link_color = link_color_entry.get().strip() or "#1a5fb4"

            new_xxx = set_install_id(install_entry.get())
            install_entry.delete(0, tk.END)
            install_entry.insert(0, new_xxx)

            h_widget = hints_holder["widget"]
            if h_widget is not None and h_widget.winfo_exists():
                self.private_helper.set_hints(h_widget.get("1.0", tk.END).splitlines())

            TagHelper.save_auto_tags(parsed_rules)

            updated_palette = []
            for cname, orig_hex, ent in hex_entries:
                updated_palette.append({
                    "name": cname,
                    "hex": FlagHelper.normalize_hex(ent.get(), orig_hex),
                })

            updated_flag_cfg = {
                "enabled": bool(flags_enabled_var.get()),
                "placement": inv_placement_labels.get(flag_placement_var.get(), "above_buttons"),
                "size": flag_size_var.get() if flag_size_var.get() in ("10x10", "12x12", "16x16") else "10x10",
                "palette": updated_palette,
                "tag_colors": dict(flag_cfg.get("tag_colors", {})),
            }
            FlagHelper.save_config(updated_flag_cfg)

            updated_settings = {
                "visual_feedback": feedback_var.get(),
                "flash_duration": new_dur,
                "inline_expand_lines": new_expand_lines,
                "links_clickable": bool(links_clickable_var.get()),
                "link_display_style": chosen_link_style,
                "link_color": chosen_link_color,
            }
            save_settings(updated_settings)
            messagebox.showinfo("Preferences saved", "Your accessibility preferences have been saved successfully.")

        ttk.Button(prefs_frame, text="Save preferences", command=save_current_prefs).pack(anchor=tk.W, pady=(15, 10))

        ttk.Separator(prefs_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=8)
        ttk.Label(prefs_frame, text="Note file management", font=("Helvetica", 11, "bold")).pack(anchor=tk.W, pady=(0, 4))
        ttk.Label(
            prefs_frame,
            text="You can open a different notes file, or merge (nondestructively combine) existing note files. Please be safe, and back up your data first.",
            font=("Helvetica", 9, "italic"),
            wraplength=520,
            justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(0, 4))

        active_path_display = getattr(self, "active_notes_file", None) or DATA_FILE
        ttk.Label(prefs_frame, text=f"Active storage file path:\n{active_path_display}", font=("Helvetica", 9, "italic")).pack(anchor=tk.W, pady=(0, 6))

        file_ops_row = ttk.Frame(prefs_frame)
        file_ops_row.pack(anchor=tk.W, pady=(0, 10))
        ttk.Button(file_ops_row, text="Open note file", command=lambda: self._ui_open_note_file(return_to_prefs=True)).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(file_ops_row, text="Merge note files", command=lambda: self._ui_merge_note_files(return_to_prefs=True)).pack(side=tk.LEFT)

        ttk.Separator(prefs_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=8)
        ttk.Label(prefs_frame, text="Private / hush notes", font=("Helvetica", 11, "bold")).pack(anchor=tk.W, pady=(0, 4))

        lock_status_text = (
            f"Unlocked ({self.private_helper.remaining_seconds()}s remaining)"
            if self.private_helper.is_unlocked()
            else "Locked (20-minute unlock window per entry)"
        )
        lock_lbl = ttk.Label(prefs_frame, text=f"Status: {lock_status_text}", font=("Helvetica", 9, "italic"))
        lock_lbl.pack(anchor=tk.W, pady=(0, 4))

        priv_btn_row = ttk.Frame(prefs_frame)
        priv_btn_row.pack(anchor=tk.W, pady=(0, 6))

        def open_pw_setup():
            self.private_helper.prompt_password_dialog(self, setup_mode=True)
            hints_text.delete("1.0", tk.END)
            hints_text.insert("1.0", "\n".join(self.private_helper.get_hints()))
            lock_lbl.config(text=f"Status: Unlocked ({self.private_helper.remaining_seconds()}s remaining)")

        def lock_now_action():
            self.private_helper.lock_now()
            self.save_data()
            lock_lbl.config(text="Status: Locked (20-minute unlock window per entry)")

        ttk.Button(priv_btn_row, text="Set / change password or PIN", command=open_pw_setup).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(priv_btn_row, text="Lock now", command=lock_now_action).pack(side=tk.LEFT)

        ttk.Label(prefs_frame, text="Password / PIN hints (one per line, stored in plain text):").pack(anchor=tk.W)
        hints_text = tk.Text(prefs_frame, height=3, width=48, wrap=tk.WORD)
        hints_text.insert("1.0", "\n".join(self.private_helper.get_hints()))
        hints_text.pack(anchor=tk.W, pady=(2, 6))
        hints_holder["widget"] = hints_text

    def quit_app(self):
        if messagebox.askokcancel("Quit Notriage", "Are you sure you want to exit Notriage?"):
            splash_out = SplashHelper.show_splash(
                self, SPLASHOUT_DIR, duration_ms=1500,
                title_text="Notriage", subtitle_text="Session closed cleanly. Goodbye!"
            )
            self.after(1500, lambda: self.finish_exit(splash_out))

    def finish_exit(self, splash_win):
        splash_win.destroy()
        self.destroy()

    def restart_app(self):
        restart_notriage(self)


def main():
    app = NotriageApp()
    app.mainloop()


if __name__ == "__main__":
    main()

