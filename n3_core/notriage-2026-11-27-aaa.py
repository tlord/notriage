#!/usr/bin/env bash
# Header Prefatory Block
# Base Name: notriage
# Version: 0.0.3 (aae)
# Functional Summary: Python/Tkinter GUI application for ingesting, categorizing, search-indexing, and browsing unstructured plain-text notes.
# --- Python Executable Wrapper ---
""":"
exec python3 "$0" "$@"
"""


import sys
import os
import re
import random
import datetime
import traceback

if sys.version_info < (3, 9):
    sys.exit(f"[ERROR] Notriage requires Python 3.9 or newer (found {sys.version.split()[0]}).")

missing = []
try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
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


import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import tkinter.messagebox as messagebox

def restart_notriage(root):
    """
    Safely restarts the application by replacing the current process.
    Requires passing the main Tkinter root window for clean destruction.
    """
    # Ask for confirmation to prevent accidental data loss
    if messagebox.askokcancel("Restart Notriage", "Are you sure you want to restart? Any unsaved edits will be lost."):
        print("[Info] Initiating Notriage restart sequence...")

        # Cleanly destroy the Tk root window to release local resources
        try:
            root.destroy()
            print("[Info] Main window destroyed successfully.")
        except Exception as e:
            print(f"[Warning] Non-fatal error closing Tkinter window: {e}")

        # Replace the current process with a fresh instance
        try:
            os.execv(sys.executable, ['python'] + sys.argv)
        except Exception as e:
            print(f"[Fatal Error] Failed to execute restart using os.execv: {e}")
            sys.exit(1)

# Example button binding (assuming 'root' is your main Tk window instance):
# restart_btn = tk.Button(header_frame, text="Restart", command=lambda: restart_notriage(root))

try:
    import yaml
except ImportError:
    print("[ERROR] Missing required library 'pyyaml'. Install via 'pacman -S python-yaml' or 'pip install pyyaml'.")
    sys.exit(1)

# Import local helpers
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "n3_helpers"))

from splash_helper import SplashHelper
from export_helper import ExportHelper
from edit_helper import EditHelper
from recent_helper import RecentHelper
from info_helper import InfoHelper
from date_helper import normalize_date

APP_NAME = "Notriage"
APP_VERSION = "0.0.3"
APP_COUNTER = "aae"
CONFIG_DIR = os.path.expanduser("~/.config/notriage")
DATA_FILE = os.path.join(CONFIG_DIR, "notes.yaml")
LOG_DIR = os.path.join(CONFIG_DIR, "logs")

SETTINGS_FILE = os.path.join(CONFIG_DIR, "settings.yaml")

def load_settings():
    """Loads user settings, auto-creating the file with defaults if it doesn't exist."""
    default_settings = {"visual_feedback": True, "flash_duration": 300, "inline_expand_lines": 25}

    # Ensure the config folder exists
    os.makedirs(CONFIG_DIR, exist_ok=True)

    # If the file doesn't exist yet, automatically create it with defaults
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

def get_next_counter():
    if not os.path.exists(USAGE_COUNTER_FILE):
        val = 0
    else:
        try:
            with open(USAGE_COUNTER_FILE, 'r') as f:
                val = int(f.read().strip())
        except Exception:
            val = 0

    val = (val + 1) % (26 ** 5)
    with open(USAGE_COUNTER_FILE, 'w') as f:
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


#### attach context menu widget

def attach_context_menu(widget):
    """Adds a right-click context menu, keyboard undo/redo wiring, and visual flash feedback."""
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
        widget.focus_set() #ensure the widget gets focus before showing menu
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    widget.bind("<Button-3>", show_popup)

    if isinstance(widget, tk.Text):
        widget.bind("<Control-z>", lambda e: (widget.edit_undo(), "break")[1])
        widget.bind("<Control-Z>", lambda e: (widget.edit_undo(), "break")[1])
        widget.bind("<Control-y>", lambda e: (widget.edit_redo(), "break")[1])
        widget.bind("<Control-Y>", lambda e: (widget.edit_redo(), "break")[1])

        widget.bind("<Control-c>", lambda e: widget.after_idle(lambda: flash_widget(widget)))
        widget.bind("<Control-C>", lambda e: widget.after_idle(lambda: flash_widget(widget)))
        widget.bind("<Control-x>", lambda e: widget.after_idle(lambda: flash_widget(widget)))
        widget.bind("<Control-X>", lambda e: widget.after_idle(lambda: flash_widget(widget)))


####################
### flash widget function ###
####################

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


def parse_date_string(date_str):
    return normalize_date(date_str)

def generate_note_id(content, date_str):
    now = datetime.datetime.utcnow()
    utc_hhmm = now.strftime("%H%M")
    clean_date = date_str.replace("-", "")
    if len(clean_date) != 8 or not clean_date.isdigit():
        clean_date = now.strftime("%Y%m%d")
    words = re.findall(r'\b[a-zA-Z0-9]+\b', content)
    filtered_words = [w for w in words if w.lower() not in {'the', 'a', 'an'}]
    key_phrase = "".join(filtered_words)[:12] or "NoteContent"
    return f"nt-{clean_date}-{utc_hhmm}-{key_phrase}-{get_next_counter()}"

def _extract_quoted_title(line):
    """Returns unquoted title string if line is wrapped in matching single or double quotes, else None."""
    s = line.strip()
    if len(s) >= 2 and s[0] in ('"', "'") and s[-1] == s[0]:
        return s[1:-1].strip()
    return None

def _extract_tag_tokens(line, allow_single_unlabeled=False):
    """
    Checks if a line consists exclusively of tag tokens (letters, digits, hyphens, underscores)
    separated by commas or whitespace. Returns (tokens_list, is_single_unlabeled_word) or (None, False).
    """
    s = line.strip()
    if not s:
        return None, False

    has_comma = "," in s
    raw_tokens = [t.strip().lower() for t in re.split(r'[,\s]+', s) if t.strip()]
    if not raw_tokens:
        return None, False

    if not all(re.match(r'^[a-zA-Z0-9_-]+$', t) for t in raw_tokens):
        return None, False

    if len(raw_tokens) == 1 and not has_comma and not allow_single_unlabeled:
        return None, False

    is_single_unlabeled = (len(raw_tokens) == 1 and not has_comma)
    return raw_tokens, is_single_unlabeled

