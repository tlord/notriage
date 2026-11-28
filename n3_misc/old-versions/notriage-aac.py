#!/usr/bin/env bash
# Header Prefatory Block
# Base Name: notriage
# Version: 0.0.2 (aad)
# Functional Summary: Python/Tkinter GUI application for ingesting, categorizing, search-indexing, and browsing unstructured plain-text notes.
# Dependencies: python3, python3-tk, pyyaml (pip install pyyaml / pacman -S python-yaml)
# Preflight Manifest:
#   - Execution Target: CachyOS / Arch Linux (Python 3.10+)
#   - Data Storage: ~/.config/notriage/notes.yaml
#   - Config Storage: ~/.config/notriage/config.yaml
#   - Crash Logs: ~/.config/notriage/logs/
#
# About/FAQ:
#   Notriage ingests raw notes from text/markdown files separated by '$$$' or '///', parses loose date formats and tags,
#   and provides a structured Tkinter interface using high-contrast card frames, persistent note viewers, and deletion support.
#
# --- Python Executable Wrapper ---
""":"
exec python3 "$0" "$@"
"""

import sys
import os
import re
import glob
import random
import datetime
import traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# --- Dependency Check ---
try:
    import yaml
except ImportError:
    print("[ERROR] Missing required library 'pyyaml'. Install via 'pacman -S python-yaml' or 'pip install pyyaml'.")
    sys.exit(1)

# --- Path & Config Constants ---
APP_NAME = "Notriage"
APP_VERSION = "0.0.1"
APP_COUNTER = "aad"
CONFIG_DIR = os.path.expanduser("~/.config/notriage")
DATA_FILE = os.path.join(CONFIG_DIR, "notes.yaml")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.yaml")
LOG_DIR = os.path.join(CONFIG_DIR, "logs")

