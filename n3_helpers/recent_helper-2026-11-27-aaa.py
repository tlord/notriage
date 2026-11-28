import tkinter as tk
from tkinter import ttk

class RecentHelper:
    @staticmethod
    def show_recent_page(app_instance):
        app_instance.clear_content()
        app_instance.load_data()

        # Title label
        ttk.Label(app_instance.content_frame, text="Recent Notes", font=("Helvetica", 12, "bold")).pack(anchor=tk.W, pady=(0, 5))

        if not app_instance.notes_data:
            ttk.Label(app_instance.content_frame, text="No notes currently stored in pool.").pack(anchor=tk.W, pady=10)
            return

        # Controls frame for the 10 / 25 / 50 drop-down menu
        controls_frame = ttk.Frame(app_instance.content_frame)
        controls_frame.pack(anchor=tk.W, fill=tk.X, pady=(0, 5))

        ttk.Label(controls_frame, text="Show per page:").pack(side=tk.LEFT, padx=(0, 5))

        page_size_var = tk.StringVar(value="10")
        page_size_combo = ttk.Combobox(controls_frame, textvariable=page_size_var, values=["10", "25", "50"], width=5, state="readonly")
        page_size_combo.pack(side=tk.LEFT, padx=(0, 10))





       # Use the app's unified responsive scroll container
        scrollable_frame = app_instance.create_scrollable_card_container()

        # Keeps track of how many notes to display right now











        # # Scrollable area container for the cards
        # container = ttk.Frame(app_instance.content_frame)
        # container.pack(fill=tk.BOTH, expand=True)
        # canvas = tk.Canvas(container, highlightthickness=0)
        # scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        #
        # scrollable_frame = tk.Frame(canvas)
        # scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        # canvas_window = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        #
        # def on_canvas_configure(event):
        #     canvas.itemconfig(canvas_window, width=event.width)
        #     for child in scrollable_frame.winfo_children():
        #         if isinstance(child, ttk.Frame) and str(child.winfo_class()) == 'TFrame':
        #             child.config(width=event.width - 16)
        #
        # canvas.bind("<Configure>", on_canvas_configure)
        # canvas.configure(yscrollcommand=scrollbar.set)
        #
        # canvas.pack(side="left", fill="both", expand=True)
        # scrollbar.pack(side="right", fill="y")
        #
        # # Use a standard tk.Frame so pixel-width configuration works reliably
        # scrollable_frame = tk.Frame(canvas)
        #
        # scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        # canvas_window = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        #
        # # Dynamically match both the canvas window and the inner frame to the parent width
        # canvas.bind("<Configure>", lambda e: (
        #     canvas.itemconfig(canvas_window, width=e.width),
        #     scrollable_frame.config(width=e.width)
        # ))
        #
        # canvas.configure(yscrollcommand=scrollbar.set)
        #
        # canvas.pack(side="left", fill="both", expand=True)
        # scrollbar.pack(side="right", fill="y")
















        current_limit_ref = {"limit": 10}

        def refresh_list():
            # Clear existing cards inside the scrollable frame
            for widget in scrollable_frame.winfo_children():
                widget.destroy()

            # Separate dated notes from undated notes
            dated_notes = []
            undated_notes = []

            for note in app_instance.notes_data:
                date_str = note.get('date', '')
                if date_str and date_str != "YYYY-MM-DD" and not date_str.startswith("YYYY"):
                    dated_notes.append(note)
                else:
                    undated_notes.append(note)

            # Sort dated notes newest first, and undated notes by creation time
            dated_notes.sort(key=lambda x: (x.get('date', ''), x.get('created_at', '')), reverse=True)
            undated_notes.sort(key=lambda x: x.get('created_at', ''), reverse=True)

            # Combine them with dated notes on top and undated notes pushed to the bottom
            sorted_notes = dated_notes + undated_notes

            limit = current_limit_ref["limit"]
            visible_notes = sorted_notes[:limit]

            for note in visible_notes:
                app_instance.render_note_card(scrollable_frame, note, refresh_callback=refresh_list)

            # If there are more notes available, show the "More" button
            if limit < len(sorted_notes):
                def load_more():
                    try:
                        increment = int(page_size_var.get())
                    except ValueError:
                        increment = 10
                    current_limit_ref["limit"] += increment
                    refresh_list()

                more_btn = ttk.Button(scrollable_frame, text="More", command=load_more)
                more_btn.pack(anchor=tk.W, pady=10)

        # When the drop-down selection changes, update the limit and redraw
        def on_page_size_changed(event):
            try:
                current_limit_ref["limit"] = int(page_size_var.get())
            except ValueError:
                current_limit_ref["limit"] = 10
            refresh_list()

        page_size_combo.bind("<<ComboboxSelected>>", on_page_size_changed)

        # Draw the list for the first time
        refresh_list()