def parse_note_chunk(chunk):
    # Strip full-line '###' comments while preserving blank lines for body formatting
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

    # Consume up to 3 metadata header lines in any order
    while idx < n_lines and header_fields_found < 3:
        line = raw_lines[idx].strip()
        if not line:
            idx += 1
            continue

        if re.match(r'^(?:-30-|#{1,2}30#{1,2})$', line):
            break

        matched_header = False

        # 1. Explicit label fast-paths: date(:), tags(:), title(:)
        m_date = re.match(r'^date\s*:?\s+(.+)$', line, re.IGNORECASE)
        m_tags = re.match(r'^tags\s*:?\s+(.+)$', line, re.IGNORECASE)
        m_title = re.match(r'^title\s*:?\s+(.+)$', line, re.IGNORECASE)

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

        # 2. Unlabeled heuristic checks (Title -> Date -> Tags)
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
                    # Double-up rule: if unlabeled single word, keep it at the start of body too
                    if not is_single_unlabeled:
                        idx += 1
                    matched_header = True

        if not matched_header:
            break

    # Skip leading blank lines between metadata header and body
    while idx < n_lines and not raw_lines[idx].strip():
        idx += 1

    content = "\n".join(raw_lines[idx:]).strip()
    if not content:
        return None

    # Apply fallback tags and provenance notices
    if not has_tags:
        tags.append("untagged")

    if not has_date:
        tags.append("undated")
        content = f"(entered {today_iso}; original note undated)\n" + content

    if not (has_date and has_tags and has_title):
        tags.append("sort")

    # Append auto-generated date hierarchy tags for dated notes
    if has_date and date_str != "YYYY-MM-DD":
        parts = date_str.split("-")
        if len(parts) >= 1 and parts[0] != "YYYY":
            tags.append(parts[0])
        if len(parts) >= 2 and parts[1] != "MM":
            tags.append(f"{parts[0]}-{parts[1]}")
        if len(parts) == 3 and parts[2] != "DD":
            tags.append(date_str)

    deduped_tags = list(dict.fromkeys(tags))
    note_id = generate_note_id(content, date_str)
    return {
        "id": note_id,
        "date": date_str,
        "primary_tag": deduped_tags[0] if deduped_tags else "sort",
        "tags": deduped_tags,
        "title": title or "(No title provided)",
        "content": content,
        "created_at": datetime.datetime.now().isoformat()
    }

def ingest_file(file_path):
    if not os.path.exists(file_path):
        return 0, "File does not exist."
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        raw_text = f.read()

    # Halt reading at standalone -30-, #30#, or ##30## line
    raw_text = re.split(r'(?m)^\s*(?:-30-|#{1,2}30#{1,2})\s*$', raw_text, maxsplit=1)[0]

    chunks = re.split(r'(?m)^\s*(?:\$\$\$|///)\s*$', raw_text)
    parsed_notes = [parse_note_chunk(c) for c in chunks if c.strip()]
    parsed_notes = [n for n in parsed_notes if n]

    if not parsed_notes:
        return 0, "No valid notes found in file."

    existing_notes = []
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                existing_notes = yaml.safe_load(f) or []
        except Exception:
            existing_notes = []

    existing_notes.extend(parsed_notes)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        yaml.dump(existing_notes, f, default_flow_style=False, allow_unicode=True)

    today_iso = datetime.date.today().strftime("%Y-%m-%d")
    try:
        with open(file_path, "a", encoding="utf-8") as f:
            f.write(f"\n# Note: the contents of this file have been added to Notriage as of {today_iso}\n")
    except Exception:
        pass

    return len(parsed_notes), f"Successfully ingested {len(parsed_notes)} notes from {os.path.basename(file_path)}."

