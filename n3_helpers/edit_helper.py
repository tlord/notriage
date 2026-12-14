# name=edit_helper.py
import os
import re
import tkinter as tk
from tkinter import ttk, messagebox
import datetime
import yaml

from tag_helper import TagHelper
from flag_helper import FlagHelper, DEFAULT_CATEGORY_SLUG, UNSET_CATEGORY_LABEL

AUTOSAVE_INTERVAL_MS = 45000


def _clean_disposition(raw_val):
    if raw_val is None:
        return ""
    return re.sub(r"\s+", " ", str(raw_val)).strip()


def select_all_in_widget(widget):
    """Selects all text in a Text or Entry widget and stops default propagation."""
    try:
        if isinstance(widget, tk.Text):
            widget.focus_set()
            widget.tag_add("sel", "1.0", "end-1c")
            widget.mark_set(tk.INSERT, tk.END)
            widget.see(tk.INSERT)
            return "break"
        if isinstance(widget, (tk.Entry, ttk.Entry)):
            widget.focus_set()
            widget.select_range(0, tk.END)
            widget.icursor(tk.END)
            return "break"
    except Exception:
        pass
    return None


def attach_context_menu(widget):
    menu = tk.Menu(widget, tearoff=0)
    menu.add_command(label="Cut", command=lambda: (widget.event_generate("<<Cut>>"), flash_widget(widget)))
    menu.add_command(label="Copy", command=lambda: (widget.event_generate("<<Copy>>"), flash_widget(widget)))
    menu.add_command(label="Paste", command=lambda: widget.event_generate("<<Paste>>"))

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
    settings_file = os.path.expanduser("~/.config/notriage/settings.yaml")
    enabled, duration = True, 300
    if os.path.exists(settings_file):
        try:
            with open(settings_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
                if isinstance(data, dict):
                    enabled = data.get("visual_feedback", True)
                    duration = data.get("flash_duration", 300)
        except Exception:
            pass

    if not enabled:
        return

    try:
        old_bg = widget.cget("background")
        widget.config(background="#e0f7fa")
        widget.after(duration, lambda: widget.config(background=old_bg))
    except Exception:
        pass


class EditHelper:
    @staticmethod
    def open_editor(parent, note, save_callback, private_helper=None, delete_callback=None):
        """
        Opens a pop-up window to edit or delete an existing note.
        Regenerates the note's ID only when its category changes; otherwise preserves ID.
        """
        orig_had_protected = private_helper.has_protected_tag(note) if private_helper is not None else False
        initial_content = note.get("content", "")

        if orig_had_protected and private_helper is not None:
            revealed = private_helper.reveal_note_content(
                note,
                parent=parent,
                reason_text="Enter your password or PIN to edit this private/hush note.",
            )
            if revealed is None:
                return
            initial_content = revealed

        orig_id = note.get("id", "")
        orig_category_slug = FlagHelper.normalize_note_category(note.get("category"))
        selectable_cats = FlagHelper.get_selectable_categories()
        unset_label = UNSET_CATEGORY_LABEL
        cat_label_to_slug = {unset_label: DEFAULT_CATEGORY_SLUG}
        cat_labels = [unset_label]
        initial_cat_label = unset_label

        for c_item in selectable_cats:
            lbl = c_item["label"]
            cat_label_to_slug[lbl] = c_item["slug"]
            cat_labels.append(lbl)
            if c_item["slug"] == orig_category_slug:
                initial_cat_label = lbl

        if orig_category_slug != DEFAULT_CATEGORY_SLUG and initial_cat_label == unset_label:
            custom_lbl = orig_category_slug
            cat_label_to_slug[custom_lbl] = orig_category_slug
            cat_labels.append(custom_lbl)
            initial_cat_label = custom_lbl

        top = tk.Toplevel(parent)
        top.title(f"Edit note — {note.get('id', '')}")
        top.geometry("650x580")
        top.minsize(550, 480)

        header_frame = ttk.Frame(top, padding=(10, 6))
        header_frame.pack(fill=tk.X)
        id_header_lbl = ttk.Label(header_frame, text=f"Editing note ID: {note.get('id', '')}", font=("Helvetica", 12, "bold"))
        id_header_lbl.pack(anchor=tk.W)
        ttk.Separator(top, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=10, pady=2)

        form_frame = ttk.Frame(top, padding=(14, 10))
        form_frame.pack(fill=tk.BOTH, expand=True)

        label_pad_x = (0, 10)

        ttk.Label(form_frame, text="Date").grid(row=0, column=0, sticky=tk.W, padx=label_pad_x, pady=3)
        date_entry = ttk.Entry(form_frame)
        date_entry.insert(0, note.get("date", datetime.date.today().strftime("%Y-%m-%d")))
        date_entry.grid(row=0, column=1, sticky=tk.EW, pady=3)

        ttk.Label(form_frame, text="Tags").grid(row=1, column=0, sticky=tk.W, padx=label_pad_x, pady=3)
        tags_entry = ttk.Entry(form_frame)
        existing_tags = ", ".join(note.get("tags", ["sort"]))
        tags_entry.insert(0, existing_tags)
        tags_entry.grid(row=1, column=1, sticky=tk.EW, pady=3)

        ttk.Label(form_frame, text="Category").grid(row=2, column=0, sticky=tk.W, padx=label_pad_x, pady=3)
        category_var = tk.StringVar(value=initial_cat_label)
        category_combo = ttk.Combobox(
            form_frame,
            textvariable=category_var,
            values=cat_labels,
            state="readonly",
            height=len(cat_labels),
        )
        category_combo.grid(row=2, column=1, sticky=tk.EW, pady=3)

        ttk.Label(form_frame, text="Title").grid(row=3, column=0, sticky=tk.W, padx=label_pad_x, pady=3)
        title_entry = ttk.Entry(form_frame)
        raw_title = note.get("title", "")
        if raw_title != "(No title provided)":
            title_entry.insert(0, raw_title)
        title_entry.grid(row=3, column=1, sticky=tk.EW, pady=3)

        ttk.Label(form_frame, text="Disposition").grid(row=4, column=0, sticky=tk.W, padx=label_pad_x, pady=3)
        disposition_entry = ttk.Entry(form_frame)
        disposition_entry.insert(0, _clean_disposition(note.get("disposition")))
        disposition_entry.grid(row=4, column=1, sticky=tk.EW, pady=3)

        ttk.Label(form_frame, text="Note").grid(row=5, column=0, sticky=tk.NW, padx=label_pad_x, pady=3)

        content_text = tk.Text(form_frame, wrap=tk.WORD, height=14, undo=True)
        content_text.insert("1.0", initial_content)
        content_text.grid(row=5, column=1, sticky=tk.NSEW, pady=3)

        for w in (date_entry, tags_entry, title_entry, disposition_entry, content_text):
            attach_context_menu(w)

        form_frame.columnconfigure(1, weight=1)
        form_frame.rowconfigure(5, weight=1)

        has_unsaved_changes = {"modified": False}
        autosave_var = tk.BooleanVar(value=True)
        autosave_timer_id = {"id": None}
        toast_timer_id = {"id": None}
        toast_win_ref = {"win": None}
        is_closing = {"closing": False}

        status_label = ttk.Label(form_frame, text="", font=("Helvetica", 9, "italic"), foreground="#555555")
        status_label.grid(row=6, column=1, sticky=tk.W, pady=(4, 0))

        def format_saved_message(raw_title_str):
            cleaned = (raw_title_str or "").strip()
            if not cleaned or cleaned == "(No title provided)":
                return "Untitled note saved"
            return f'Note "{cleaned}" saved'

        def show_momentary_toast(message_text):
            if is_closing["closing"] or not top.winfo_exists():
                return
            if toast_timer_id["id"] is not None:
                try:
                    top.after_cancel(toast_timer_id["id"])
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
                toast = tk.Toplevel(top)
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

                top.update_idletasks()
                tx = top.winfo_rootx() + max(10, top.winfo_width() - toast.winfo_reqwidth() - 20)
                ty = top.winfo_rooty() + max(10, top.winfo_height() - toast.winfo_reqheight() - 55)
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

                toast_timer_id["id"] = top.after(1000, close_toast)
            except Exception:
                pass

        def mark_modified(event=None):
            has_unsaved_changes["modified"] = True

        date_entry.bind("<Key>", mark_modified)
        tags_entry.bind("<Key>", mark_modified)
        category_combo.bind("<<ComboboxSelected>>", mark_modified)
        title_entry.bind("<Key>", mark_modified)
        disposition_entry.bind("<Key>", mark_modified)
        content_text.bind("<Key>", mark_modified)

        def perform_save(close_window=True, silent_empty=False, is_autosave=False):
            nonlocal orig_id, orig_category_slug
            new_date = date_entry.get().strip()
            new_tags_raw = tags_entry.get().strip()
            new_cat_slug = cat_label_to_slug.get(category_var.get(), DEFAULT_CATEGORY_SLUG)
            new_title = title_entry.get().strip()
            new_disposition = _clean_disposition(disposition_entry.get())
            new_content = content_text.get("1.0", tk.END).strip()

            if not new_content:
                if not silent_empty:
                    messagebox.showwarning("Validation error", "Note content cannot be empty.", parent=top)
                return False

            raw_tags_list = [t.strip().lower() for t in new_tags_raw.replace(",", " ").split() if t.strip()]
            if not raw_tags_list:
                raw_tags_list = ["sort"]
            tags_list = TagHelper.expand_auto_tags(raw_tags_list)

            now_has_protected = private_helper.has_protected_tag(tags_list) if private_helper is not None else False
            if private_helper is not None and (orig_had_protected or now_has_protected):
                if is_autosave and not private_helper.is_unlocked():
                    return False
                if not private_helper.ensure_unlocked(
                    parent=top,
                    reason_text="Enter your password or PIN to save or modify 'private' / 'hush' tags.",
                ):
                    return False

            prev_id_for_lookup = orig_id
            category_changed = new_cat_slug != orig_category_slug
            if category_changed:
                from notriage import generate_note_id
                existing_ids = {
                    n.get("id")
                    for n in getattr(parent, "notes_data", [])
                    if isinstance(n, dict) and n.get("id") != orig_id
                }
                regenerated_id = generate_note_id(
                    content=new_content,
                    date_str=new_date or note.get("date"),
                    tags=tags_list,
                    created_at_str=note.get("created_at"),
                    existing_ids=existing_ids,
                    parent=parent,
                    interactive=False,
                    category=new_cat_slug,
                )
                note["id"] = regenerated_id
                orig_id = regenerated_id
                orig_category_slug = new_cat_slug
                id_header_lbl.config(text=f"Editing note ID: {regenerated_id}")
                top.title(f"Edit note — {regenerated_id}")

            note["date"] = new_date or "YYYY-MM-DD"
            note["category"] = new_cat_slug
            note["tags"] = tags_list
            note["primary_tag"] = tags_list[0]
            note["title"] = new_title or "(No title provided)"
            if new_disposition:
                note["disposition"] = new_disposition
            else:
                note.pop("disposition", None)
            note["content"] = new_content
            if now_has_protected:
                note["_plain_content"] = new_content
            else:
                note.pop("_plain_content", None)
                note.pop("private_payload", None)

            if is_autosave and not close_window and hasattr(parent, "autosave_note_in_db"):
                parent.autosave_note_in_db(note, previous_id=prev_id_for_lookup)
            else:
                save_callback(note, prev_id_for_lookup)

            has_unsaved_changes["modified"] = False

            saved_msg = format_saved_message(new_title)
            if status_label.winfo_exists():
                status_label.config(text=saved_msg)
            if not is_autosave:
                show_momentary_toast(saved_msg)

            if close_window:
                cleanup_and_destroy()
            return True

        def _has_shift(event):
            return bool(getattr(event, "state", 0) & 0x0001)

        def on_ctrl_s(event):
            if _has_shift(event):
                perform_save(close_window=True)
            else:
                perform_save(close_window=False)
            return "break"

        def on_ctrl_shift_s(event):
            perform_save(close_window=True)
            return "break"

        for seq in ("<Control-Shift-S>", "<Control-Shift-s>"):
            top.bind(seq, on_ctrl_shift_s)
            content_text.bind(seq, on_ctrl_shift_s)

        for seq in ("<Control-s>", "<Control-S>"):
            top.bind(seq, on_ctrl_s)
            content_text.bind(seq, on_ctrl_s)

        def cleanup_and_destroy():
            is_closing["closing"] = True
            if autosave_timer_id["id"] is not None:
                try:
                    top.after_cancel(autosave_timer_id["id"])
                except Exception:
                    pass
                autosave_timer_id["id"] = None
            if toast_timer_id["id"] is not None:
                try:
                    top.after_cancel(toast_timer_id["id"])
                except Exception:
                    pass
                toast_timer_id["id"] = None
            if toast_win_ref["win"] is not None:
                try:
                    toast_win_ref["win"].destroy()
                except Exception:
                    pass
                toast_win_ref["win"] = None
            top.destroy()

        def perform_delete():
            target_id = note.get("id", orig_id)
            if private_helper is not None and private_helper.has_protected_tag(note):
                if not private_helper.ensure_unlocked(
                    parent=top,
                    reason_text="Enter your password or PIN to delete this private/hush note.",
                ):
                    return
            confirmed = messagebox.askyesno(
                "Confirm deletion",
                f"Are you sure you want to permanently delete note {target_id}? This cannot be undone.",
                parent=top,
            )
            if not confirmed:
                return
            cleanup_and_destroy()
            if callable(delete_callback):
                delete_callback(target_id)
            elif hasattr(parent, "delete_note"):
                parent.delete_note(target_id, confirm=False)

        def autosave_tick():
            autosave_timer_id["id"] = None
            if is_closing["closing"] or not top.winfo_exists():
                return
            if autosave_var.get() and has_unsaved_changes["modified"]:
                perform_save(close_window=False, silent_empty=True, is_autosave=True)
            if autosave_var.get() and not is_closing["closing"] and top.winfo_exists():
                autosave_timer_id["id"] = top.after(AUTOSAVE_INTERVAL_MS, autosave_tick)

        def on_autosave_toggle():
            if autosave_timer_id["id"] is not None:
                try:
                    top.after_cancel(autosave_timer_id["id"])
                except Exception:
                    pass
                autosave_timer_id["id"] = None
            if autosave_var.get() and not is_closing["closing"]:
                autosave_timer_id["id"] = top.after(AUTOSAVE_INTERVAL_MS, autosave_tick)

        def on_window_close():
            if has_unsaved_changes["modified"]:
                if messagebox.askyesno("Unsaved changes", "You have unsaved changes in this note. Would you like to save before closing?", parent=top):
                    perform_save(close_window=True)
                    return
            cleanup_and_destroy()

        top.protocol("WM_DELETE_WINDOW", on_window_close)

        btn_frame = ttk.Frame(top, padding=10)
        btn_frame.pack(fill=tk.X)

        ttk.Checkbutton(
            btn_frame,
            text="Autosave",
            variable=autosave_var,
            command=on_autosave_toggle,
        ).pack(side=tk.LEFT)

        ttk.Button(btn_frame, text="Delete note", command=perform_delete).pack(side=tk.LEFT, padx=(14, 0))

        ttk.Button(btn_frame, text="Cancel", command=on_window_close).pack(side=tk.RIGHT, padx=(5, 0))
        ttk.Button(btn_frame, text="Save and close", command=lambda: perform_save(close_window=True)).pack(side=tk.RIGHT, padx=(5, 0))
        ttk.Button(btn_frame, text="Save and keep editing", command=lambda: perform_save(close_window=False)).pack(side=tk.RIGHT)

        autosave_timer_id["id"] = top.after(AUTOSAVE_INTERVAL_MS, autosave_tick)