os.makedirs(CONFIG_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

# --- Global Counter Initialization ---
USAGE_COUNTER_FILE = os.path.join(CONFIG_DIR, "counter.txt")

def get_next_counter():
    """Generates a 5-place alphabetic counter (aaaaa to zzzzz)."""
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

# --- Exception Handler & Crash Logging ---
def crash_handler(exctype, value, tb):
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = os.path.join(LOG_DIR, f"crash_{timestamp}.log")
    with open(log_path, "w") as f:
        f.write(f"Notriage Crash Log - Version {APP_VERSION} ({APP_COUNTER})\n")
        f.write(f"Timestamp: {datetime.datetime.now().isoformat()}\n")
        f.write("=" * 60 + "\n")
        traceback.print_exception(exctype, value, tb, file=f)

    print(f"\n[CRITICAL ERROR] Notriage encountered an unexpected issue and must close.")
    print(f"Error details: {value}")
    print(f"Crash log written to: {log_path}\n")
    sys.exit(1)

sys.excepthook = crash_handler

# --- Shorthand Dictionary for Display Expansion ---
SHORTHAND_DICT = {
    "w/": "with",
    "w/o": "without",
    "b/t": "between",
    "ppl": "people",
    "psn": "person",
    "n": "and",
    "ZG": "Zagreb",
    "HR": "Croatia",
    "pct": "percent",
    "tf": "therefore",
    "hhold": "household",
    "lang": "language",
}

def expand_shorthand(text):
    """Expands designated shorthand tokens in text for display."""
    words = text.split()
    expanded = [SHORTHAND_DICT.get(w, w) for w in words]
    return " ".join(expanded)

# --- Date Parser ---
def parse_date_string(date_str):
    """Parses loose date strings into ISO format or placeholders, handling commas."""
    if not date_str or not date_str.strip():
        return "YYYY-MM-DD", False

    # Strip commas and extra whitespace for robust matching
    clean_str = re.sub(r'[,]', '', date_str).strip()

    if re.match(r'^(20\d{2}|YYYY|20Y{2}|202Y)-(MM|\d{2})-(DD|\d{2})$', clean_str, re.IGNORECASE):
        return clean_str.upper(), True

    match_six = re.match(r'^(\d{2})[./-]?(\d{2})[./-]?(\d{2})$', clean_str)
    if match_six:
        yy, mm, dd = match_six.groups()
        return f"20{yy}-{mm}-{dd}", True

    match_iso = re.match(r'^(\d{4})[./-]?(\d{2})[./-]?(\d{2})$', clean_str)
    if match_iso:
        yyyy, mm, dd = match_iso.groups()
        return f"{yyyy}-{mm}-{dd}", True

    for fmt in ("%b %d %Y", "%b %d %y", "%d %b %Y", "%d %b %y"):
        try:
            dt = datetime.datetime.strptime(clean_str, fmt)
            return dt.strftime("%Y-%m-%d"), True
        except ValueError:
            pass

    return "YYYY-MM-DD", False

# --- Note Generator ID ---
def generate_note_id(content, date_str):
    """Generates unique ID: nt-YYYYMMDD-HHMM-first12chars-aaaaa"""
    now = datetime.datetime.utcnow()
    utc_hhmm = now.strftime("%H%M")

    clean_date = date_str.replace("-", "")
    if len(clean_date) != 8 or not clean_date.isdigit():
        clean_date = now.strftime("%Y%m%d")

    words = re.findall(r'\b[a-zA-Z0-9]+\b', content)
    filtered_words = [w for w in words if w.lower() not in {'the', 'a', 'an'}]
    key_phrase = "".join(filtered_words)[:12]
    if not key_phrase:
        key_phrase = "NoteContent"

    counter_str = get_next_counter()
    return f"nt-{clean_date}-{utc_hhmm}-{key_phrase}-{counter_str}"

# --- Note Parsing Engine ---
def parse_note_chunk(chunk):
    """Parses a single raw note block into structured fields."""
    lines = [line.strip() for line in chunk.strip().splitlines() if line.strip()]
    if not lines:
        return None

    if lines[0] == "-30-" or "#30#" in lines[0]:
        return None

    lines = [l for l in lines if not l.startswith("###")]
    if not lines:
        return None

    date_str = "YYYY-MM-DD"
    is_dated = False
    tags = []
    title = ""

    idx = 0
    possible_date, date_valid = parse_date_string(lines[idx])
    if date_valid:
        date_str = possible_date
        is_dated = True
        idx += 1

    if idx < len(lines):
        raw_tags = re.split(r'[,/;\s]+', lines[idx])
        valid_tags = [t.strip().lower() for t in raw_tags if re.match(r'^[a-zA-Z0-9_-]+$', t.strip())]
        if valid_tags and not lines[idx].startswith('"'):
            tags = valid_tags
            idx += 1

    if not tags:
        tags = ["sort"]

    if date_str != "YYYY-MM-DD":
        parts = date_str.split("-")
        if len(parts) >= 1 and parts[0] != "YYYY":
            tags.append(parts[0])
        if len(parts) >= 2 and parts[1] != "MM":
            tags.append(f"{parts[0]}-{parts[1]}")
        if len(parts) == 3 and parts[2] != "DD":
            tags.append(date_str)

    if idx < len(lines) and lines[idx].startswith('"') and lines[idx].endswith('"'):
        title = lines[idx][1:-1]
        idx += 1

    content_lines = lines[idx:]
    content = "\n".join(content_lines).strip()

    if not content:
        return None

    if not is_dated:
        today_iso = datetime.date.today().strftime("%Y-%m-%d")
        content = f"(entered {today_iso}; original note undated)\n" + content

    note_id = generate_note_id(content, date_str)
    primary_tag = tags[0] if tags else "sort"

    return {
        "id": note_id,
        "date": date_str,
        "primary_tag": primary_tag,
        "tags": list(dict.fromkeys(tags)),
        "title": title if title else "(No title provided)",
        "content": content,
        "created_at": datetime.datetime.now().isoformat()
    }

def ingest_file(file_path):
    """Ingests a source file, extracts notes, and appends header to source file."""
    if not os.path.exists(file_path):
        return 0, "File does not exist."

    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        raw_text = f.read()

    if "-30-" in raw_text:
        raw_text = raw_text.split("-30-")[0]
    if "#30#" in raw_text:
        raw_text = raw_text.split("#30#")[0]

    chunks = re.split(r'(?m)^(?:\$\$\$|///).*$', raw_text)

    parsed_notes = []
    for chunk in chunks:
        if chunk.strip():
            note = parse_note_chunk(chunk)
            if note:
                parsed_notes.append(note)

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
    notice = f"\n# Note: the contents of this file have been added to Notriage as of {today_iso}\n"
    try:
        with open(file_path, "a", encoding="utf-8") as f:
            f.write(notice)
    except Exception:
        pass

    return len(parsed_notes), f"Successfully ingested {len(parsed_notes)} notes from {os.path.basename(file_path)}."

# --- Main Application GUI Class ---
class NotriageApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Notriage — Note & Data Organizing Utility")
        self.geometry("900x650")
        self.minsize(800, 520)

        # Configure high-contrast styling for card frames
        style = ttk.Style()
        style.theme_use('default')
        style.configure('Card.TFrame', background='#ffffff', relief='solid', borderwidth=1)
        style.configure('CardHeader.TLabel', background='#ffffff', font=("Helvetica", 10, "bold"))
        style.configure('CardMeta.TLabel', background='#ffffff', font=("Helvetica", 8, "italic"), foreground='#555555')
        style.configure('CardBody.TLabel', background='#ffffff', font=("Helvetica", 9), foreground='#111111')

        self.expand_shorthand_var = tk.BooleanVar(value=False)
        self.notes_data = []

        self.load_data()
        self.setup_ui()

    def load_data(self):
        """Loads notes from YAML storage."""
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, "r", encoding="utf-8") as f:
                    self.notes_data = yaml.safe_load(f) or []
            except Exception:
                self.notes_data = []
        else:
            self.notes_data = []

    def save_data(self):
        """Saves current notes list to YAML storage."""
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            yaml.dump(self.notes_data, f, default_flow_style=False, allow_unicode=True)

    def setup_ui(self):
        """Builds main frame with numeric navigation menu and dynamic content notebook."""
        header_frame = ttk.Frame(self, padding=10)
        header_frame.pack(side=tk.TOP, fill=tk.X)

        title_label = ttk.Label(
            header_frame,
            text=f"Notriage — Note & Data Organizing Utility (v{APP_VERSION})",
            font=("Helvetica", 14, "bold")
        )
        title_label.pack(side=tk.LEFT)

        run_label = ttk.Label(
            header_frame,
            text=f"Run counter: {APP_COUNTER}",
            font=("Helvetica", 10, "italic")
        )
        run_label.pack(side=tk.RIGHT)

        separator = ttk.Separator(self, orient=tk.HORIZONTAL)
        separator.pack(fill=tk.X, padx=10, pady=2)

        main_container = ttk.Frame(self, padding=10)
        main_container.pack(fill=tk.BOTH, expand=True)

        nav_frame = ttk.Frame(main_container, width=200, padding=5)
        nav_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))

        self.content_frame = ttk.Frame(main_container, padding=5)
        self.content_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        menu_items = [
            ("[1] Search notes", self.show_search_page),
            ("[2] See recent notes", self.show_recent_page),
            ("[3] Add a note", self.show_add_page),
            ("[4] Ingest file", self.show_ingest_page),
            ("[5] Browse tags", self.show_tags_page),
            ("[6] See random", self.show_random_note),
            ("[7] About & Help", self.show_help_page),
            ("[8] Set preferences", self.show_prefs_page),
            ("[9] Quit", self.quit_app)
        ]

        menu_title = ttk.Label(nav_frame, text="Main Menu", font=("Helvetica", 11, "bold"))
        menu_title.pack(anchor=tk.W, pady=(0, 10))

        for label, command in menu_items:
            btn = ttk.Button(nav_frame, text=label, command=command)
            btn.pack(fill=tk.X, pady=2)

        for idx, (_, command) in enumerate(menu_items, start=1):
            self.bind(str(idx), lambda event, cmd=command: cmd())

        self.show_recent_page()

    def clear_content(self):
        """Clears content pane before rendering new page."""
        for widget in self.content_frame.winfo_children():
            widget.destroy()

    def create_scrollable_card_container(self):
        """Creates a modern scrollable canvas container for card frames."""
        container = ttk.Frame(self.content_frame)
        container.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(container, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas, padding=5)

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        return scrollable_frame

    def delete_note(self, note_id, refresh_callback=None):
        """Deletes a note by ID after confirmation and refreshes view."""
        if messagebox.askyesno("Confirm Deletion", f"Are you sure you want to delete note {note_id}?"):
            self.load_data()
            self.notes_data = [n for n in self.notes_data if n.get('id') != note_id]
            self.save_data()
            messagebox.showinfo("Deleted", f"Note {note_id} has been deleted.")
            if refresh_callback:
                refresh_callback()
            else:
                self.show_recent_page()

    def open_full_viewer(self, note, refresh_callback=None):
        """Opens an isolated reader viewer window with options to read, export, or delete."""
        top = tk.Toplevel(self)
        top.title(f"Note Viewer — {note['id']}")
        top.geometry("750x550")

        display_content = note['content']
        if self.expand_shorthand_var.get():
            display_content = expand_shorthand(display_content)

        top_bar = ttk.Frame(top, padding=8)
        top_bar.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(top_bar, text=f"ID: {note['id']}", font=("Helvetica", 9, "bold")).pack(side=tk.LEFT)

        def do_delete():
            top.destroy()
            self.delete_note(note['id'], refresh_callback)

        btn_del = ttk.Button(top_bar, text="Delete Note", command=do_delete)
        btn_del.pack(side=tk.RIGHT)

        txt = tk.Text(top, wrap=tk.WORD, padx=10, pady=10)
        txt.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        txt.insert(tk.END, f"Date: {note['date']}\n")
        txt.insert(tk.END, f"Title: {note.get('title', '(No title provided)')}\n")
        txt.insert(tk.END, f"Tags: {', '.join(note.get('tags', []))}\n")
        txt.insert(tk.END, "=" * 60 + "\n\n")
        txt.insert(tk.END, display_content)
        txt.config(state=tk.DISABLED)

    def render_note_card(self, parent_frame, note, refresh_callback=None):
        """Renders an individual high-contrast card frame with breathing room and action buttons."""
        card = ttk.Frame(parent_frame, style='Card.TFrame', padding=12)
        card.pack(fill=tk.X, pady=6, padx=4)

        header_str = f"[{note['date']}]  {note.get('title', '(No title provided)')}"
        header_lbl = ttk.Label(card, text=header_str, style='CardHeader.TLabel')
        header_lbl.pack(anchor=tk.W, pady=(0, 2))

        meta_str = f"ID: {note['id']}  |  Primary Tag: {note['primary_tag']}  |  Tags: {', '.join(note.get('tags', []))}"
        meta_lbl = ttk.Label(card, text=meta_str, style='CardMeta.TLabel')
        meta_lbl.pack(anchor=tk.W, pady=(0, 6))

        display_content = note['content']
        if self.expand_shorthand_var.get():
            display_content = expand_shorthand(display_content)

        lines = display_content.splitlines()
        is_truncated = len(lines) > 10
        preview_lines = lines[:10]
        preview_text = "\n".join(preview_lines)
        if is_truncated:
            preview_text += "\n[... truncated (exceeds 10 lines) ...]"

        content_lbl = ttk.Label(card, text=preview_text, wraplength=620, justify=tk.LEFT, style='CardBody.TLabel')
        content_lbl.pack(anchor=tk.W, pady=(2, 8))

        btn_frame = ttk.Frame(card, style='Card.TFrame')
        btn_frame.pack(anchor=tk.W, fill=tk.X)

        btn_read = ttk.Button(btn_frame, text="Read full note", command=lambda: self.open_full_viewer(note, refresh_callback))
        btn_read.pack(side=tk.LEFT, padx=(0, 5))

        btn_del = ttk.Button(btn_frame, text="Delete", command=lambda: self.delete_note(note['id'], refresh_callback))
        btn_del.pack(side=tk.LEFT)

    def show_search_page(self):
        self.clear_content()
        self.load_data()

        lbl = ttk.Label(self.content_frame, text="Search Notes", font=("Helvetica", 12, "bold"))
        lbl.pack(anchor=tk.W, pady=(0, 5))

        search_frame = ttk.Frame(self.content_frame)
        search_frame.pack(fill=tk.X, pady=5)

        ttk.Label(search_frame, text="Query:").pack(side=tk.LEFT, padx=(0, 5))
        search_entry = ttk.Entry(search_frame)
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        search_entry.focus_set()

        results_container_frame = ttk.Frame(self.content_frame)
        results_container_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        def execute_search():
            for widget in results_container_frame.winfo_children():
                widget.destroy()

            query = search_entry.get().strip()
            if not query:
                ttk.Label(results_container_frame, text="Please enter a search query.").pack(anchor=tk.W)
                return

            tokens = query.lower().split()
            matches = []

            for note in self.notes_data:
                content = note.get("content", "").lower()
                title = note.get("title", "").lower()
                tags = " ".join(note.get("tags", [])).lower()
                full_text = f"{title} {tags} {content}"

                score = sum(1 for token in tokens if token in full_text)
                if score > 0:
                    matches.append((score, note))

            matches.sort(key=lambda x: x[0], reverse=True)

            if not matches:
                ttk.Label(results_container_frame, text="No matching notes found.").pack(anchor=tk.W)
                return

            scroll_frame = ttk.Frame(results_container_frame)
            scroll_frame.pack(fill=tk.BOTH, expand=True)

            canvas = tk.Canvas(scroll_frame, highlightthickness=0)
            scrollbar = ttk.Scrollbar(scroll_frame, orient="vertical", command=canvas.yview)
            inner_frame = ttk.Frame(canvas, padding=5)

            inner_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
            canvas.create_window((0, 0), window=inner_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)

            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")

            header_info = ttk.Label(inner_frame, text=f"Found {len(matches)} matching note(s):", font=("Helvetica", 10, "bold"))
            header_info.pack(anchor=tk.W, pady=(0, 5))

            for score, note in matches:
                self.render_note_card(inner_frame, note, refresh_callback=execute_search)

        btn_search = ttk.Button(search_frame, text="Search", command=execute_search)
        btn_search.pack(side=tk.RIGHT)
        search_entry.bind("<Return>", lambda event: execute_search())

    def show_recent_page(self):
        self.clear_content()
        self.load_data()

        lbl = ttk.Label(self.content_frame, text="Recent Notes", font=("Helvetica", 12, "bold"))
        lbl.pack(anchor=tk.W, pady=(0, 5))

        info_lbl = ttk.Label(
            self.content_frame,
            text="Displaying recent entries in storage pool using high-contrast card layouts.",
            font=("Helvetica", 9, "italic")
        )
        info_lbl.pack(anchor=tk.W, pady=(0, 5))

        if not self.notes_data:
            ttk.Label(self.content_frame, text="No notes currently stored in pool.").pack(anchor=tk.W, pady=10)
            return

        scroll_frame = self.create_scrollable_card_container()
        sorted_notes = sorted(self.notes_data, key=lambda x: x.get('created_at', ''), reverse=True)

        for note in sorted_notes[:10]:
            self.render_note_card(scroll_frame, note, refresh_callback=self.show_recent_page)

    def show_add_page(self):
        self.clear_content()

        lbl = ttk.Label(self.content_frame, text="Add New Note", font=("Helvetica", 12, "bold"))
        lbl.pack(anchor=tk.W, pady=(0, 5))

        form_frame = ttk.Frame(self.content_frame)
        form_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        ttk.Label(form_frame, text="Date (YYYY-MM-DD):").grid(row=0, column=0, sticky=tk.W, pady=2)
        date_entry = ttk.Entry(form_frame)
        date_entry.insert(0, datetime.date.today().strftime("%Y-%m-%d"))
        date_entry.grid(row=0, column=1, fill=tk.X, sticky=tk.EW, pady=2)

        ttk.Label(form_frame, text="Tags (space/comma separated):").grid(row=1, column=0, sticky=tk.W, pady=2)
        tags_entry = ttk.Entry(form_frame)
        tags_entry.insert(0, "sort")
        tags_entry.grid(row=1, column=1, fill=tk.X, sticky=tk.EW, pady=2)

        ttk.Label(form_frame, text="Title (optional):").grid(row=2, column=0, sticky=tk.W, pady=2)
        title_entry = ttk.Entry(form_frame)
        title_entry.grid(row=2, column=1, fill=tk.X, sticky=tk.EW, pady=2)

        ttk.Label(form_frame, text="Note Content:").grid(row=3, column=0, sticky=tk.NW, pady=2)
        content_text = tk.Text(form_frame, wrap=tk.WORD, height=12)
        content_text.grid(row=3, column=1, fill=tk.BOTH, expand=True, pady=2)

        form_frame.columnconfigure(1, weight=1)

        def save_note():
            date_val = date_entry.get().strip()
            raw_tags = tags_entry.get().strip()
            title_val = title_entry.get().strip()
            content_val = content_text.get("1.0", tk.END).strip()

            if not content_val:
                messagebox.showwarning("Warning", "Note content cannot be empty.")
                return

            parsed_date, _ = parse_date_string(date_val)
            tag_list = [t.strip().lower() for t in re.split(r'[,/;\s]+', raw_tags) if t.strip()]
            if not tag_list:
                tag_list = ["sort"]

            note_id = generate_note_id(content_val, parsed_date)
            new_note = {
                "id": note_id,
                "date": parsed_date,
                "primary_tag": tag_list[0],
                "tags": tag_list,
                "title": title_val if title_val else "(No title provided)",
                "content": content_val,
                "created_at": datetime.datetime.now().isoformat()
            }

            self.load_data()
            self.notes_data.append(new_note)
            self.save_data()

            messagebox.showinfo("Success", f"Note saved successfully!\nID: {note_id}")
            self.show_recent_page()

        btn_save = ttk.Button(form_frame, text="Save Note", command=save_note)
        btn_save.grid(row=4, column=1, sticky=tk.E, pady=10)

    def show_ingest_page(self):
        self.clear_content()

        lbl = ttk.Label(self.content_frame, text="Ingest Unstructured File", font=("Helvetica", 12, "bold"))
        lbl.pack(anchor=tk.W, pady=(0, 5))

        desc = ttk.Label(
            self.content_frame,
            text="Select a plain-text or markdown file containing notes separated by '$$$' or '///'.",
            wraplength=500
        )
        desc.pack(anchor=tk.W, pady=(0, 10))

        status_lbl = ttk.Label(self.content_frame, text="", font=("Helvetica", 10, "italic"))

        def select_and_ingest():
            file_path = filedialog.askopenfilename(
                title="Select Note Source File",
                filetypes=[("Text Files", "*.txt"), ("Markdown Files", "*.md"), ("All Files", "*.*")]
            )
            if file_path:
                count, msg = ingest_file(file_path)
                status_lbl.config(text=msg)
                if count > 0:
                    messagebox.showinfo("Ingestion Complete", msg)

        btn_browse = ttk.Button(self.content_frame, text="Browse & Ingest File", command=select_and_ingest)
        btn_browse.pack(anchor=tk.W, pady=5)

        status_lbl.pack(anchor=tk.W, pady=10)

    def show_tags_page(self):
        self.clear_content()
        self.load_data()

        lbl = ttk.Label(self.content_frame, text="Browse Tags", font=("Helvetica", 12, "bold"))
        lbl.pack(anchor=tk.W, pady=(0, 5))

        tag_counts = {}
        for note in self.notes_data:
            for tag in note.get("tags", []):
                tag_counts[tag] = tag_counts.get(tag, 0) + 1

        if not tag_counts:
            ttk.Label(self.content_frame, text="No tags found in storage.").pack(anchor=tk.W)
            return

        scroll_frame = self.create_scrollable_card_container()

        for tag, count in sorted(tag_counts.items(), key=lambda x: x[1], reverse=True):
            tag_card = ttk.Frame(scroll_frame, padding=8)
            tag_card.pack(fill=tk.X, pady=4, padx=4)

            btn_tag = ttk.Button(
                tag_card,
                text=f"tag: {tag} ({count} notes)",
                command=lambda t=tag: self.filter_notes_by_tag(t)
            )
            btn_tag.pack(anchor=tk.W)

    def filter_notes_by_tag(self, target_tag):
        """Displays notes matching a specific selected tag using card frames."""
        self.clear_content()

        lbl = ttk.Label(self.content_frame, text=f"Notes Tagged: '{target_tag}'", font=("Helvetica", 12, "bold"))
        lbl.pack(anchor=tk.W, pady=(0, 5))

        matching_notes = [n for n in self.notes_data if target_tag in n.get("tags", [])]

        if not matching_notes:
            ttk.Label(self.content_frame, text="No notes found with this tag.").pack(anchor=tk.W)
            return

        scroll_frame = self.create_scrollable_card_container()
        for note in matching_notes:
            self.render_note_card(scroll_frame, note, refresh_callback=lambda: self.filter_notes_by_tag(target_tag))

    def show_random_note(self):
        self.clear_content()
        self.load_data()

        lbl = ttk.Label(self.content_frame, text="Random Note", font=("Helvetica", 12, "bold"))
        lbl.pack(anchor=tk.W, pady=(0, 5))

        if not self.notes_data:
            ttk.Label(self.content_frame, text="Storage pool is currently empty.").pack(anchor=tk.W)
            return

        note = random.choice(self.notes_data)
        scroll_frame = self.create_scrollable_card_container()
        self.render_note_card(scroll_frame, note, refresh_callback=self.show_random_note)

    def show_help_page(self):
        self.clear_content()

        lbl = ttk.Label(self.content_frame, text="About & Help", font=("Helvetica", 12, "bold"))
        lbl.pack(anchor=tk.W, pady=(0, 5))

        help_text = tk.Text(self.content_frame, wrap=tk.WORD)
        help_text.pack(fill=tk.BOTH, expand=True, pady=5)

        about_content = (
            "ABOUT NOTRIAGE\n"
            "==============\n"
            "Notriage ingests raw, unstructured notes from plain-text or markdown files,\n"
            "normalizes dates and tags, and stores them in a clean human-readable YAML database.\n"
            "Designed for low-friction brain dumps and effortless retrieval.\n\n"
            "INGESTION FORMAT GUIDELINES\n"
            "=====================================\n"
            "1. Separators: Separate individual notes within a source file using lines containing exclusively '$$$' or '///'.\n"
            "2. Structure:\n"
            "   $$$\n"
            "   Oct 15, 2026                 <-- Optional loose date (commas handled cleanly)\n"
            "   hhold misc food              <-- Optional tags\n"
            "   \"Title of Note\"              <-- Optional title in quotes\n\n"
            "   Body text follows here...\n\n"
            "3. Special Markers:\n"
            "   - Lines starting with '###' are comments and are ignored.\n"
            "   - Adding '-30-' ends file reading.\n"
        )
        help_text.insert(tk.END, about_content)
        help_text.config(state=tk.DISABLED)

    def show_prefs_page(self):
        self.clear_content()

        lbl = ttk.Label(self.content_frame, text="Preferences", font=("Helvetica", 12, "bold"))
        lbl.pack(anchor=tk.W, pady=(0, 10))

        chk = ttk.Checkbutton(
            self.content_frame,
            text="Expand designated shorthand on display (e.g., w/ -> with, ZG -> Zagreb)",
            variable=self.expand_shorthand_var
        )
        chk.pack(anchor=tk.W, pady=5)

        lbl_storage = ttk.Label(
            self.content_frame,
            text=f"Storage File Path:\n{DATA_FILE}",
            font=("Helvetica", 9, "italic")
        )
        lbl_storage.pack(anchor=tk.W, pady=15)

    def quit_app(self):
        if messagebox.askokcancel("Quit Notriage", "Are you sure you want to exit Notriage?"):
            print(f"\n[NOTRIAGE EXIT] Session closed cleanly.")
            print(f"Notes storage file saved at: {DATA_FILE}")
            print(f"Run counter: {APP_COUNTER}\n")
            self.destroy()

if __name__ == "__main__":
    app = NotriageApp()
    app.mainloop()

# Footer Closing Block
# Timestamp: 2026-10-30 15:00:00
# Version: 0.0.1
# Base Name: notriage
# Changelog:
#   - 0.0.2 (aad): Added high-contrast white card frames against grey background, fixed loose date parsing with commas (e.g. 'Oct 15, 2026'), added persistent 'Read full note' and 'Delete' actions on all cards, and implemented note deletion support.
