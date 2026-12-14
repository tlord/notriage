# name=flag_helper.py
import os
import re
import tkinter as tk
from tkinter import ttk
import yaml


CONFIG_DIR = os.path.expanduser("~/.config/notriage")
COLOR_FLAGS_FILE = os.path.join(CONFIG_DIR, "color_flags.yaml")
CATEGORIES_FILE = os.path.join(CONFIG_DIR, "categories.yaml")
CATEGORY_COUNTS_FILE = os.path.join(CONFIG_DIR, "category_counts.yaml")

DEFAULT_CATEGORY_SLUG = "catgry0"
UNSET_CATEGORY_LABEL = "Unset (default)"

VALID_SIZES = ("10x10", "12x12", "16x16")
VALID_PLACEMENTS = ("above_buttons", "above_header")

DEFAULT_PALETTE = [
    ("red", "#c62828"),
    ("coral", "#d84315"),
    ("orange", "#ef6c00"),
    ("amber", "#d97706"),
    ("gold", "#b7950b"),
    ("olive", "#7c8414"),
    ("chartreuse", "#558b2f"),
    ("green", "#2e7d32"),
    ("emerald", "#1b7a5a"),
    ("teal", "#00796b"),
    ("cyan", "#00838f"),
    ("sky", "#0277bd"),
    ("blue", "#1565c0"),
    ("indigo", "#283593"),
    ("violet", "#5e35b1"),
    ("magenta", "#ad1457"),
    ("rose", "#c2185b"),
    ("puce", "#8d4e63"),
    ("brown", "#6d4c41"),
    ("slate", "#455a64"),
]

DEFAULT_CATEGORIES = [
    {
        "slug": "burning",
        "label": "Urgent / high-priority",
        "color": "red",
        "reserved": False,
        "suggested_tags": ["urgent", "priority", "todo", "today", "deadline"],
    },
    {
        "slug": "journal",
        "label": "Ideas & journals",
        "color": "gold",
        "reserved": False,
        "suggested_tags": ["journal", "idea", "ideas", "reflection", "thoughts"],
    },
    {
        "slug": "edibles",
        "label": "Food & dining",
        "color": "amber",
        "reserved": False,
        "suggested_tags": ["food", "recipe", "dining", "cooking", "restaurant"],
    },
    {
        "slug": "scutwrk",
        "label": "Civic & legal",
        "color": "brown",
        "reserved": False,
        "suggested_tags": ["legal", "civic", "taxes", "contract", "admin"],
    },
    {
        "slug": "finance",
        "label": "Money & commerce",
        "color": "green",
        "reserved": False,
        "suggested_tags": ["money", "finance", "budget", "invoice", "shopping"],
    },
    {
        "slug": "scimath",
        "label": "Science & math",
        "color": "chartreuse",
        "reserved": False,
        "suggested_tags": ["science", "math", "physics", "data", "research"],
    },
    {
        "slug": "humants",
        "label": "Humanities etc",
        "color": "yellow",
        "reserved": False,
        "suggested_tags": ["history", "philosophy", "language", "humanities", "ethics"],
    },
    {
        "slug": "slfimprv",
        "label": "Self-improvement",
        "color": "aqua",
        "reserved": False,
        "suggested_tags": ["health", "fitness", "habits", "learning", "wellness"],
    },
    {
        "slug": "locatns",
        "label": "Places & travel",
        "color": "sky",
        "reserved": False,
        "suggested_tags": ["travel", "place", "trip", "city", "map"],
    },
    {
        "slug": "tchnlgy",
        "label": "Tech & software",
        "color": "indigo",
        "reserved": False,
        "suggested_tags": ["tech", "software", "code", "linux", "python"],
    },
    {
        "slug": "matcult",
        "label": "Material culture",
        "color": "magenta",
        "reserved": False,
        "suggested_tags": ["gear", "tools", "objects", "craft", "design"],
    },
    {
        "slug": "famfrnd",
        "label": "Family & friends",
        "color": "rose",
        "reserved": False,
        "suggested_tags": ["family", "friends", "relatives", "kids", "home"],
    },
    {
        "slug": "culture",
        "label": "Culture & media",
        "color": "violet",
        "reserved": False,
        "suggested_tags": ["culture", "book", "movie", "music", "art"],
    },
    {
        "slug": "practal",
        "label": "Practical info",
        "color": "slate",
        "reserved": False,
        "suggested_tags": ["howto", "reference", "info", "manual", "tips"],
    },
    {
        "slug": "miscell",
        "label": "Miscellaneous & sundry",
        "color": "teal",
        "reserved": False,
        "suggested_tags": ["misc", "sundry", "other", "random"],
    },
    {
        "slug": "puce",
        "label": "Reserved (puce)",
        "color": "puce",
        "reserved": True,
        "suggested_tags": [],
    },
    {
        "slug": "black",
        "label": "Reserved (black)",
        "color": "black",
        "reserved": True,
        "suggested_tags": [],
    },
    {
        "slug": "white",
        "label": "Reserved (white)",
        "color": "white",
        "reserved": True,
        "suggested_tags": [],
    },
]