# def parse_date_string(date_str):
#     if not date_str or not date_str.strip():
#         return "YYYY-MM-DD", False
#     clean_str = re.sub(r'[,]', '', date_str).strip()
#     if re.match(r'^(20\d{2}|YYYY|20Y{2}|202Y)-(MM|\d{2})-(DD|\d{2})$', clean_str, re.IGNORECASE):
#         return clean_str.upper(), True
#     match_six = re.match(r'^(\d{2})[./-]?(\d{2})[./-]?(\d{2})$', clean_str)
#     if match_six:
#         yy, mm, dd = match_six.groups()
#         return f"20{yy}-{mm}-{dd}", True
#     match_iso = re.match(r'^(\d{4})[./-]?(\d{2})[./-]?(\d{2})$', clean_str)
#     if match_iso:
#         yyyy, mm, dd = match_iso.groups()
#         return f"{yyyy}-{mm}-{dd}", True
#     for fmt in ("%b %d %Y", "%b %d %y", "%d %b %Y", "%d %b %y"):
#         try:
#             dt = datetime.datetime.strptime(clean_str, fmt)
#             return dt.strftime("%Y-%m-%d"), True
#         except ValueError:
#             pass
#     return "YYYY-MM-DD", False
#
# def generate_note_id(content, date_str):
#     now = datetime.datetime.utcnow()
#     utc_hhmm = now.strftime("%H%M")
#     clean_date = date_str.replace("-", "")
#     if len(clean_date) != 8 or not clean_date.isdigit():
#         clean_date = now.strftime("%Y%m%d")
#     words = re.findall(r'\b[a-zA-Z0-9]+\b', content)
#     filtered_words = [w for w in words if w.lower() not in {'the', 'a', 'an'}]
#     key_phrase = "".join(filtered_words)[:12] or "NoteContent"
#     return f"nt-{clean_date}-{utc_hhmm}-{key_phrase}-{get_next_counter()}"
#
# def parse_note_chunk(chunk):
#     lines = [line.strip() for line in chunk.strip().splitlines() if line.strip()]
#     if not lines or lines[0] in ("-30-", "#30#"):
#         return None
#     lines = [l for l in lines if not l.startswith("###")]
#     if not lines:
#         return None
#
#     date_str, is_dated, tags, title = "YYYY-MM-DD", False, [], ""
#     idx = 0
#     possible_date, date_valid = parse_date_string(lines[idx])
#     if date_valid:
#         date_str, is_dated, idx = possible_date, True, idx + 1
#
#     if idx < len(lines):
#         raw_tags = re.split(r'[,/;\s]+', lines[idx])
#         valid_tags = [t.strip().lower() for t in raw_tags if re.match(r'^[a-zA-Z0-9_-]+$', t.strip())]
#         if valid_tags and not lines[idx].startswith('"'):
#             tags, idx = valid_tags, idx + 1
#
#     if not tags:
#         tags = ["sort"]
#
#     if date_str != "YYYY-MM-DD":
#         parts = date_str.split("-")
#         if len(parts) >= 1 and parts[0] != "YYYY": tags.append(parts[0])
#         if len(parts) >= 2 and parts[1] != "MM": tags.append(f"{parts[0]}-{parts[1]}")
#         if len(parts) == 3 and parts[2] != "DD": tags.append(date_str)
#
#     if idx < len(lines) and lines[idx].startswith('"') and lines[idx].endswith('"'):
#         title = lines[idx][1:-1]
#         idx += 1
#
#     content = "\n".join(lines[idx:]).strip()
#     if not content:
#         return None
#
#     if not is_dated:
#         today_iso = datetime.date.today().strftime("%Y-%m-%d")
#         content = f"(entered {today_iso}; original note undated)\n" + content
#
#     note_id = generate_note_id(content, date_str)
#     return {
#         "id": note_id,
#         "date": date_str,
#         "primary_tag": tags[0] if tags else "sort",
#         "tags": list(dict.fromkeys(tags)),
#         "title": title or "(No title provided)",
#         "content": content,
#         "created_at": datetime.datetime.now().isoformat()
#     }
#
# def ingest_file(file_path):
#     if not os.path.exists(file_path):
#         return 0, "File does not exist."
#     with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
#         raw_text = f.read()
#
#     for end_tok in ("-30-", "#30#"):
#         if end_tok in raw_text:
#             raw_text = raw_text.split(end_tok)[0]
#
#     chunks = re.split(r'(?m)^(?:\$\$\$|///).*$', raw_text)
#     parsed_notes = [parse_note_chunk(c) for c in chunks if c.strip()]
#     parsed_notes = [n for n in parsed_notes if n]
#
#     if not parsed_notes:
#         return 0, "No valid notes found in file."
#
#     existing_notes = []
#     if os.path.exists(DATA_FILE):
#         try:
#             with open(DATA_FILE, "r", encoding="utf-8") as f:
#                 existing_notes = yaml.safe_load(f) or []
#         except Exception:
#             existing_notes = []
#
#     existing_notes.extend(parsed_notes)
#     with open(DATA_FILE, "w", encoding="utf-8") as f:
#         yaml.dump(existing_notes, f, default_flow_style=False, allow_unicode=True)
#
#     today_iso = datetime.date.today().strftime("%Y-%m-%d")
#     try:
#         with open(file_path, "a", encoding="utf-8") as f:
#             f.write(f"\n# Note: the contents of this file have been added to Notriage as of {today_iso}\n")
#     except Exception:
#         pass
#
#     return len(parsed_notes), f"Successfully ingested {len(parsed_notes)} notes from {os.path.basename(file_path)}."

########################################
########################################
########################################
#### MAIN APPLICATION INITIALIZATION -- THE INIT METHOD -- INIT SECTION  ###
########################################
########################################
########################################


class NotriageApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.withdraw() # Hide main window for splash screen

        self.title("Notriage — Note & Data Organizing Utility")
        self.geometry("900x650")
        self.minsize(800, 520)

        style = ttk.Style()
        style.theme_use('default')

        # =========================================================================
        # CARD FRAME STYLE (BORDERLESS)
        # Removes the outer rectangle border entirely for a clean, borderless layout.
        # =========================================================================
        style.configure('Card.TFrame', background='#ffffff', relief='flat', borderwidth=0)

        style.configure('CardHeader.TLabel', background='#ffffff', font=("Helvetica", 10, "bold"))
        style.configure('CardMeta.TLabel', background='#ffffff', font=("Helvetica", 8, "italic"), foreground='#555555')
        style.configure('CardBody.TLabel', background='#ffffff', font=("Helvetica", 9), foreground='#111111')
        # =========================================================================
        # CARD BUTTON STYLE
        # Defines a tighter, slimmer button style (Card.TButton) with reduced vertical
        # padding so action buttons fit comfortably inside the card boundary.
        # =========================================================================
        style.configure('Card.TButton', font=("Helvetica", 9), padding=(8, 1))
        # Sidebar button style with left-aligned text anchoring
        style.configure('Sidebar.TButton', anchor='w', padding=(10, 5))



        self.expand_shorthand_var = tk.BooleanVar(value=False)
        self.notes_data = []
        self._add_note_leave_guard = None

        # =========================================================================
        # WINDOW TRACKING DICTIONARY
        # Keeps track of any notes currently open in a reader window so we can
        # prevent opening duplicate copies of the same note.
        # =========================================================================
        self.active_note_windows = {}



        self.load_data()
        self.setup_ui()

        # Launch 2.5-second splashin window
        splash = SplashHelper.show_splash(
            self, SPLASHIN_DIR, duration_ms=2500,
            title_text="Notriage", subtitle_text=f"Version {APP_VERSION} ({APP_COUNTER})"
        )
        self.after(2500, lambda: self.finish_splash(splash))

    def finish_splash(self, splash_win):
        splash_win.destroy()
        self.deiconify() # Reveal main interface

    def load_data(self):
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, "r", encoding="utf-8") as f:
                    self.notes_data = yaml.safe_load(f) or []
            except Exception:
                self.notes_data = []
        else:
            self.notes_data = []
            # Postel's Law normalization: ensure every note has required schema keys
        for note in self.notes_data:
            if isinstance(note, dict) and "primary_tag" not in note:
                tags = note.get("tags", ["sort"])
                note["primary_tag"] = tags[0] if tags else "sort"

    def save_data(self):
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            yaml.dump(self.notes_data, f, default_flow_style=False, allow_unicode=True)

