import os
import tkinter as tk
from tkinter import ttk, messagebox
import datetime

### ATTACH CONTEXT MENU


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

    if isinstance(widget, tk.Text):
        widget.bind("<Control-z>", lambda e: (widget.edit_undo(), "break")[1])
        widget.bind("<Control-Z>", lambda e: (widget.edit_undo(), "break")[1])
        widget.bind("<Control-y>", lambda e: (widget.edit_redo(), "break")[1])
        widget.bind("<Control-Y>", lambda e: (widget.edit_redo(), "break")[1])
        widget.bind("<Control-c>", lambda e: widget.after_idle(lambda: flash_widget(widget)))
        widget.bind("<Control-C>", lambda e: widget.after_idle(lambda: flash_widget(widget)))
        widget.bind("<Control-x>", lambda e: widget.after_idle(lambda: flash_widget(widget)))
        widget.bind("<Control-X>", lambda e: widget.after_idle(lambda: flash_widget(widget)))

########################################################
########################################################
########################################################
################## flash widget function
########################################################
########################################################
########################################################

import yaml # Make sure yaml is available or handle it like notriage.py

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

# def flash_widget(widget):
#     try:
#         old_bg = widget.cget("background")
#         widget.config(background="#e0f7fa")
#         widget.after(150, lambda: widget.config(background=old_bg))
#     except Exception:
#         pass


