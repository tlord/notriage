import os
import re
import tkinter as tk
from tkinter import ttk
import yaml


CONFIG_DIR = os.path.expanduser("~/.config/notriage")
TAG_ABBREVS_FILE = os.path.join(CONFIG_DIR, "tag_abbrevs.yaml")
AUTO_TAGS_FILE = os.path.join(CONFIG_DIR, "auto_tags.yaml")


class TagHelper:
    """Manages 5-character tag abbreviation mappings, left-padding, tag resolution, and auto-tag rules."""

    DEFAULT_ABBREVS = {
        "california": "usaca",
        "calif": "usaca",
        "thelandoffruitsandnuts": "usaca",
        "connecticut": "usact",
        "tennessee": "usatn",
        "usa": "--usa",
        "food": "-food",
        "zg": "---zg",
    }

    DEFAULT_AUTO_TAGS = {
        "learning": "edu",
        "education": "edu",
        "croatia": "euhr",
        "switzerland": "euch",
        "bizideas": "biz",
        "maryland": "usamd",
        "usamd": "usa",
    }

    @staticmethod
    def is_padded_id_token(raw_tag):
        """Returns True if a tag string looks like a hyphen-padded 5-char ID token (e.g. '-math', '--fam')."""
        s = str(raw_tag or "").strip().lower()
        return bool(re.match(r"^-+[a-z0-9-]{1,4}$", s)) and len(s) == 5

    @staticmethod
    def normalize_code5(raw_code):
        """Normalizes a tag or abbreviation to lowercase and left-pads with '-' to 5 chars."""
        low = str(raw_code or "").strip().lower()
        if not low:
            return "-----"
        cleaned = re.sub(r"[^a-z0-9]", "", low)[:5]
        if not cleaned:
            return "-----"
        return cleaned.rjust(5, "-")

    @classmethod
    def load_abbrevs(cls):
        """Loads tag -> 5-char code mappings from ~/.config/notriage/tag_abbrevs.yaml."""
        os.makedirs(CONFIG_DIR, exist_ok=True)
        if not os.path.exists(TAG_ABBREVS_FILE):
            starter = dict(cls.DEFAULT_ABBREVS)
            cls.save_abbrevs(starter)
            return starter

        try:
            with open(TAG_ABBREVS_FILE, "r", encoding="utf-8") as f:
                loaded = yaml.safe_load(f)
        except Exception:
            return dict(cls.DEFAULT_ABBREVS)

        if not isinstance(loaded, dict):
            return dict(cls.DEFAULT_ABBREVS)

        cleaned_map = {}
        for k, v in loaded.items():
            key_norm = str(k or "").strip().lower()
            if key_norm:
                cleaned_map[key_norm] = cls.normalize_code5(v)
        return cleaned_map

    @staticmethod
    def save_abbrevs(abbrevs_dict):
        """Saves normalized tag -> 5-char code mappings to ~/.config/notriage/tag_abbrevs.yaml."""
        os.makedirs(CONFIG_DIR, exist_ok=True)
        normalized = {}
        for k, v in (abbrevs_dict or {}).items():
            key_norm = str(k or "").strip().lower()
            if key_norm:
                normalized[key_norm] = TagHelper.normalize_code5(v)
        with open(TAG_ABBREVS_FILE, "w", encoding="utf-8") as f:
            yaml.dump(normalized, f, default_flow_style=False, allow_unicode=True)

    @classmethod
    def load_auto_tags(cls):
        """Loads source_tag -> target_tag auto-tag rules from ~/.config/notriage/auto_tags.yaml."""
        os.makedirs(CONFIG_DIR, exist_ok=True)
        if not os.path.exists(AUTO_TAGS_FILE):
            starter = dict(cls.DEFAULT_AUTO_TAGS)
            cls.save_auto_tags(starter)
            return starter

        try:
            with open(AUTO_TAGS_FILE, "r", encoding="utf-8") as f:
                loaded = yaml.safe_load(f)
        except Exception:
            return dict(cls.DEFAULT_AUTO_TAGS)

        if not isinstance(loaded, dict):
            return dict(cls.DEFAULT_AUTO_TAGS)

        cleaned_map = {}
        for k, v in loaded.items():
            src_norm = str(k or "").strip().lower()
            tgt_norm = str(v or "").strip().lower()
            if src_norm and tgt_norm:
                cleaned_map[src_norm] = tgt_norm
        return cleaned_map

    @staticmethod
    def save_auto_tags(auto_tags_dict):
        """Saves normalized source_tag -> target_tag rules to ~/.config/notriage/auto_tags.yaml."""
        os.makedirs(CONFIG_DIR, exist_ok=True)
        normalized = {}
        for k, v in (auto_tags_dict or {}).items():
            src_norm = str(k or "").strip().lower()
            tgt_norm = str(v or "").strip().lower()
            if src_norm and tgt_norm:
                normalized[src_norm] = tgt_norm
        with open(AUTO_TAGS_FILE, "w", encoding="utf-8") as f:
            yaml.dump(normalized, f, default_flow_style=False, allow_unicode=True)

    @staticmethod
    def format_auto_tag_rules_text(auto_tags_dict):
        """Formats a source -> target dictionary into one 'source -> target' rule per line."""
        lines = []
        for src, tgt in (auto_tags_dict or {}).items():
            src_clean = str(src or "").strip().lower()
            tgt_clean = str(tgt or "").strip().lower()
            if src_clean and tgt_clean:
                lines.append(f"{src_clean} -> {tgt_clean}")
        return "\n".join(lines)

    @staticmethod
    def parse_auto_tag_rules_text(raw_text):
        """
        Parses multi-line text containing 'source -> target' rules (also tolerating '=' or whitespace).
        Returns (rules_dict, invalid_lines_list).
        """
        rules = {}
        invalid_lines = []
        for line_num, raw_line in enumerate(str(raw_text or "").splitlines(), start=1):
            stripped = raw_line.strip()
            if not stripped or stripped.startswith("#"):
                continue

            src_raw = None
            tgt_raw = None

            if "->" in stripped:
                parts = stripped.split("->", 1)
                src_raw, tgt_raw = parts[0].strip(), parts[1].strip()
            elif "=" in stripped:
                parts = stripped.split("=", 1)
                src_raw, tgt_raw = parts[0].strip(), parts[1].strip()
            else:
                parts = stripped.split()
                if len(parts) == 2:
                    src_raw, tgt_raw = parts[0].strip(), parts[1].strip()

            src_norm = str(src_raw or "").strip().lower()
            tgt_norm = str(tgt_raw or "").strip().lower()
            if not src_norm or not tgt_norm:
                invalid_lines.append((line_num, stripped))
                continue

            rules[src_norm] = tgt_norm

        return rules, invalid_lines

    @classmethod
    def expand_auto_tags(cls, tags_list, rules_dict=None):
        """
        Returns a deduplicated list of tags with auto-tag chains walked to completion.
        Guards against circular chains using a visited set.
        """
        rules = rules_dict if isinstance(rules_dict, dict) else cls.load_auto_tags()
        result = []
        seen = set()

        def walk(tag_token, active_path):
            clean = str(tag_token or "").strip().lower()
            if not clean:
                return
            if clean not in seen:
                seen.add(clean)
                result.append(clean)
            if clean in active_path:
                return
            next_target = str(rules.get(clean) or "").strip().lower()
            if next_target:
                walk(next_target, active_path | {clean})

        for raw_tag in (tags_list or []):
            walk(raw_tag, set())

        return result

    @staticmethod
    def pick_primary_non_sort_tag(tags):
        """Returns the first non-'sort' tag normalized to lowercase, or None."""
        for t in (tags or []):
            low = str(t).strip().lower()
            if low and low != "sort":
                return low
        return None

    @classmethod
    def _prompt_for_tag5(cls, parent, raw_tag, suggested_code5):
        """Prompts user for a 5-character tag code; returns chosen code5 or None on cancel."""
        win = parent
        if win is None or not hasattr(win, "winfo_exists") or not win.winfo_exists():
            return suggested_code5

        result = {"code5": None}
        dlg = tk.Toplevel(win)
        dlg.title("Tag Abbreviation (5 Characters)")
        dlg.transient(win)
        dlg.grab_set()
        dlg.resizable(False, False)

        frame = ttk.Frame(dlg, padding=16)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            frame,
            text=f"Choose a 5-character code for tag '{raw_tag}':",
            font=("Helvetica", 10, "bold"),
        ).pack(anchor=tk.W, pady=(0, 6))

        ttk.Label(
            frame,
            text="Multiple tags may share the same 5-character code. Short entries are left-padded with '-'.",
            wraplength=360,
            justify=tk.LEFT,
            font=("Helvetica", 9),
        ).pack(anchor=tk.W, pady=(0, 8))

        entry_var = tk.StringVar(value=suggested_code5)
        code_entry = ttk.Entry(frame, textvariable=entry_var, width=14)
        code_entry.pack(anchor=tk.W, pady=(0, 10))
        code_entry.focus_set()
        code_entry.select_range(0, tk.END)

        def on_submit(event=None):
            result["code5"] = cls.normalize_code5(entry_var.get())
            dlg.destroy()

        def on_cancel(event=None):
            result["code5"] = None
            dlg.destroy()

        btn_row = ttk.Frame(frame)
        btn_row.pack(fill=tk.X)
        ttk.Button(btn_row, text="Cancel", command=on_cancel).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btn_row, text="Use Code", command=on_submit).pack(side=tk.RIGHT)

        code_entry.bind("<Return>", on_submit)
        dlg.bind("<Escape>", on_cancel)
        dlg.protocol("WM_DELETE_WINDOW", on_cancel)

        dlg.update_idletasks()
        px = win.winfo_rootx() + max(20, (win.winfo_width() - dlg.winfo_reqwidth()) // 2)
        py = win.winfo_rooty() + max(20, (win.winfo_height() - dlg.winfo_reqheight()) // 2)
        dlg.geometry(f"+{px}+{py}")
        win.wait_window(dlg)
        return result["code5"]

    @classmethod
    def resolve_tag5(cls, tags, parent=None, interactive=False):
        """
        Resolves the 5-character code for the first non-'sort' tag.
        Returns (tag5_code, resolved_source_tag_or_None, was_canceled).
        """
        target_tag = cls.pick_primary_non_sort_tag(tags)
        if not target_tag:
            return "-----", None, False

        abbrevs = cls.load_abbrevs()
        if target_tag in abbrevs:
            code5 = cls.normalize_code5(abbrevs[target_tag])
            return code5, target_tag, False

        default_code5 = cls.normalize_code5(target_tag)
        if interactive:
            chosen = cls._prompt_for_tag5(parent, target_tag, default_code5)
            if chosen is None:
                return default_code5, target_tag, True
            abbrevs[target_tag] = chosen
            cls.save_abbrevs(abbrevs)
            return chosen, target_tag, False

        abbrevs[target_tag] = default_code5
        cls.save_abbrevs(abbrevs)
        return default_code5, target_tag, False

    @classmethod
    def append_resolved_tag_if_needed(cls, tags_list, code5):
        """Returns normalized clean tags without appending 5-char hyphen-padded ID codes."""
        return [str(t).strip().lower() for t in (tags_list or []) if str(t).strip()]