########################################################
########################################################
########################################################
########################################################
            ### setup ui
########################################################
########################################################
########################################################
########################################################

    def setup_ui(self):
        header_frame = ttk.Frame(self, padding=10)
        header_frame.pack(side=tk.TOP, fill=tk.X)

        # Left stack: Title on top, version underneath
        left_stack = ttk.Frame(header_frame)
        left_stack.pack(side=tk.LEFT, anchor=tk.W)

        title_label = ttk.Label(left_stack, text="Notriage — Note & Data Organizing Utility", font=("Helvetica", 14, "bold"))
        title_label.pack(anchor=tk.W)

        version_label = ttk.Label(left_stack, text=f"v{APP_VERSION}", font=("Helvetica", 9, "italic"), foreground="#555555")
        version_label.pack(anchor=tk.W)

        # Right stack: Run counter on top, notes loaded count underneath
        right_stack = ttk.Frame(header_frame)
        right_stack.pack(side=tk.RIGHT, anchor=tk.E)

        run_label = ttk.Label(right_stack, text=f"Run counter: {APP_COUNTER}", font=("Helvetica", 10, "italic"))
        run_label.pack(anchor=tk.E)

        notes_count = len(self.notes_data) if hasattr(self, 'notes_data') else 0
        notes_loaded_label = ttk.Label(right_stack, text=f"Notes loaded: {notes_count}", font=("Helvetica", 9, "italic"), foreground="#555555")
        notes_loaded_label.pack(anchor=tk.E)

        ttk.Separator(self, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=10, pady=2)

        main_container = ttk.Frame(self, padding=10)
        main_container.pack(fill=tk.BOTH, expand=True)

        nav_frame = ttk.Frame(main_container, padding=8)
        nav_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))

        self.content_frame = ttk.Frame(main_container, padding=5)
        self.content_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        menu_items = [
            ("[1] Recent notes", self.show_recent_page),
            ("[2] Search notes", self.show_search_page),
            ("[3] Add a note", self.show_add_page),
            ("[4] Ingest file", self.show_ingest_page),
            ("[5] Browse tags", self.show_tags_page),
            ("[6] See random", self.show_random_note),
            ("[7] About & Help", self.show_help_page),
            ("[8] Preferences", self.show_prefs_page),
            ("[9] Quit", self.quit_app),
            ("[0] Restart", self.restart_app)
        ]

        def invoke_menu_cmd(cmd):
            if callable(self._add_note_leave_guard) and cmd is not self.show_add_page:
                if not self._add_note_leave_guard():
                    return
            cmd()

        # Main Menu header label
        ttk.Label(nav_frame, text="Main Menu", font=("Helvetica", 11, "bold")).pack(anchor=tk.W, pady=(0, 10))

        # Single clean loop to populate left-aligned sidebar buttons
        for text, cmd in menu_items:
            ttk.Button(nav_frame, text=text, style='Sidebar.TButton', command=lambda c=cmd: invoke_menu_cmd(c)).pack(fill=tk.X, pady=2)

        def handle_num_shortcut(event, cmd):
            focused_widget = self.focus_get()
            # If the cursor is inside a typing box, ignore the shortcut
            if isinstance(focused_widget, (tk.Entry, ttk.Entry, tk.Text)):
                return
            invoke_menu_cmd(cmd)

        for idx, (_, command) in enumerate(menu_items, start=1):
            self.bind(str(idx), lambda event, cmd=command: handle_num_shortcut(event, cmd))

        self.show_recent_page()

    def clear_content(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()

######################################
######################################
######################################
######################################
##### CREATE SCROLLABLE CARD CONTAINER
######################################
######################################
######################################
######################################



    def create_scrollable_card_container(self):
        container = ttk.Frame(self.content_frame)
        # Remove side=tk.LEFT so the container spans the full width of content_frame
        container.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(container, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)

        scrollable_frame = tk.Frame(canvas)

        scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas_window = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")

        canvas.bind("<Configure>", lambda e: (
            canvas.itemconfig(canvas_window, width=e.width),
            scrollable_frame.config(width=e.width)
        ))

        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        return scrollable_frame

##################################
##################################
##################################
##################################
### DELETE NOTE
##################################
##################################
##################################
##################################

    def delete_note(self, note_id, refresh_callback=None):
        if messagebox.askyesno("Confirm Deletion", f"Are you sure you want to delete note {note_id}?"):
            self.load_data()
            self.notes_data = [n for n in self.notes_data if n.get('id') != note_id]
            self.save_data()
            messagebox.showinfo("Deleted", f"Note {note_id} has been deleted.")
            if refresh_callback:
                refresh_callback()
            else:
                self.show_recent_page()

    def update_note_in_db(self, updated_note, refresh_callback=None):
        self.load_data()
        for idx, note in enumerate(self.notes_data):
            if note.get('id') == updated_note.get('id'):
                self.notes_data[idx] = updated_note
                break
        self.save_data()
        if refresh_callback:
            refresh_callback()
        else:
            self.show_recent_page()

###################################
###################################
###################################
#### OPEN FULL VIEWER FUNCTION ###
###################################
###################################
###################################

    def open_full_viewer(self, note, refresh_callback=None):
        """
        Opens a note for reading. If the note is already open in a window,
        this brings that existing window to the front instead of creating a duplicate.
        """
        note_id = note['id']

        # Check if a window for this specific note is already open
        if note_id in self.active_note_windows:
            existing_window = self.active_note_windows[note_id]
            try:
                # Pop the existing window to the front of the screen and focus it
                existing_window.lift()
                existing_window.focus_set()
                return
            except Exception:
                # If the window reference is broken or closed, clear it out
                del self.active_note_windows[note_id]

        top = tk.Toplevel(self)

        # Register this window in our tracker and ensure it cleans up when closed
        self.active_note_windows[note_id] = top
        top.protocol("WM_DELETE_WINDOW", lambda: (self.active_note_windows.pop(note_id, None), top.destroy()))


        top.title(f"Note Viewer — {note['id']}")
        top.geometry("750x550")

        display_content = expand_shorthand(note['content']) if self.expand_shorthand_var.get() else note['content']

        top_bar = ttk.Frame(top, padding=8)
        top_bar.pack(side=tk.TOP, fill=tk.X)
        ttk.Label(top_bar, text=f"ID: {note['id']}", font=("Helvetica", 9, "bold")).pack(side=tk.LEFT)

        def do_delete():
            top.destroy()
            self.delete_note(note['id'], refresh_callback)

        ttk.Button(top_bar, text="Delete Note", command=do_delete).pack(side=tk.RIGHT)

        txt = tk.Text(top, wrap=tk.WORD, padx=10, pady=10)
        txt.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        txt.insert(tk.END, f"Date: {note['date']}\nTitle: {note.get('title', '(No title provided)')}\nTags: {', '.join(note.get('tags', []))}\n" + "="*60 + "\n\n" + display_content)

        # Allow mouse highlighting and normal copying, but block typing new text
        txt.config(state=tk.NORMAL)
        txt.bind("<Key>", lambda e: "break" if e.keysym not in ("Control_L", "Control_R", "c", "C", "x", "X", "z", "Z", "Insert") else None)

        # Attach context menu with visual flash
        attach_context_menu(txt)

#################################################
#################################################
#################################################
#################################################
#### RENDER NOTE CARD FUNCTION ###########
#################################################
#################################################
#################################################
#################################################

    def render_note_card(self, parent_frame, note, refresh_callback=None):
        card = ttk.Frame(parent_frame, style='Card.TFrame', padding=12)
        card.pack(fill=tk.X, pady=6, padx=4)

        header_str = f"[{note['date']}]  {note.get('title', '(No title provided)')}"
        ttk.Label(card, text=header_str, style='CardHeader.TLabel').pack(anchor=tk.W, pady=(0, 2))

        meta_str = f"ID: {note['id']}  |  Primary Tag: {note['primary_tag']}  |  Tags: {', '.join(note.get('tags', []))}"
        ttk.Label(card, text=meta_str, style='CardMeta.TLabel').pack(anchor=tk.W, pady=(0, 6))

        display_content = expand_shorthand(note['content']) if self.expand_shorthand_var.get() else note['content']
        lines = display_content.splitlines()
        is_long_note = len(lines) > 10
        expanded_state = {"expanded": False}

        def get_card_body_text():
            if not is_long_note:
                return display_content
            if not expanded_state["expanded"]:
                return "\n".join(lines[:10]) + "\n[... truncated (exceeds 10 lines) ...]"
            settings = load_settings()
            try:
                max_lines = int(settings.get("inline_expand_lines", 25))
            except Exception:
                max_lines = 25
            if max_lines > 0 and len(lines) > max_lines:
                return "\n".join(lines[:max_lines]) + f"\n[... inline limit reached ({max_lines} lines); use Pop out for full note ...]"
            return display_content

        body_label = ttk.Label(card, text=get_card_body_text(), justify=tk.LEFT, style='CardBody.TLabel')
        body_label.pack(anchor=tk.W, fill=tk.X, expand=True, pady=(2, 8))
        card.bind('<Configure>', lambda e: body_label.config(wraplength=max(100, e.width - 24)))

        # Button frame with top and bottom breathing room so buttons never touch the border
        btn_frame = ttk.Frame(card, style='Card.TFrame')
        btn_frame.pack(anchor=tk.W, fill=tk.X, padx=4, pady=(6, 10))

        # Classic buttons with explicit padding to fit cleanly inside the card
        tk.Button(btn_frame, text="Pop out", font=("Helvetica", 9), padx=8, pady=2, command=lambda: self.open_full_viewer(note, refresh_callback)).pack(side=tk.LEFT, padx=(0, 5))

        if is_long_note:
            expand_btn = tk.Button(btn_frame, text="Expand here", font=("Helvetica", 9), padx=8, pady=2)

            def toggle_expand_here():
                expanded_state["expanded"] = not expanded_state["expanded"]
                body_label.config(text=get_card_body_text())
                expand_btn.config(text="Collapse" if expanded_state["expanded"] else "Expand here")
                card.update_idletasks()

            expand_btn.config(command=toggle_expand_here)
            expand_btn.pack(side=tk.LEFT, padx=(0, 5))

        tk.Button(btn_frame, text="Delete", font=("Helvetica", 9), padx=8, pady=2, command=lambda: self.delete_note(note['id'], refresh_callback)).pack(side=tk.LEFT)
        tk.Button(btn_frame, text="Edit", font=("Helvetica", 9), padx=8, pady=2, command=lambda: EditHelper.open_editor(self, note, lambda updated: self.update_note_in_db(updated, refresh_callback))).pack(side=tk.LEFT, padx=(5, 0))

#######################################################
#######################################################
#######################################################
#######################################################
###################### THE SEARCH PAGE FUNCTION
#######################################################
#######################################################
#######################################################
#######################################################


    def show_search_page(self):
        self.clear_content()
        self.load_data()
        ttk.Label(self.content_frame, text="Search Notes", font=("Helvetica", 12, "bold")).pack(anchor=tk.W, pady=(0, 5))

        search_frame = ttk.Frame(self.content_frame)
        search_frame.pack(anchor=tk.N, fill=tk.X, pady=5)
        ttk.Label(search_frame, text="Query:").pack(side=tk.LEFT, padx=(0, 5))
        search_entry = ttk.Entry(search_frame)
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        search_entry.focus_set()

        # Single unified results area that anchors to the top
        results_area = ttk.Frame(self.content_frame)
        results_area.pack(anchor=tk.N, fill=tk.BOTH, expand=True, pady=(5, 0))

        def execute_search():
            for widget in results_area.winfo_children():
                widget.destroy()

            query = search_entry.get().strip()
            if not query:
                ttk.Label(results_area, text="Please enter a search query.").pack(anchor=tk.W, pady=5)
                return

            tokens = query.lower().split()
            matches = []

            for note in self.notes_data:
                full_text = f"{note.get('title', '')} {' '.join(note.get('tags', []))} {note.get('content', '')}".lower()
                score = sum(1 for token in tokens if token in full_text)
                if score > 0: matches.append((score, note))

            matches.sort(key=lambda x: x[0], reverse=True)
            if not matches:
                ttk.Label(results_area, text="No matching notes found.").pack(anchor=tk.W, pady=5)
                return

            canvas = tk.Canvas(results_area, highlightthickness=0)
            scrollbar = ttk.Scrollbar(results_area, orient="vertical", command=canvas.yview)
            scroll_frame = ttk.Frame(canvas, padding=5)

            scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
            canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)

            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")

            ttk.Label(scroll_frame, text=f"Found {len(matches)} matching note(s):", font=("Helvetica", 10, "bold")).pack(anchor=tk.W, pady=(0, 5))

            def do_export_search():
                notes_to_export = [note for score, note in matches]
                counter_str = get_next_counter()
                success, msg = ExportHelper.export_notes(notes_to_export, "search", query, counter_str)
                if success:
                    messagebox.showinfo("Export Successful", msg)
                else:
                    messagebox.showerror("Export Failed", msg)

            ttk.Button(scroll_frame, text="Export these notes", command=do_export_search).pack(anchor=tk.W, pady=(0, 10))

            for score, note in matches:
                self.render_note_card(scroll_frame, note, refresh_callback=execute_search)

        btn_search = ttk.Button(search_frame, text="Search", command=execute_search)
        btn_search.pack(side=tk.RIGHT)
        search_entry.bind("<Return>", lambda event: execute_search())

