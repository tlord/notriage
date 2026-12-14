# name=search_helper.py
import difflib
import random
import tkinter as tk
from tkinter import ttk
from tkinter import messagebox

from flag_helper import FlagHelper, DEFAULT_CATEGORY_SLUG, UNSET_CATEGORY_LABEL

PAGE_SIZE = 25


class SearchHelper:
    @staticmethod
    def _singularize(word: str) -> str:
        """Simple zero-dependency singular normalization for plural wiggle room."""
        w = word.lower().strip()
        if len(w) <= 3:
            return w
        if w.endswith("ies") and len(w) > 4:
            return w[:-3] + "y"
        if w.endswith(("ches", "shes", "sses", "xes", "zes")) and len(w) > 4:
            return w[:-2]
        if w.endswith("s") and not w.endswith(("ss", "us", "is")):
            return w[:-1]
        return w

    @staticmethod
    def _score_tag_match(query: str, tag: str) -> float:
        """
        Scores how well a tag matches the user's query (higher is better; 0 = no match).
        Supports exact matches, plural/singular variants, substrings, and close spellings.
        """
        q = query.lower().strip()
        t = tag.lower().strip()
        if not q or not t:
            return 0.0

        tokens = [tok for tok in q.replace(",", " ").split() if tok]
        if not tokens:
            return 0.0

        best_score = 0.0
        for tok in tokens:
            tok_sing = SearchHelper._singularize(tok)
            tag_sing = SearchHelper._singularize(t)

            if tok == t:
                best_score = max(best_score, 100.0)
            elif tok_sing == tag_sing:
                best_score = max(best_score, 90.0)
            elif t.startswith(tok) or t.startswith(tok_sing):
                best_score = max(best_score, 80.0)
            elif tok in t or (len(tok_sing) >= 3 and tok_sing in t):
                best_score = max(best_score, 70.0)
            else:
                ratio_raw = difflib.SequenceMatcher(None, tok, t).ratio()
                ratio_sing = difflib.SequenceMatcher(None, tok_sing, tag_sing).ratio()
                sim = max(ratio_raw, ratio_sing)
                if sim >= 0.72:
                    best_score = max(best_score, round(sim * 65.0, 2))

        return best_score

    @staticmethod
    def _build_category_entries(app_instance):
        """Returns ordered list of dicts: {slug, base_label, count, menu_label}."""
        selectable_cats = FlagHelper.get_selectable_categories()
        counts = FlagHelper.load_category_counts(
            notes_fallback=getattr(app_instance, "notes_data", []),
            categories=selectable_cats,
        )

        entries = []
        unset_cnt = int(counts.get(DEFAULT_CATEGORY_SLUG, 0))
        entries.append({
            "slug": DEFAULT_CATEGORY_SLUG,
            "base_label": UNSET_CATEGORY_LABEL,
            "count": unset_cnt,
            "menu_label": FlagHelper.format_category_choice_label(UNSET_CATEGORY_LABEL, unset_cnt),
        })

        for c_item in selectable_cats:
            slug = str(c_item.get("slug") or "").strip().lower()
            base_lbl = str(c_item.get("label") or slug).strip()
            cnt = int(counts.get(slug, 0))
            entries.append({
                "slug": slug,
                "base_label": base_lbl,
                "count": cnt,
                "menu_label": FlagHelper.format_category_choice_label(base_lbl, cnt),
            })

        return entries

    @staticmethod
    def show_search_page(app_instance, initial_mode="notes"):
        app_instance.clear_content()
        app_instance.load_data()

        category_entries = SearchHelper._build_category_entries(app_instance)
        state = {
            "mode": initial_mode,
            "category_slug": category_entries[0]["slug"] if category_entries else DEFAULT_CATEGORY_SLUG,
            "category_base_label": category_entries[0]["base_label"] if category_entries else UNSET_CATEGORY_LABEL,
            "category_open": False,
        }

        header_label = ttk.Label(
            app_instance.content_frame,
            text="Search",
            font=("Helvetica", 12, "bold"),
        )
        header_label.pack(anchor=tk.W, pady=(0, 6))

        mode_bar = ttk.Frame(app_instance.content_frame)
        mode_bar.pack(anchor=tk.W, fill=tk.X, pady=(0, 6))

        search_frame = ttk.Frame(app_instance.content_frame)
        search_frame.pack(anchor=tk.N, fill=tk.X, pady=4)
        query_lbl = ttk.Label(search_frame, text="Query:")
        query_lbl.pack(side=tk.LEFT, padx=(0, 6))
        search_entry = ttk.Entry(search_frame)
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))

        results_area = ttk.Frame(app_instance.content_frame)
        results_area.pack(anchor=tk.N, fill=tk.BOTH, expand=True, pady=(4, 0))

        mode_buttons = {}
        cat_menu_holder = {"button": None, "menu": None}

        def update_mode_button_styles():
            for key, btn in mode_buttons.items():
                if key == state["mode"]:
                    btn.config(relief=tk.SUNKEN, bg="#d9e8f5", font=("Helvetica", 9, "bold"))
                else:
                    btn.config(relief=tk.RAISED, bg="#f0f0f0", font=("Helvetica", 9))

        def populate_category_menu():
            menu = cat_menu_holder["menu"]
            if menu is None:
                return
            menu.delete(0, tk.END)
            refreshed = SearchHelper._build_category_entries(app_instance)
            for item in refreshed:
                menu.add_command(
                    label=item["menu_label"],
                    command=lambda slug=item["slug"], blbl=item["base_label"]: select_category_and_search(slug, blbl),
                )

        def select_category_and_search(slug, base_label):
            state["mode"] = "category"
            state["category_open"] = True
            state["category_slug"] = slug
            state["category_base_label"] = base_label
            search_frame.pack_forget()
            update_mode_button_styles()
            execute_search()

        def toggle_or_open_category_menu(event=None):
            btn = cat_menu_holder["button"]
            menu = cat_menu_holder["menu"]
            if btn is None or menu is None:
                return "break"

            # Clicking "Show notes by category" while already expanded collapses the category list.
            if state["mode"] == "category" and state["category_open"]:
                state["category_open"] = False
                state["mode"] = "notes"
                update_mode_button_styles()
                for widget in results_area.winfo_children():
                    widget.destroy()
                if not search_frame.winfo_manager():
                    search_frame.pack(anchor=tk.N, fill=tk.X, pady=4, before=results_area)
                query_lbl.config(text="Query:")
                search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
                btn_search.pack(side=tk.RIGHT)
                search_entry.focus_set()
                return "break"

            populate_category_menu()
            btn.update_idletasks()
            x_pos = btn.winfo_rootx()
            y_pos = btn.winfo_rooty() + btn.winfo_height()
            try:
                menu.tk_popup(x_pos, y_pos)
            finally:
                menu.grab_release()
            return "break"

        def show_random_in_search():
            state["mode"] = "random"
            state["category_open"] = False
            update_mode_button_styles()
            search_frame.pack_forget()
            for widget in results_area.winfo_children():
                widget.destroy()

            if not app_instance.notes_data:
                ttk.Label(results_area, text="Storage pool is currently empty.").pack(anchor=tk.W, pady=5)
                return

            canvas = tk.Canvas(results_area, highlightthickness=0)
            scrollbar = ttk.Scrollbar(results_area, orient="vertical", command=canvas.yview)
            scroll_frame = ttk.Frame(canvas, padding=5)
            scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
            canvas_win = canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
            canvas.bind("<Configure>", lambda e: canvas.itemconfig(canvas_win, width=e.width))
            canvas.configure(yscrollcommand=scrollbar.set)
            canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

            chosen = random.choice(app_instance.notes_data)
            app_instance.render_note_card(scroll_frame, chosen, refresh_callback=show_random_in_search)

        def execute_search():
            for widget in results_area.winfo_children():
                widget.destroy()

            if state["mode"] == "category":
                target_slug = state["category_slug"]
                chosen_label = state["category_base_label"]
                matches = [
                    n for n in app_instance.notes_data
                    if isinstance(n, dict) and FlagHelper.normalize_note_category(n.get("category")) == target_slug
                ]
                if not matches:
                    ttk.Label(results_area, text=f"No notes found in '{chosen_label}'.").pack(anchor=tk.W, pady=5)
                    return

                total_matches = len(matches)
                page_state = {"offset": 0}

                bottom_bar = ttk.Frame(results_area)
                bottom_bar.pack(side=tk.BOTTOM, fill=tk.X, pady=(8, 0))

                export_btn = ttk.Button(bottom_bar, text="Export")
                export_btn.pack(side=tk.LEFT)

                next_btn = ttk.Button(bottom_bar, text="Next 25")
                prev_btn = ttk.Button(bottom_bar, text="Previous 25")

                canvas = tk.Canvas(results_area, highlightthickness=0)
                scrollbar = ttk.Scrollbar(results_area, orient="vertical", command=canvas.yview)
                scroll_frame = ttk.Frame(canvas, padding=5)

                scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
                canvas_win = canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
                canvas.bind("<Configure>", lambda e: canvas.itemconfig(canvas_win, width=e.width))
                canvas.configure(yscrollcommand=scrollbar.set)

                canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
                scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

                def do_export_category():
                    from notriage import get_next_counter
                    from export_helper import ExportHelper
                    counter_str = get_next_counter()
                    success, msg = ExportHelper.export_notes(matches, "category", target_slug, counter_str)
                    if success:
                        messagebox.showinfo("Export successful", msg)
                    else:
                        messagebox.showerror("Export failed", msg)

                export_btn.config(command=do_export_category)

                def render_page():
                    for child in scroll_frame.winfo_children():
                        child.destroy()

                    start_idx = page_state["offset"]
                    end_idx = min(total_matches, start_idx + PAGE_SIZE)
                    batch = matches[start_idx:end_idx]

                    for note in batch:
                        app_instance.render_note_card(scroll_frame, note, refresh_callback=execute_search)

                    next_btn.pack_forget()
                    prev_btn.pack_forget()

                    if end_idx < total_matches:
                        next_btn.config(command=lambda: go_to_offset(end_idx))
                        next_btn.pack(side=tk.RIGHT)

                    if start_idx > 0:
                        prev_btn.config(command=lambda: go_to_offset(max(0, start_idx - PAGE_SIZE)))
                        prev_btn.pack(side=tk.RIGHT, padx=(0, 6))

                    canvas.yview_moveto(0.0)

                def go_to_offset(new_offset):
                    page_state["offset"] = max(0, min(new_offset, max(0, total_matches - 1)))
                    render_page()

                render_page()
                return

            query = search_entry.get().strip()
            if not query:
                prompt_msg = (
                    "Please enter a search query (searches dates, titles, tags, and content)."
                    if state["mode"] == "notes"
                    else "Please enter a tag query (supports plurals and close spellings)."
                )
                ttk.Label(results_area, text=prompt_msg).pack(anchor=tk.W, pady=5)
                return

            if state["mode"] == "tags":
                flag_cfg = FlagHelper.load_config()
                tag_counts = {}
                for note in app_instance.notes_data:
                    for tag in note.get("tags", []):
                        if not FlagHelper.is_valid_flag_tag(tag, cfg=flag_cfg):
                            tag_counts[tag] = tag_counts.get(tag, 0) + 1

                if not tag_counts:
                    ttk.Label(results_area, text="No tags found in storage.").pack(anchor=tk.W, pady=5)
                    return

                scored_tags = []
                for tag, count in tag_counts.items():
                    score = SearchHelper._score_tag_match(query, tag)
                    if score > 0:
                        scored_tags.append((score, count, tag))

                scored_tags.sort(key=lambda item: (-item[0], -item[1], item[2].lower()))

                if not scored_tags:
                    ttk.Label(results_area, text=f"No matching tags found for '{query}'.").pack(anchor=tk.W, pady=5)
                    return

                ttk.Label(
                    results_area,
                    text=f"Found {len(scored_tags)} matching tag(s) (click a tag to view its notes):",
                    font=("Helvetica", 10, "bold"),
                ).pack(anchor=tk.W, pady=(0, 6))

                canvas = tk.Canvas(results_area, highlightthickness=0)
                scrollbar = ttk.Scrollbar(results_area, orient="vertical", command=canvas.yview)
                scroll_frame = ttk.Frame(canvas, padding=5)
                scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
                canvas_win = canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
                canvas.bind("<Configure>", lambda e: canvas.itemconfig(canvas_win, width=e.width))
                canvas.configure(yscrollcommand=scrollbar.set)
                canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
                scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

                grid_container = ttk.Frame(scroll_frame)
                grid_container.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

                cols = 3
                for index, (score, count, tag) in enumerate(scored_tags):
                    row_num = index // cols
                    col_num = index % cols
                    btn = ttk.Button(
                        grid_container,
                        text=f"{tag} ({count})",
                        command=lambda t=tag: app_instance.filter_notes_by_tag(t),
                    )
                    btn.grid(row=row_num, column=col_num, padx=4, pady=4, sticky="ew")

                for c in range(cols):
                    grid_container.columnconfigure(c, weight=1)
                return

            tokens = query.lower().split()
            matches = []

            for note in app_instance.notes_data:
                full_text = (
                    f"{note.get('date', '')} "
                    f"{note.get('title', '')} "
                    f"{' '.join(note.get('tags', []))} "
                    f"{note.get('disposition', '')} "
                    f"{note.get('content', '')}"
                ).lower()
                score = sum(1 for token in tokens if token in full_text)
                if score > 0:
                    matches.append((score, note))

            matches.sort(key=lambda x: x[0], reverse=True)
            if not matches:
                ttk.Label(results_area, text="No matching notes found.").pack(anchor=tk.W, pady=5)
                return

            bottom_bar = ttk.Frame(results_area)
            bottom_bar.pack(side=tk.BOTTOM, fill=tk.X, pady=(8, 0))

            def do_export_search():
                from notriage import get_next_counter
                from export_helper import ExportHelper
                notes_to_export = [note for score, note in matches]
                counter_str = get_next_counter()
                success, msg = ExportHelper.export_notes(notes_to_export, "search", query, counter_str)
                if success:
                    messagebox.showinfo("Export successful", msg)
                else:
                    messagebox.showerror("Export failed", msg)

            ttk.Button(bottom_bar, text="Export", command=do_export_search).pack(side=tk.LEFT)

            canvas = tk.Canvas(results_area, highlightthickness=0)
            scrollbar = ttk.Scrollbar(results_area, orient="vertical", command=canvas.yview)
            scroll_frame = ttk.Frame(canvas, padding=5)

            scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
            canvas_win = canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
            canvas.bind("<Configure>", lambda e: canvas.itemconfig(canvas_win, width=e.width))
            canvas.configure(yscrollcommand=scrollbar.set)

            canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

            ttk.Label(
                scroll_frame,
                text=f"Found {len(matches)} matching note(s):",
                font=("Helvetica", 10, "bold"),
            ).pack(anchor=tk.W, pady=(0, 5))

            for score, note in matches:
                app_instance.render_note_card(scroll_frame, note, refresh_callback=execute_search)

        def switch_mode(new_mode):
            state["mode"] = new_mode
            state["category_open"] = (new_mode == "category")
            update_mode_button_styles()
            for widget in results_area.winfo_children():
                widget.destroy()

            if new_mode == "category":
                search_frame.pack_forget()
                execute_search()
            else:
                if not search_frame.winfo_manager():
                    search_frame.pack(anchor=tk.N, fill=tk.X, pady=4, before=results_area)
                query_lbl.config(text="Query:")
                search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
                btn_search.pack(side=tk.RIGHT)
                search_entry.focus_set()
                if search_entry.get().strip():
                    execute_search()

        btn_notes = tk.Button(
            mode_bar,
            text="Search notes",
            padx=10,
            pady=2,
            command=lambda: switch_mode("notes"),
        )
        btn_notes.pack(side=tk.LEFT, padx=(0, 6))
        mode_buttons["notes"] = btn_notes

        btn_tags = tk.Button(
            mode_bar,
            text="Search tags",
            padx=10,
            pady=2,
            command=lambda: switch_mode("tags"),
        )
        btn_tags.pack(side=tk.LEFT, padx=(0, 6))
        mode_buttons["tags"] = btn_tags

        cat_menu = tk.Menu(mode_bar, tearoff=0)
        cat_btn = tk.Button(
            mode_bar,
            text="Show notes by category",
            padx=10,
            pady=2,
            command=toggle_or_open_category_menu,
        )
        cat_btn.pack(side=tk.LEFT, padx=(0, 6))
        mode_buttons["category"] = cat_btn
        cat_menu_holder["button"] = cat_btn
        cat_menu_holder["menu"] = cat_menu
        populate_category_menu()

        btn_random = tk.Button(
            mode_bar,
            text="Random",
            padx=10,
            pady=2,
            command=show_random_in_search,
        )
        btn_random.pack(side=tk.LEFT, padx=(0, 6))
        mode_buttons["random"] = btn_random

        update_mode_button_styles()

        btn_search = ttk.Button(search_frame, text="Search", command=execute_search)
        btn_search.pack(side=tk.RIGHT)
        search_entry.bind("<Return>", lambda event: execute_search())

        if state["mode"] == "category":
            switch_mode("category")
        else:
            search_entry.focus_set()

### updated approx UTC: 2026-12-10, 21:13 (Texas time: 2026-12-10, 03:13 PM)
