# name=recent_helper.py
import datetime
import random
import tkinter as tk
from tkinter import ttk


class RecentHelper:
    @staticmethod
    def record_viewed(app_instance, note):
        """Stamps viewed_at on a note and persists it to notes.yaml."""
        if not isinstance(note, dict) or "id" not in note:
            return
        now_iso = datetime.datetime.now().isoformat()
        note["viewed_at"] = now_iso
        for n in app_instance.notes_data:
            if isinstance(n, dict) and n.get("id") == note.get("id"):
                n["viewed_at"] = now_iso
                break
        app_instance.save_data()

    @staticmethod
    def record_edited(note):
        """Stamps updated_at on a note dictionary before saving."""
        if isinstance(note, dict):
            note["updated_at"] = datetime.datetime.now().isoformat()

    @staticmethod
    def _sort_notes(notes_data, mode):
        """
        Returns notes sorted according to the selected mode:
        - 'added': Recently added (created_at desc, falling back to date desc)
        - 'edited': Recently edited (notes with updated_at desc first, then unedited fallback)
        - 'viewed': Recently viewed (notes with viewed_at desc first, then unviewed fallback)
        """
        def added_fallback_key(n):
            created = n.get("created_at", "")
            date_str = n.get("date", "")
            if date_str in ("YYYY-MM-DD",) or date_str.startswith("YYYY"):
                date_str = ""
            return (created, date_str)

        if mode == "edited":
            edited = [n for n in notes_data if n.get("updated_at")]
            unedited = [n for n in notes_data if not n.get("updated_at")]
            edited.sort(key=lambda n: n.get("updated_at", ""), reverse=True)
            unedited.sort(key=added_fallback_key, reverse=True)
            return edited + unedited

        if mode == "viewed":
            viewed = [n for n in notes_data if n.get("viewed_at")]
            unviewed = [n for n in notes_data if not n.get("viewed_at")]
            viewed.sort(key=lambda n: n.get("viewed_at", ""), reverse=True)
            unviewed.sort(key=added_fallback_key, reverse=True)
            return viewed + unviewed

        # Default: 'added' (Recently added)
        dated_or_stamped = []
        legacy_undated = []
        for note in notes_data:
            created = note.get("created_at", "")
            date_str = note.get("date", "")
            if created or (date_str and date_str != "YYYY-MM-DD" and not date_str.startswith("YYYY")):
                dated_or_stamped.append(note)
            else:
                legacy_undated.append(note)

        dated_or_stamped.sort(key=added_fallback_key, reverse=True)
        return dated_or_stamped + legacy_undated

    @staticmethod
    def show_recent_page(app_instance, initial_mode="added"):
        app_instance.clear_content()
        app_instance.load_data()

        state = {"mode": initial_mode, "limit": 10}

        header_label = ttk.Label(
            app_instance.content_frame,
            text="Browse notes",
            font=("Helvetica", 12, "bold"),
        )
        header_label.pack(anchor=tk.W, pady=(0, 6))

        if not app_instance.notes_data:
            ttk.Label(app_instance.content_frame, text="No notes currently stored in pool.").pack(anchor=tk.W, pady=10)
            return

        # Top mode switcher buttons: Recently added (default) | Recently edited | Recently viewed | Random
        mode_bar = ttk.Frame(app_instance.content_frame)
        mode_bar.pack(anchor=tk.W, fill=tk.X, pady=(0, 6))

        mode_buttons = {}

        def update_mode_button_styles():
            for key, btn in mode_buttons.items():
                if key == state["mode"]:
                    btn.config(relief=tk.SUNKEN, bg="#d9e8f5", font=("Helvetica", 9, "bold"))
                else:
                    btn.config(relief=tk.RAISED, bg="#f0f0f0", font=("Helvetica", 9))

        def switch_mode(new_mode):
            state["mode"] = new_mode
            update_mode_button_styles()
            if new_mode == "random":
                controls_frame.pack_forget()
            else:
                if not controls_frame.winfo_manager():
                    controls_frame.pack(anchor=tk.W, fill=tk.X, pady=(0, 5), before=scrollable_frame.master)
            refresh_list()

        mode_specs = [
            ("added", "Recently added"),
            ("edited", "Recently edited"),
            ("viewed", "Recently viewed"),
            ("random", "Random"),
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

        # Controls frame for the 10 / 25 / 50 drop-down menu
        controls_frame = ttk.Frame(app_instance.content_frame)
        controls_frame.pack(anchor=tk.W, fill=tk.X, pady=(0, 5))

        ttk.Label(controls_frame, text="Show per page:").pack(side=tk.LEFT, padx=(0, 5))

        page_size_var = tk.StringVar(value="10")
        page_size_combo = ttk.Combobox(
            controls_frame,
            textvariable=page_size_var,
            values=["10", "25", "50"],
            width=5,
            state="readonly",
        )
        page_size_combo.pack(side=tk.LEFT, padx=(0, 10))

        scrollable_frame = app_instance.create_scrollable_card_container()

        def refresh_list():
            for widget in scrollable_frame.winfo_children():
                widget.destroy()

            if not app_instance.notes_data:
                ttk.Label(scrollable_frame, text="No notes currently stored in pool.").pack(anchor=tk.W, pady=10)
                return

            if state["mode"] == "random":
                chosen = random.choice(app_instance.notes_data)
                app_instance.render_note_card(scrollable_frame, chosen, refresh_callback=refresh_list)
                return

            sorted_notes = RecentHelper._sort_notes(app_instance.notes_data, state["mode"])

            limit = state["limit"]
            visible_notes = sorted_notes[:limit]

            for note in visible_notes:
                app_instance.render_note_card(scrollable_frame, note, refresh_callback=refresh_list)

            if limit < len(sorted_notes):
                def load_more():
                    try:
                        increment = int(page_size_var.get())
                    except ValueError:
                        increment = 10
                    state["limit"] += increment
                    refresh_list()

                more_btn = ttk.Button(scrollable_frame, text="More", command=load_more)
                more_btn.pack(anchor=tk.W, pady=10)

        def on_page_size_changed(event):
            try:
                state["limit"] = int(page_size_var.get())
            except ValueError:
                state["limit"] = 10
            refresh_list()

        page_size_combo.bind("<<ComboboxSelected>>", on_page_size_changed)

        refresh_list()

### updated approx UTC: 2026-12-10, 21:12 (Texas time: 2026-12-10, 03:12 PM)