class EditHelper:
    @staticmethod
    def open_editor(parent, note, save_callback):
        """
        Opens a pop-up window to edit an existing note.
        Preserves the note's original ID while updating date, tags, title, and content.
        """
        top = tk.Toplevel(parent)
        top.title(f"Edit Note — {note.get('id', '')}")
        top.geometry("650x550")
        top.minsize(550, 450)

        # Header with Note ID display
        header_frame = ttk.Frame(top, padding=10)
        header_frame.pack(fill=tk.X)
        ttk.Label(
            header_frame,
            text=f"Editing Note ID: {note.get('id', '')}",
            font=("Helvetica", 10, "bold")
        ).pack(anchor=tk.W)

        ttk.Separator(top, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=10, pady=2)

        # Form body
        form_frame = ttk.Frame(top, padding=15)
        form_frame.pack(fill=tk.BOTH, expand=True)

        # Date Entry
        ttk.Label(form_frame, text="Date").grid(row=0, column=0, sticky=tk.W, pady=4)
        date_entry = ttk.Entry(form_frame)
        date_entry.insert(0, note.get("date", datetime.date.today().strftime("%Y-%m-%d")))
        date_entry.grid(row=0, column=1, sticky=tk.EW, pady=4)

        # Tags Entry
        ttk.Label(form_frame, text="Tags").grid(row=1, column=0, sticky=tk.W, pady=4)
        tags_entry = ttk.Entry(form_frame)
        existing_tags = ", ".join(note.get("tags", ["sort"]))
        tags_entry.insert(0, existing_tags)
        tags_entry.grid(row=1, column=1, sticky=tk.EW, pady=4)

        # Title Entry
        ttk.Label(form_frame, text="Title").grid(row=2, column=0, sticky=tk.W, pady=4)
        title_entry = ttk.Entry(form_frame)
        raw_title = note.get("title", "")
        if raw_title != "(No title provided)":
            title_entry.insert(0, raw_title)
        title_entry.grid(row=2, column=1, sticky=tk.EW, pady=4)


        # Content Text Area
        ttk.Label(form_frame, text="Note").grid(row=3, column=0, sticky=tk.NW, pady=4)

        content_text = tk.Text(form_frame, wrap=tk.WORD, height=12, undo=True)
        content_text.insert("1.0", note.get("content", ""))
        content_text.grid(row=3, column=1, sticky=tk.NSEW, pady=4)

        # Attach right-click context menus, undo, and visual feedback to all fields
        attach_context_menu(date_entry)
        attach_context_menu(tags_entry)
        attach_context_menu(title_entry)
        attach_context_menu(content_text)

        form_frame.columnconfigure(1, weight=1)
        form_frame.rowconfigure(3, weight=1)


        ##########################
        ##########################
        ##########################
        ##########################
        # Save and Cancel Buttons
        ##########################
        ##########################
        ##########################
        ##########################

        has_unsaved_changes = {"modified": False}
        autosave_var = tk.BooleanVar(value=True)
        autosave_timer_id = {"id": None}
        toast_timer_id = {"id": None}
        toast_win_ref = {"win": None}
        is_closing = {"closing": False}

        status_label = ttk.Label(form_frame, text="", font=("Helvetica", 9, "italic"), foreground="#555555")
        status_label.grid(row=4, column=1, sticky=tk.W, pady=(4, 0))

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
                    pady=6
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

        # Bind typing events in all input boxes to mark changes as unsaved
        date_entry.bind("<Key>", mark_modified)
        tags_entry.bind("<Key>", mark_modified)
        title_entry.bind("<Key>", mark_modified)
        content_text.bind("<Key>", mark_modified)

        def perform_save(close_window=True, silent_empty=False):
            """
            Saves the note contents. If close_window is False, it keeps the editor
            open so you can continue working without interruption.
            """
            new_date = date_entry.get().strip()
            new_tags_raw = tags_entry.get().strip()
            new_title = title_entry.get().strip()
            new_content = content_text.get("1.0", tk.END).strip()

            if not new_content:
                if not silent_empty:
                    messagebox.showwarning("Validation Error", "Note content cannot be empty.", parent=top)
                return False

            tags_list = [t.strip().lower() for t in new_tags_raw.replace(",", " ").split() if t.strip()]
            if not tags_list:
                tags_list = ["sort"]

            # Update the note object while keeping the original ID
            note["date"] = new_date or "YYYY-MM-DD"
            note["tags"] = list(dict.fromkeys(tags_list))
            note["primary_tag"] = tags_list[0]
            note["title"] = new_title or "(No title provided)"
            note["content"] = new_content

            save_callback(note)

            # Reset modified flag since we just saved successfully
            has_unsaved_changes["modified"] = False

            saved_msg = format_saved_message(new_title)
            status_label.config(text=saved_msg)
            show_momentary_toast(saved_msg)

            if close_window:
                cleanup_and_destroy()
            return True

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

        def autosave_tick():
            autosave_timer_id["id"] = None
            if is_closing["closing"] or not top.winfo_exists():
                return
            if autosave_var.get() and has_unsaved_changes["modified"]:
                perform_save(close_window=False, silent_empty=True)
            if autosave_var.get() and not is_closing["closing"] and top.winfo_exists():
                autosave_timer_id["id"] = top.after(15000, autosave_tick)

        def on_autosave_toggle():
            if autosave_timer_id["id"] is not None:
                try:
                    top.after_cancel(autosave_timer_id["id"])
                except Exception:
                    pass
                autosave_timer_id["id"] = None
            if autosave_var.get() and not is_closing["closing"]:
                autosave_timer_id["id"] = top.after(15000, autosave_tick)

        # Handle clicking the corner "X" close button safely
        def on_window_close():
            if has_unsaved_changes["modified"]:
                if messagebox.askyesno("Unsaved Changes", "You have unsaved changes in this note. Would you like to save before closing?", parent=top):
                    perform_save(close_window=True)
                    return
            cleanup_and_destroy()

        top.protocol("WM_DELETE_WINDOW", on_window_close)

        # Save and Cancel Buttons container
        btn_frame = ttk.Frame(top, padding=10)
        btn_frame.pack(fill=tk.X)

        ttk.Checkbutton(
            btn_frame,
            text="Autosave",
            variable=autosave_var,
            command=on_autosave_toggle
        ).pack(side=tk.LEFT)

        ttk.Button(btn_frame, text="Cancel", command=on_window_close).pack(side=tk.RIGHT, padx=(5, 0))
        ttk.Button(btn_frame, text="Save and close", command=lambda: perform_save(close_window=True)).pack(side=tk.RIGHT, padx=(5, 0))
        ttk.Button(btn_frame, text="Save and keep editing", command=lambda: perform_save(close_window=False)).pack(side=tk.RIGHT)

        autosave_timer_id["id"] = top.after(15000, autosave_tick)
