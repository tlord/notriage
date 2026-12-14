# name=info_helper.py
import datetime
import tkinter as tk
from tkinter import messagebox, ttk

from primer_helper import PrimerHelper


class InfoHelper:
    """
    Renders the About & Help documentation view using a card-style presentation.
    Houses structured documentation, ingestion guidelines, and key shortcuts.
    """

    @staticmethod
    def show_help_page(app_instance):
        app_instance.clear_content()

        # Page Title Header
        ttk.Label(
            app_instance.content_frame,
            text="About & Help",
            font=("Helvetica", 12, "bold")
        ).pack(anchor=tk.W, pady=(0, 5))

        # Create the standard scrollable card container from main app
        scroll_frame = app_instance.create_scrollable_card_container()

        # =========================================================================
        # CARD 1: ABOUT NOTRIAGE
        # Overview of app purpose and core database architecture
        # =========================================================================
        card_about = ttk.Frame(scroll_frame, style='Card.TFrame', padding=12)
        card_about.pack(fill=tk.X, pady=6, padx=4)

        ttk.Label(
            card_about,
            text="About Notriage",
            style='CardHeader.TLabel'
        ).pack(anchor=tk.W, pady=(0, 4))

        about_text = (
            "Notriage ingests raw unstructured plain-text notes, normalizes dates and tags, "
            "and stores them in a human-readable YAML database. It features local search, "
            "tag filtering, markdown exports, and rapid keyboard-based navigation."
        )
        ttk.Label(
            card_about,
            text=about_text,
            style='CardBody.TLabel',
            wraplength=600,
            justify=tk.LEFT
        ).pack(anchor=tk.W)

        def insert_starter_notes():
            if not hasattr(app_instance, "notes_data") or not isinstance(app_instance.notes_data, list):
                app_instance.notes_data = []
            app_instance.notes_data, added = PrimerHelper.add_primer_notes_to_list(app_instance.notes_data)
            if hasattr(app_instance, "save_data"):
                app_instance.save_data()
            messagebox.showinfo(
                "Primer notes added",
                f"Added {added} starter/primer notes dated {datetime.date.today().strftime('%Y-%m-%d')} to your current pool.",
            )

        ttk.Button(
            card_about,
            text="Add starter / primer notes",
            command=insert_starter_notes,
        ).pack(anchor=tk.W, pady=(8, 0))

        # =========================================================================
        # CARD 2: FILE INGESTION FORMAT GUIDELINES
        # Details the syntax markers for ingesting plain text files
        # =========================================================================
        card_ingest = ttk.Frame(scroll_frame, style='Card.TFrame', padding=12)
        card_ingest.pack(fill=tk.X, pady=6, padx=4)

        ttk.Label(
            card_ingest,
            text="Ingestion format guidelines",
            style='CardHeader.TLabel'
        ).pack(anchor=tk.W, pady=(0, 4))

        ingest_rules = (
            "1. Note separators:\n"
            "   Separate notes using lines containing exclusively '$$$' or '///'.\n\n"
            "2. Note block structure:\n"
            "   $$$\n"
            "   Oct 15, 2026\n"
            "   hhold misc food\n"
            "   \"Title of note\"\n\n"
            "   Body text goes here...\n\n"
            "3. Special markers:\n"
            "   • Lines starting with '###' are treated as comments.\n"
            "   • '-30-' or '#30#' ends file reading completely."
        )
        ttk.Label(
            card_ingest,
            text=ingest_rules,
            style='CardBody.TLabel',
            wraplength=600,
            justify=tk.LEFT
        ).pack(anchor=tk.W)

        # =========================================================================
        # CARD 3: KEYBOARD SHORTCUTS & NAVIGATION
        # Highlights single-key shortcuts and editing hotkeys
        # =========================================================================
        card_keys = ttk.Frame(scroll_frame, style='Card.TFrame', padding=12)
        card_keys.pack(fill=tk.X, pady=6, padx=4)

        ttk.Label(
            card_keys,
            text="Keyboard shortcuts & editing",
            style='CardHeader.TLabel'
        ).pack(anchor=tk.W, pady=(0, 4))

        keys_text = (
            "• Main menu navigation: Press numbers [1] through [9] while not typing in an entry box.\n"
            "• Search execution: Press Enter inside the search query box.\n"
            "• Text formatting: Use standard Ctrl+C, Ctrl+X, Ctrl+V, Ctrl+Z (Undo), and Ctrl+Y (Redo) in text fields.\n"
            "• Context menu: Right-click inside any text entry field to access Cut / Copy / Paste commands."
        )
        ttk.Label(
            card_keys,
            text=keys_text,
            style='CardBody.TLabel',
            wraplength=600,
            justify=tk.LEFT
        ).pack(anchor=tk.W)