LEGACY_LABEL_UPDATES = {
    "Urgent & high-priority": "Urgent / high-priority",
    "Ideas & journaling": "Ideas & journals",
}

HEX_PATTERN = re.compile(r"^#[0-9a-fA-F]{6}$")


class FlagHelper:
    """Manages ordered color flag palette, category taxonomy, tag-to-color mappings, counts, and swatch rendering."""

    @staticmethod
    def normalize_slug(raw_slug):
        cleaned = re.sub(r"[^a-z0-9]", "", str(raw_slug or "").strip().lower())
        return cleaned or DEFAULT_CATEGORY_SLUG

    @classmethod
    def default_categories(cls):
        return [
            {
                "slug": item["slug"],
                "label": item["label"],
                "color": item["color"],
                "reserved": bool(item.get("reserved", False)),
                "suggested_tags": list(item.get("suggested_tags", [])),
            }
            for item in DEFAULT_CATEGORIES
        ]

    @classmethod
    def load_categories(cls):
        """Loads category definitions from ~/.config/notriage/categories.yaml, seeding defaults if missing."""
        os.makedirs(CONFIG_DIR, exist_ok=True)
        defaults = cls.default_categories()
        if not os.path.exists(CATEGORIES_FILE):
            cls.save_categories(defaults)
            return defaults

        try:
            with open(CATEGORIES_FILE, "r", encoding="utf-8") as f:
                loaded = yaml.safe_load(f)
        except Exception:
            return defaults

        raw_list = loaded.get("categories") if isinstance(loaded, dict) else loaded
        if not isinstance(raw_list, list) or not raw_list:
            return defaults

        out = []
        seen = set()
        needs_resave = False
        for entry in raw_list:
            if not isinstance(entry, dict):
                continue
            slug = cls.normalize_slug(entry.get("slug") or entry.get("key") or entry.get("id"))
            if not slug or slug == DEFAULT_CATEGORY_SLUG or slug in seen:
                continue
            label = str(entry.get("label") or entry.get("name") or slug).strip()
            if label in LEGACY_LABEL_UPDATES:
                label = LEGACY_LABEL_UPDATES[label]
                needs_resave = True
            color = str(entry.get("color") or "").strip().lower()
            reserved = bool(entry.get("reserved", False))
            raw_tags = entry.get("suggested_tags")
            s_tags = [str(t).strip().lower() for t in raw_tags if str(t).strip()] if isinstance(raw_tags, list) else []
            out.append({
                "slug": slug,
                "label": label,
                "color": color,
                "reserved": reserved,
                "suggested_tags": s_tags,
            })
            seen.add(slug)

        if not out:
            return defaults
        if needs_resave:
            cls.save_categories(out)
        return out

    @classmethod
    def save_categories(cls, categories_list):
        """Writes category definitions to ~/.config/notriage/categories.yaml."""
        os.makedirs(CONFIG_DIR, exist_ok=True)
        clean_list = []
        for entry in (categories_list or []):
            if not isinstance(entry, dict):
                continue
            slug = cls.normalize_slug(entry.get("slug") or entry.get("key") or entry.get("id"))
            if slug == DEFAULT_CATEGORY_SLUG:
                continue
            clean_list.append({
                "slug": slug,
                "label": str(entry.get("label") or entry.get("name") or slug).strip(),
                "color": str(entry.get("color") or "").strip().lower(),
                "reserved": bool(entry.get("reserved", False)),
                "suggested_tags": [
                    str(t).strip().lower()
                    for t in (entry.get("suggested_tags") or [])
                    if str(t).strip()
                ],
            })
        doc = {
            "default_unset_slug": DEFAULT_CATEGORY_SLUG,
            "categories": clean_list,
        }
        with open(CATEGORIES_FILE, "w", encoding="utf-8") as f:
            yaml.dump(doc, f, default_flow_style=False, allow_unicode=True, sort_keys=False)

    @classmethod
    def compute_category_counts(cls, notes_list, categories=None):
        """Counts notes per normalized category slug."""
        cats = categories if isinstance(categories, list) else cls.load_categories()
        counts = {DEFAULT_CATEGORY_SLUG: 0}
        for c_item in cats:
            slug = str(c_item.get("slug") or "").strip().lower()
            if slug:
                counts[slug] = 0

        for note in (notes_list or []):
            if not isinstance(note, dict):
                continue
            slug = cls.normalize_note_category(note.get("category"), categories=cats)
            counts[slug] = int(counts.get(slug, 0)) + 1

        return counts

    @classmethod
    def save_category_counts(cls, counts_dict):
        """Persists category counts to ~/.config/notriage/category_counts.yaml."""
        os.makedirs(CONFIG_DIR, exist_ok=True)
        clean = {}
        for k, v in (counts_dict or {}).items():
            slug = cls.normalize_slug(k)
            try:
                clean[slug] = max(0, int(v))
            except Exception:
                clean[slug] = 0
        if DEFAULT_CATEGORY_SLUG not in clean:
            clean[DEFAULT_CATEGORY_SLUG] = 0
        with open(CATEGORY_COUNTS_FILE, "w", encoding="utf-8") as f:
            yaml.dump({"counts": clean}, f, default_flow_style=False, allow_unicode=True, sort_keys=False)

    @classmethod
    def load_category_counts(cls, notes_fallback=None, categories=None):
        """Loads persisted category counts from disk, computing and saving if absent."""
        cats = categories if isinstance(categories, list) else cls.load_categories()
        os.makedirs(CONFIG_DIR, exist_ok=True)

        if not os.path.exists(CATEGORY_COUNTS_FILE):
            computed = cls.compute_category_counts(notes_fallback or [], categories=cats)
            cls.save_category_counts(computed)
            return computed

        try:
            with open(CATEGORY_COUNTS_FILE, "r", encoding="utf-8") as f:
                loaded = yaml.safe_load(f)
        except Exception:
            computed = cls.compute_category_counts(notes_fallback or [], categories=cats)
            return computed

        raw_counts = loaded.get("counts") if isinstance(loaded, dict) else loaded
        if not isinstance(raw_counts, dict):
            computed = cls.compute_category_counts(notes_fallback or [], categories=cats)
            return computed

        out = {DEFAULT_CATEGORY_SLUG: 0}
        for c_item in cats:
            slug = str(c_item.get("slug") or "").strip().lower()
            if slug:
                out[slug] = 0

        for k, v in raw_counts.items():
            slug = cls.normalize_slug(k)
            try:
                out[slug] = max(0, int(v))
            except Exception:
                out[slug] = 0

        return out

    @classmethod
    def increment_category_count(cls, category_slug, delta=1, categories=None):
        """Increments (or adjusts by delta) the persisted count for category_slug."""
        slug = cls.normalize_note_category(category_slug, categories=categories)
        counts = cls.load_category_counts(categories=categories)
        counts[slug] = max(0, int(counts.get(slug, 0)) + int(delta))
        cls.save_category_counts(counts)
        return counts

    @classmethod
    def format_category_choice_label(cls, label, count=None):
        """Formats category menu items cleanly without a redundant 'Category:' prefix."""
        clean_label = str(label or "").strip() or UNSET_CATEGORY_LABEL
        if count is None:
            return clean_label
        try:
            cnt_int = max(0, int(count))
        except Exception:
            cnt_int = 0
        return f"{clean_label} ({cnt_int:,})"

    @classmethod
    def get_selectable_categories(cls, categories=None, include_reserved=False):
        cats = categories if isinstance(categories, list) else cls.load_categories()
        if include_reserved:
            return list(cats)
        return [c for c in cats if not c.get("reserved", False)]

    @classmethod
    def get_category_by_slug(cls, slug, categories=None):
        norm = str(slug or "").strip().lower()
        if not norm or norm == DEFAULT_CATEGORY_SLUG:
            return None
        cats = categories if isinstance(categories, list) else cls.load_categories()
        for c in cats:
            if str(c.get("slug", "")).strip().lower() == norm:
                return c
        return None

    @classmethod
    def get_category_by_label(cls, label, categories=None):
        target = str(label or "").strip().lower()
        if not target:
            return None
        cats = categories if isinstance(categories, list) else cls.load_categories()
        for c in cats:
            if str(c.get("label", "")).strip().lower() == target:
                return c
        return None

    @classmethod
    def normalize_note_category(cls, raw_category, categories=None):
        """Returns normalized category slug (or 'catgry0' if unset/blank)."""
        val = str(raw_category or "").strip()
        if not val or val.lower() in (
            DEFAULT_CATEGORY_SLUG,
            UNSET_CATEGORY_LABEL.lower(),
            "unset",
            "none",
            "(none)",
            "(unset)",
        ):
            return DEFAULT_CATEGORY_SLUG
        if val in LEGACY_LABEL_UPDATES:
            val = LEGACY_LABEL_UPDATES[val]
        by_label = cls.get_category_by_label(val, categories=categories)
        if by_label:
            return str(by_label["slug"]).strip().lower()
        low = val.lower()
        by_slug = cls.get_category_by_slug(low, categories=categories)
        if by_slug:
            return str(by_slug["slug"]).strip().lower()
        return cls.normalize_slug(low)

    @classmethod
    def resolve_note_category_color(cls, note_or_category, cfg=None, categories=None):
        """Returns color name for the note's category if set and present in palette, else None."""
        if isinstance(note_or_category, dict):
            raw_cat = note_or_category.get("category")
        else:
            raw_cat = note_or_category
        slug = cls.normalize_note_category(raw_cat, categories=categories)
        if slug == DEFAULT_CATEGORY_SLUG:
            return None
        cat_obj = cls.get_category_by_slug(slug, categories=categories)
        if not cat_obj:
            return None
        col_name = str(cat_obj.get("color") or "").strip().lower()
        hex_map = cls.palette_hex_map(cfg)
        return col_name if col_name in hex_map else None

    @staticmethod
    def default_config():
        return {
            "enabled": True,
            "placement": "above_buttons",
            "size": "10x10",
            "palette": [{"name": name, "hex": hex_val} for name, hex_val in DEFAULT_PALETTE],
            "tag_colors": {},
        }

    @staticmethod
    def normalize_hex(raw_hex, fallback="#000000"):
        s = str(raw_hex or "").strip()
        if not s.startswith("#") and re.match(r"^[0-9a-fA-F]{6}$", s):
            s = "#" + s
        if HEX_PATTERN.match(s):
            return s.lower()
        return fallback

    @classmethod
    def load_config(cls):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        cfg = cls.default_config()
        if not os.path.exists(COLOR_FLAGS_FILE):
            cls.save_config(cfg)
            return cfg

        try:
            with open(COLOR_FLAGS_FILE, "r", encoding="utf-8") as f:
                loaded = yaml.safe_load(f)
        except Exception:
            return cfg

        if not isinstance(loaded, dict):
            return cfg

        cfg["enabled"] = bool(loaded.get("enabled", True))

        placement = str(loaded.get("placement", "above_buttons")).strip()
        cfg["placement"] = placement if placement in VALID_PLACEMENTS else "above_buttons"

        size = str(loaded.get("size", "10x10")).strip()
        cfg["size"] = size if size in VALID_SIZES else "10x10"

        default_map = dict(DEFAULT_PALETTE)
        raw_palette = loaded.get("palette")
        ordered_palette = []
        seen_names = set()

        if isinstance(raw_palette, list):
            for entry in raw_palette:
                if isinstance(entry, dict):
                    cname = str(entry.get("name", "")).strip().lower()
                    if cname and cname not in seen_names:
                        fb = default_map.get(cname, "#666666")
                        ordered_palette.append({"name": cname, "hex": cls.normalize_hex(entry.get("hex"), fb)})
                        seen_names.add(cname)

        for cname, fb_hex in DEFAULT_PALETTE:
            if cname not in seen_names:
                ordered_palette.append({"name": cname, "hex": fb_hex})
                seen_names.add(cname)

        cfg["palette"] = ordered_palette

        valid_names = {item["name"] for item in cfg["palette"]}
        raw_tag_colors = loaded.get("tag_colors")
        cleaned_tag_colors = {}
        if isinstance(raw_tag_colors, dict):
            for tag_k, col_v in raw_tag_colors.items():
                t_norm = str(tag_k or "").strip().lower()
                c_norm = str(col_v or "").strip().lower()
                if t_norm and c_norm in valid_names:
                    cleaned_tag_colors[t_norm] = c_norm
        cfg["tag_colors"] = cleaned_tag_colors

        return cfg

    @classmethod
    def save_config(cls, cfg_dict):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        base = cls.default_config()
        if isinstance(cfg_dict, dict):
            base["enabled"] = bool(cfg_dict.get("enabled", True))
            placement = str(cfg_dict.get("placement", "above_buttons")).strip()
            base["placement"] = placement if placement in VALID_PLACEMENTS else "above_buttons"
            size = str(cfg_dict.get("size", "10x10")).strip()
            base["size"] = size if size in VALID_SIZES else "10x10"

            default_map = dict(DEFAULT_PALETTE)
            raw_palette = cfg_dict.get("palette")
            cleaned_palette = []
            seen = set()
            if isinstance(raw_palette, list):
                for item in raw_palette:
                    if isinstance(item, dict):
                        cname = str(item.get("name", "")).strip().lower()
                        if cname and cname not in seen:
                            fb = default_map.get(cname, "#666666")
                            cleaned_palette.append({"name": cname, "hex": cls.normalize_hex(item.get("hex"), fb)})
                            seen.add(cname)
            for cname, fb_hex in DEFAULT_PALETTE:
                if cname not in seen:
                    cleaned_palette.append({"name": cname, "hex": fb_hex})
                    seen.add(cname)
            base["palette"] = cleaned_palette

            valid_names = {item["name"] for item in base["palette"]}
            raw_tc = cfg_dict.get("tag_colors")
            tc_out = {}
            if isinstance(raw_tc, dict):
                for k, v in raw_tc.items():
                    tk = str(k or "").strip().lower()
                    cv = str(v or "").strip().lower()
                    if tk and cv in valid_names:
                        tc_out[tk] = cv
            base["tag_colors"] = tc_out

        with open(COLOR_FLAGS_FILE, "w", encoding="utf-8") as f:
            yaml.dump(base, f, default_flow_style=False, allow_unicode=True, sort_keys=False)

    @classmethod
    def palette_order_map(cls, cfg=None):
        config = cfg if isinstance(cfg, dict) else cls.load_config()
        return {item["name"]: idx for idx, item in enumerate(config.get("palette", []))}

    @classmethod
    def palette_hex_map(cls, cfg=None):
        config = cfg if isinstance(cfg, dict) else cls.load_config()
        return {item["name"]: item["hex"] for item in config.get("palette", [])}

    @classmethod
    def parse_valid_flag_tag(cls, raw_tag, cfg=None):
        s = str(raw_tag or "").strip().lower()
        if not s.startswith("flag-"):
            return None
        color_name = s[5:].strip()
        if not color_name:
            return None
        hex_map = cls.palette_hex_map(cfg)
        return color_name if color_name in hex_map else None

    @classmethod
    def is_valid_flag_tag(cls, raw_tag, cfg=None):
        return cls.parse_valid_flag_tag(raw_tag, cfg=cfg) is not None

    @classmethod
    def strip_valid_flag_tags(cls, tags_list, cfg=None):
        config = cfg if isinstance(cfg, dict) else cls.load_config()
        return [t for t in (tags_list or []) if not cls.is_valid_flag_tag(t, cfg=config)]

    @classmethod
    def resolve_note_color_names(cls, note_or_tags, cfg=None):
        config = cfg if isinstance(cfg, dict) else cls.load_config()
        if isinstance(note_or_tags, dict):
            tags = note_or_tags.get("tags", [])
        else:
            tags = note_or_tags or []

        order_map = cls.palette_order_map(config)
        tag_colors = config.get("tag_colors", {})
        matched = set()

        for raw_tag in tags:
            t_norm = str(raw_tag or "").strip().lower()
            if not t_norm:
                continue
            valid_flag_col = cls.parse_valid_flag_tag(t_norm, cfg=config)
            if valid_flag_col and valid_flag_col in order_map:
                matched.add(valid_flag_col)
            mapped_col = tag_colors.get(t_norm)
            if mapped_col and mapped_col in order_map:
                matched.add(mapped_col)

        return sorted(matched, key=lambda c: order_map[c])

    @classmethod
    def size_pixels(cls, size_str=None, cfg=None):
        config = cfg if isinstance(cfg, dict) else cls.load_config()
        raw_sz = size_str or config.get("size", "10x10")
        try:
            parts = str(raw_sz).lower().split("x")
            px = int(parts[0])
            return px if px in (10, 12, 16) else 10
        except Exception:
            return 10

    @classmethod
    def create_swatch_canvas(cls, parent, color_name=None, size_str=None, cfg=None, bg="#ffffff"):
        config = cfg if isinstance(cfg, dict) else cls.load_config()
        hex_map = cls.palette_hex_map(config)
        px = cls.size_pixels(size_str, cfg=config)

        if color_name and str(color_name).lower() in hex_map:
            fill_hex = hex_map[str(color_name).lower()]
            outline_hex = fill_hex
        else:
            fill_hex = "#ffffff"
            outline_hex = "#000000"

        canvas = tk.Canvas(
            parent,
            width=px,
            height=px,
            bg=bg,
            highlightthickness=0,
            bd=0,
        )
        canvas.create_rectangle(0, 0, px - 1, px - 1, fill=fill_hex, outline=outline_hex, width=1)
        return canvas

    @classmethod
    def render_note_flag_row(cls, parent_frame, note, cfg=None):
        config = cfg if isinstance(cfg, dict) else cls.load_config()
        if not config.get("enabled", True):
            return None
        categories = cls.load_categories()
        cat_color = cls.resolve_note_category_color(note, cfg=config, categories=categories) if isinstance(note, dict) else None
        tag_colors = cls.resolve_note_color_names(note, cfg=config)

        if not cat_color and not tag_colors:
            return None

        row = tk.Frame(parent_frame, bg="#ffffff")
        if cat_color:
            sw = cls.create_swatch_canvas(row, color_name=cat_color, size_str=config.get("size"), cfg=config, bg="#ffffff")
            sw.pack(side=tk.LEFT, padx=(0, 6 if tag_colors else 0))

        for idx, cname in enumerate(tag_colors):
            sw = cls.create_swatch_canvas(row, color_name=cname, size_str=config.get("size"), cfg=config, bg="#ffffff")
            sw.pack(side=tk.LEFT, padx=(0, 3 if idx < len(tag_colors) - 1 else 0))
        return row

    @classmethod
    def open_assign_flag_dialog(cls, parent, tag_name, on_saved=None):
        win = parent
        cfg = cls.load_config()
        t_norm = str(tag_name or "").strip().lower()
        current_color = cfg.get("tag_colors", {}).get(t_norm, "")
        palette = cfg.get("palette", [])
        hex_map = cls.palette_hex_map(cfg)

        dlg = tk.Toplevel(win)
        dlg.title(f"Color flag — {t_norm}")
        dlg.transient(win)
        dlg.grab_set()
        dlg.resizable(False, False)

        frame = ttk.Frame(dlg, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text=f"Assign color flag for tag '{t_norm}':", font=("Helvetica", 10, "bold")).pack(anchor=tk.W, pady=(0, 8))

        options = ["(none — white default)"] + [item["name"] for item in palette]
        selected_var = tk.StringVar(value=current_color if current_color in hex_map else "(none — white default)")

        preview_row = ttk.Frame(frame)
        preview_row.pack(anchor=tk.W, pady=(0, 8))
        ttk.Label(preview_row, text="Preview:").pack(side=tk.LEFT, padx=(0, 6))
        preview_holder = ttk.Frame(preview_row)
        preview_holder.pack(side=tk.LEFT)

        def refresh_preview(*_):
            for child in preview_holder.winfo_children():
                child.destroy()
            val = selected_var.get()
            col_arg = None if val.startswith("(none") else val
            sw = cls.create_swatch_canvas(preview_holder, color_name=col_arg, size_str="16x16", cfg=cfg)
            sw.pack(side=tk.LEFT)

        combo = ttk.Combobox(frame, textvariable=selected_var, values=options, state="readonly", width=24)
        combo.pack(anchor=tk.W, pady=(0, 10))
        combo.bind("<<ComboboxSelected>>", refresh_preview)
        refresh_preview()

        def do_save():
            updated_cfg = cls.load_config()
            tc = dict(updated_cfg.get("tag_colors", {}))
            chosen = selected_var.get()
            if chosen.startswith("(none"):
                tc.pop(t_norm, None)
            else:
                tc[t_norm] = chosen
            updated_cfg["tag_colors"] = tc
            cls.save_config(updated_cfg)
            dlg.destroy()
            if callable(on_saved):
                on_saved()

        btn_row = ttk.Frame(frame)
        btn_row.pack(fill=tk.X)
        ttk.Button(btn_row, text="Cancel", command=dlg.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btn_row, text="Save", command=do_save).pack(side=tk.RIGHT)

        dlg.update_idletasks()
        px = win.winfo_rootx() + max(20, (win.winfo_width() - dlg.winfo_reqwidth()) // 2)
        py = win.winfo_rooty() + max(20, (win.winfo_height() - dlg.winfo_reqheight()) // 2)
        dlg.geometry(f"+{px}+{py}")
        win.wait_window(dlg)


### updated approx. UTC: 2026-12-10, 21:14 (Texas time: 2026-12-10, 03:14 PM)