###################################################
###################################################
###################################################
###################################################
##### SHOW RECENT PAGE FUNCTION
###################################################
###################################################
###################################################
###################################################


    def show_recent_page(self):
        self.clear_content()
        self.load_data()

        ttk.Label(self.content_frame, text="Recent Notes", font=("Helvetica", 12, "bold")).pack(anchor=tk.W, pady=(0, 5))

        if not self.notes_data:
            ttk.Label(self.content_frame, text="No notes found in storage.").pack(anchor=tk.W)
            return

        # Sort notes by date descending (most recent first)
        sorted_notes = sorted(self.notes_data, key=lambda x: x.get('date', ''), reverse=True)

        scroll_frame = self.create_scrollable_card_container()

        for note in sorted_notes[:50]:
            self.render_note_card(scroll_frame, note, refresh_callback=self.show_recent_page)

#################################################
#################################################
#################################################
#################################################
########## show add page function #############
#################################################
#################################################
#################################################
#################################################

    def show_add_page(self):
        if callable(self._add_note_leave_guard):
            if not self._add_note_leave_guard():
                return

        self.clear_content()
        ttk.Label(self.content_frame, text="Add New Note", font=("Helvetica", 12, "bold")).pack(anchor=tk.W, pady=(0, 5))

        form_frame = ttk.Frame(self.content_frame)
        form_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        today_str = datetime.date.today().strftime("%Y-%m-%d")

        ttk.Label(form_frame, text="Date").grid(row=0, column=0, sticky=tk.W, pady=2)
        date_entry = ttk.Entry(form_frame)
        date_entry.insert(0, today_str)
        date_entry.grid(row=0, column=1, sticky=tk.EW, pady=2)

        ttk.Label(form_frame, text="Tags").grid(row=1, column=0, sticky=tk.W, pady=2)
        tags_entry = ttk.Entry(form_frame)
        tags_entry.insert(0, "sort")
        tags_entry.grid(row=1, column=1, sticky=tk.EW, pady=2)

        ttk.Label(form_frame, text="Title").grid(row=2, column=0, sticky=tk.W, pady=2)
        title_entry = ttk.Entry(form_frame)
        title_entry.grid(row=2, column=1, sticky=tk.EW, pady=2)

        ttk.Label(form_frame, text="Note").grid(row=3, column=0, sticky=tk.NW, pady=2)
        content_text = tk.Text(form_frame, wrap=tk.WORD, height=12, undo=True)
        self._current_add_content_text = content_text

        content_text.grid(row=3, column=1, sticky=tk.NSEW, pady=2)
        form_frame.columnconfigure(1, weight=1)

        # Attach right-click context menus to form fields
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
        page_active = {"active": True}

        status_label = ttk.Label(form_frame, text="", font=("Helvetica", 9, "italic"), foreground="#555555")
        status_label.grid(row=4, column=1, sticky=tk.W, pady=(4, 0))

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
                    pady=6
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
        title_entry.bind("<Key>", mark_modified)
        content_text.bind("<Key>", mark_modified)

        def has_draft_activity():
            c_val = content_text.get("1.0", tk.END).strip()
            t_val = title_entry.get().strip()
            g_val = tags_entry.get().strip()
            d_val = date_entry.get().strip()
            non_default_meta = (
                bool(t_val)
                or (g_val and g_val != "sort")
                or (d_val and d_val != today_str)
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

        def save_new_note(silent_empty=False, navigate_after=True):
            date_val = date_entry.get().strip() or today_str
            tags_val = tags_entry.get().strip()
            title_val = title_entry.get().strip()
            content_val = content_text.get("1.0", tk.END).strip()

            if not content_val:
                if not silent_empty:
                    messagebox.showwarning("Validation Error", "Note content cannot be empty.")
                return False

            tags_list = [t.strip() for t in tags_val.replace(",", " ").split() if t.strip()]
            if not tags_list:
                tags_list = ["sort"]

            import time
            if draft_note_id["id"] is None:
                draft_note_id["id"] = f"nt-{int(time.time())}"

            note_record = {
                "id": draft_note_id["id"],
                "date": date_val,
                "primary_tag": tags_list[0],
                "tags": tags_list,
                "title": title_val,
                "content": content_val
            }

            existing_idx = next(
                (i for i, n in enumerate(self.notes_data) if isinstance(n, dict) and n.get("id") == draft_note_id["id"]),
                None
            )
            if existing_idx is not None:
                self.notes_data[existing_idx] = note_record
            else:
                self.notes_data.insert(0, note_record)

            self.save_data()
            has_unsaved_changes["modified"] = False

            saved_msg = format_saved_message(title_val)
            if status_label.winfo_exists():
                status_label.config(text=saved_msg)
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
            ttk.Button(btn_row, text="Yes, Save", command=choose_yes).pack(side=tk.RIGHT)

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
                        messagebox.showwarning("Validation Error", "Note content cannot be empty.")
                        return False
                    page_active["active"] = False
                    self._add_note_leave_guard = None
                    self._current_add_content_text = None
                    stop_add_timers(destroy_toast=True)
                    date_val = date_entry.get().strip() or today_str
                    tags_val = tags_entry.get().strip()
                    title_val = title_entry.get().strip()
                    content_val = content_text.get("1.0", tk.END).strip()
                    tags_list = [t.strip() for t in tags_val.replace(",", " ").split() if t.strip()] or ["sort"]
                    import time
                    if draft_note_id["id"] is None:
                        draft_note_id["id"] = f"nt-{int(time.time())}"
                    note_record = {
                        "id": draft_note_id["id"],
                        "date": date_val,
                        "primary_tag": tags_list[0],
                        "tags": tags_list,
                        "title": title_val,
                        "content": content_val
                    }
                    existing_idx = next(
                        (i for i, n in enumerate(self.notes_data) if isinstance(n, dict) and n.get("id") == draft_note_id["id"]),
                        None
                    )
                    if existing_idx is not None:
                        self.notes_data[existing_idx] = note_record
                    else:
                        self.notes_data.insert(0, note_record)
                    self.save_data()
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
                save_new_note(silent_empty=True, navigate_after=False)
            if autosave_var.get() and page_active["active"] and self.winfo_exists():
                autosave_timer_id["id"] = self.after(15000, autosave_tick)

        def on_autosave_toggle():
            if autosave_timer_id["id"] is not None:
                try:
                    self.after_cancel(autosave_timer_id["id"])
                except Exception:
                    pass
                autosave_timer_id["id"] = None
            if autosave_var.get() and page_active["active"]:
                autosave_timer_id["id"] = self.after(15000, autosave_tick)

        # Add row scaling so the text box stretches nicely
        form_frame.rowconfigure(3, weight=1)

        # Place the save button inside the form grid on row 4 so it never gets pushed off-screen
        btn_frame = ttk.Frame(form_frame)
        btn_frame.grid(row=4, column=1, sticky=tk.E, pady=(10, 0))

        ttk.Checkbutton(
            btn_frame,
            text="Autosave",
            variable=autosave_var,
            command=on_autosave_toggle
        ).pack(side=tk.LEFT, padx=(0, 10))

        save_btn = ttk.Button(btn_frame, text="Save Note", command=lambda: save_new_note(silent_empty=False, navigate_after=True))
        save_btn.pack(side=tk.RIGHT)

        autosave_timer_id["id"] = self.after(15000, autosave_tick)


    def show_ingest_page(self):
        self.clear_content()
        ttk.Label(self.content_frame, text="Ingest Unstructured File", font=("Helvetica", 12, "bold")).pack(anchor=tk.W, pady=(0, 5))
        ttk.Label(self.content_frame, text="Select a plain-text or markdown file containing notes separated by '$$$' or '///'.", wraplength=500).pack(anchor=tk.W, pady=(0, 10))
        status_lbl = ttk.Label(self.content_frame, text="", font=("Helvetica", 10, "italic"))

        def select_and_ingest():
            file_path = filedialog.askopenfilename(title="Select Note Source File", filetypes=[("Text Files", "*.txt"), ("Markdown Files", "*.md"), ("All Files", "*.*")])
            if file_path:
                count, msg = ingest_file(file_path)
                status_lbl.config(text=msg)
                if count > 0: messagebox.showinfo("Ingestion Complete", msg)

        ttk.Button(self.content_frame, text="Browse & Ingest File", command=select_and_ingest).pack(anchor=tk.W, pady=5)
        status_lbl.pack(anchor=tk.W, pady=10)


    ######### TAGS PAGE /// SHOW TAGS PAGE ###########
    def show_tags_page(self):
        self.clear_content()
        self.load_data()
        ttk.Label(self.content_frame, text="Browse Tags", font=("Helvetica", 12, "bold")).pack(anchor=tk.W, pady=(0, 5))

        tag_counts = {}
        for note in self.notes_data:
            for tag in note.get("tags", []):
                tag_counts[tag] = tag_counts.get(tag, 0) + 1

        if not tag_counts:
            ttk.Label(self.content_frame, text="No tags found in storage.").pack(anchor=tk.W)
            return

        sort_bar = ttk.Frame(self.content_frame)
        sort_bar.pack(anchor=tk.W, fill=tk.X, pady=(0, 6))

        ttk.Label(sort_bar, text="Sort by:").pack(side=tk.LEFT, padx=(0, 5))

        sort_mode_var = tk.StringVar(value="Frequency")
        sort_combo = ttk.Combobox(
            sort_bar,
            textvariable=sort_mode_var,
            values=["Frequency", "Alphabetical", "Recency", "Random"],
            width=14,
            state="readonly"
        )
        sort_combo.pack(side=tk.LEFT, padx=(0, 8))

        random_order_ref = {"items": []}
        current_cols_ref = {"cols": 3}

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
            # Default: Frequency (highest count first, then alphabetical)
            return sorted(tag_counts.items(), key=lambda x: (-x[1], x[0].lower()))

        scroll_frame = self.create_scrollable_card_container()

        # Create a container frame for our responsive grid layout
        grid_container = ttk.Frame(scroll_frame)
        grid_container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        def compute_column_count(available_width):
            min_col_width = 125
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

                btn = ttk.Button(grid_container, text=f"{tag} ({count})", command=lambda t=tag: self.filter_notes_by_tag(t))
                btn.grid(row=row_num, column=col_num, padx=4, pady=4, sticky="ew")

            for c in range(cols):
                grid_container.columnconfigure(c, weight=1)

        def on_sort_changed(event=None):
            if sort_mode_var.get() == "Random":
                items = list(tag_counts.items())
                random.shuffle(items)
                random_order_ref["items"] = items
            reshuffle_btn.config(state=tk.NORMAL if sort_mode_var.get() == "Random" else tk.DISABLED)
            render_tag_grid(force=True)

        def do_reshuffle():
            items = list(tag_counts.items())
            random.shuffle(items)
            random_order_ref["items"] = items
            render_tag_grid(force=True)

        reshuffle_btn = ttk.Button(sort_bar, text="Reshuffle", command=do_reshuffle, state=tk.DISABLED)
        reshuffle_btn.pack(side=tk.LEFT)

        sort_combo.bind("<<ComboboxSelected>>", on_sort_changed)
        grid_container.bind("<Configure>", lambda e: render_tag_grid(force=False))

        render_tag_grid(force=True)


#################################################
#################################################
#################################################
############# FILTER NOTES BY TAG ###############
#################################################
#################################################
#################################################


    def filter_notes_by_tag(self, target_tag):
        self.clear_content()
        ttk.Label(self.content_frame, text=f"Notes Tagged: '{target_tag}'", font=("Helvetica", 12, "bold")).pack(anchor=tk.W, pady=(0, 5))
        matching_notes = [n for n in self.notes_data if target_tag in n.get("tags", [])]
        if not matching_notes:
            ttk.Label(self.content_frame, text="No notes found with this tag.").pack(anchor=tk.W)
            return
        scroll_frame = self.create_scrollable_card_container()

        def do_export_tag():
            counter_str = get_next_counter()
            success, msg = ExportHelper.export_notes(matching_notes, "tag", target_tag, counter_str)
            if success:
                messagebox.showinfo("Export Successful", msg)
            else:
                messagebox.showerror("Export Failed", msg)

        ttk.Button(scroll_frame, text="Export these notes", command=do_export_tag).pack(anchor=tk.W, pady=(0, 10))


        for note in matching_notes:
            self.render_note_card(scroll_frame, note, refresh_callback=lambda: self.filter_notes_by_tag(target_tag))

#################################################
#################################################
#################################################
################# SHOW RANDOM PAGE ##############
#################################################
#################################################
#################################################

    def show_random_note(self):
        self.clear_content()
        self.load_data()
        ttk.Label(self.content_frame, text="Random Note", font=("Helvetica", 12, "bold")).pack(anchor=tk.W, pady=(0, 5))
        if not self.notes_data:
            ttk.Label(self.content_frame, text="Storage pool is currently empty.").pack(anchor=tk.W)
            return
        scroll_frame = self.create_scrollable_card_container()
        self.render_note_card(scroll_frame, random.choice(self.notes_data), refresh_callback=self.show_random_note)

#################################################
#################################################
#################################################
### show help page ######
#################################################
#################################################
#################################################


    def show_help_page(self):
        """Displays the card-styled About & Help view via InfoHelper."""
        InfoHelper.show_help_page(self)

#################################################
#################################################
#################################################
#################################################
#################################################
#################################################
### show prefs / show preferences function ######
#################################################
#################################################
#################################################
#################################################
#################################################
#################################################
#################################################


    def show_prefs_page(self):
        self.clear_content()
        settings = load_settings()

        ttk.Label(self.content_frame, text="Preferences", font=("Helvetica", 12, "bold")).pack(anchor=tk.W, pady=(0, 10))

        # Checkbox for visual feedback
        feedback_var = tk.BooleanVar(value=settings.get("visual_feedback", True))
        chk = ttk.Checkbutton(self.content_frame, text="Show visual feedback on Cut / Copy / Paste", variable=feedback_var)
        chk.pack(anchor=tk.W, pady=5)

        # Duration entry frame
        dur_frame = ttk.Frame(self.content_frame)
        dur_frame.pack(anchor=tk.W, pady=5)
        ttk.Label(dur_frame, text="Flash duration (milliseconds):").pack(side=tk.LEFT, padx=(0, 5))

        dur_entry = ttk.Entry(dur_frame, width=10)
        dur_entry.insert(0, str(settings.get("flash_duration", 300)))
        dur_entry.pack(side=tk.LEFT)

        # Inline expand line cap frame
        expand_frame = ttk.Frame(self.content_frame)
        expand_frame.pack(anchor=tk.W, pady=5)
        ttk.Label(expand_frame, text="Inline expand max lines (0 = full note):").pack(side=tk.LEFT, padx=(0, 5))

        expand_entry = ttk.Entry(expand_frame, width=10)
        expand_entry.insert(0, str(settings.get("inline_expand_lines", 25)))
        expand_entry.pack(side=tk.LEFT)

        def save_current_prefs():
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

            updated_settings = {
                "visual_feedback": feedback_var.get(),
                "flash_duration": new_dur,
                "inline_expand_lines": new_expand_lines
            }
            save_settings(updated_settings)
            messagebox.showinfo("Preferences Saved", "Your accessibility preferences have been saved successfully.")

        ttk.Button(self.content_frame, text="Save Preferences", command=save_current_prefs).pack(anchor=tk.W, pady=(15, 10))
        ttk.Label(self.content_frame, text=f"Storage File Path:\n{DATA_FILE}", font=("Helvetica", 9, "italic")).pack(anchor=tk.W, pady=10)


#################################################
#################################################
#################################################
#################################################
#################################################
#################################################
############## quit app function ################
#################################################
#################################################
#################################################
#################################################
#################################################
#################################################
#################################################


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


#################################################
#################################################
#################################################
#################################################
############### restart function ################
#################################################
#################################################
#################################################
#################################################

    def restart_app(self):
        restart_notriage(self)


def main():
    app = NotriageApp()
    app.mainloop()

if __name__ == "__main__":
    main()
