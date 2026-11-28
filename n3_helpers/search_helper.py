import difflib
import tkinter as tk
from tkinter import ttk
from tkinter import messagebox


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

            # 1. Exact match
            if tok == t:
                best_score = max(best_score, 100.0)
            # 2. Singular/plural equivalent (e.g., 'note' <-> 'notes', 'category' <-> 'categories')
            elif tok_sing == tag_sing:
                best_score = max(best_score, 90.0)
            # 3. Prefix or substring match (e.g., 'test' -> 'testing', 'testy')
            elif t.startswith(tok) or t.startswith(tok_sing):
                best_score = max(best_score, 80.0)
            elif tok in t or (len(tok_sing) >= 3 and tok_sing in t):
                best_score = max(best_score, 70.0)
            else:
                # 4. Close-spelling wiggle room (e.g., 'torsty' <-> 'toasty')
                ratio_raw = difflib.SequenceMatcher(None, tok, t).ratio()
                ratio_sing = difflib.SequenceMatcher(None, tok_sing, tag_sing).ratio()
                sim = max(ratio_raw, ratio_sing)
                if sim >= 0.72:
                    best_score = max(best_score, round(sim * 65.0, 2))

        return best_score

    @staticmethod
    def show_search_page(app_instance, initial_mode="notes"):
        app_instance.clear_content()
        app_instance.load_data()

        state = {"mode": initial_mode}

        title_labels = {
            "notes": "Search — Search Notes",
            "tags": "Search — Search Tags",
        }

        header_label = ttk.Label(
            app_instance.content_frame,
            text=title_labels.get(state["mode"], "Search"),
            font=("Helvetica", 12, "bold"),
        )
        header_label.pack(anchor=tk.W, pady=(0, 6))

        # Top mode switcher buttons: Search notes (default) | Search tags
        mode_bar = ttk.Frame(app_instance.content_frame)
        mode_bar.pack(anchor=tk.W, fill=tk.X, pady=(0, 6))

        mode_buttons = {}

        def update_mode_button_styles():
            for key, btn in mode_buttons.items():
                if key == state["mode"]:
                    btn.config(relief=tk.SUNKEN, bg="#d9e8f5", font=("Helvetica", 9, "bold"))
                else:
                    btn.config(relief=tk.RAISED, bg="#f0f0f0", font=("Helvetica", 9))

        search_frame = ttk.Frame(app_instance.content_frame)
        search_frame.pack(anchor=tk.N, fill=tk.X, pady=5)
        ttk.Label(search_frame, text="Query:").pack(side=tk.LEFT, padx=(0, 5))
        search_entry = ttk.Entry(search_frame)
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        search_entry.focus_set()

        results_area = ttk.Frame(app_instance.content_frame)
        results_area.pack(anchor=tk.N, fill=tk.BOTH, expand=True, pady=(5, 0))

        def execute_search():
            for widget in results_area.winfo_children():
                widget.destroy()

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
                tag_counts = {}
                for note in app_instance.notes_data:
                    for tag in note.get("tags", []):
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

                scroll_frame = app_instance.create_scrollable_card_container_in(results_area) if hasattr(app_instance, "create_scrollable_card_container_in") else None
                if scroll_frame is None:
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

            # Default mode: 'notes' (searches date, title, tags, and content)
            tokens = query.lower().split()
            matches = []

            for note in app_instance.notes_data:
                full_text = (
                    f"{note.get('date', '')} "
                    f"{note.get('title', '')} "
                    f"{' '.join(note.get('tags', []))} "
                    f"{note.get('content', '')}"
                ).lower()
                score = sum(1 for token in tokens if token in full_text)
                if score > 0:
                    matches.append((score, note))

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

            ttk.Label(
                scroll_frame,
                text=f"Found {len(matches)} matching note(s):",
                font=("Helvetica", 10, "bold"),
            ).pack(anchor=tk.W, pady=(0, 5))

            def do_export_search():
                from notriage import get_next_counter
                from export_helper import ExportHelper
                notes_to_export = [note for score, note in matches]
                counter_str = get_next_counter()
                success, msg = ExportHelper.export_notes(notes_to_export, "search", query, counter_str)
                if success:
                    messagebox.showinfo("Export Successful", msg)
                else:
                    messagebox.showerror("Export Failed", msg)

            ttk.Button(scroll_frame, text="Export these notes", command=do_export_search).pack(anchor=tk.W, pady=(0, 10))

            for score, note in matches:
                app_instance.render_note_card(scroll_frame, note, refresh_callback=execute_search)

        def switch_mode(new_mode):
            state["mode"] = new_mode
            header_label.config(text=title_labels.get(new_mode, "Search"))
            update_mode_button_styles()
            if search_entry.get().strip():
                execute_search()
            else:
                for widget in results_area.winfo_children():
                    widget.destroy()

        mode_specs = [
            ("notes", "Search notes"),
            ("tags", "Search tags"),
        ]
        for key, label in mode_specs:
            btn = tk.Button(
                mode_bar,
                text=label,
                padx=10,
                pady=2,
                command=lambda k=key: switch_mode(k),
            )
            btn.pack(side=tk.LEFT, padx=(0, 6))
            mode_buttons[key] = btn

        update_mode_button_styles()

        btn_search = ttk.Button(search_frame, text="Search", command=execute_search)
        btn_search.pack(side=tk.RIGHT)
        search_entry.bind("<Return>", lambda event: execute_search())
