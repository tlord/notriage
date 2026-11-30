import base64
import hashlib
import hmac
import os
import secrets
import tkinter as tk
from tkinter import messagebox, ttk
import yaml
import zlib


CONFIG_DIR = os.path.expanduser("~/.config/notriage")
GENERAL_DATA_FILE = os.path.join(CONFIG_DIR, "notes.yaml")
SEMI_SECURE_DATA_FILE = os.path.join(CONFIG_DIR, "semi_secure_notes.ntsec")
POOL_META_FILE = os.path.join(CONFIG_DIR, "pool_meta.yaml")

POOL_GENERAL = "general"
POOL_SEMI_SECURE = "semi_secure"

FORMAT_VERSION = "v1"
PBKDF2_ITERATIONS = 200_000
PAYLOAD_BEGIN = "---BEGIN NOTRIAGE SEMI-SECURE PAYLOAD---"
PAYLOAD_END = "---END NOTRIAGE SEMI-SECURE PAYLOAD---"


class PoolHelper:
    """Manages General vs. Semi-secure note pools, hints, encryption, and UI cues."""

    def __init__(self, app):
        self.app = app
        self.active_pool = POOL_GENERAL
        self._unlocked_key = None
        self._border_targets = []
        self._banner_bars = []
        self._open_editor_windows = []
        os.makedirs(CONFIG_DIR, exist_ok=True)
        self.meta = self._load_meta()

    def _load_meta(self):
        default_meta = {
            "semi_secure_configured": False,
            "salt_b64": "",
            "verifier_b64": "",
            "hints": [],
        }
        if not os.path.exists(POOL_META_FILE):
            return default_meta
        try:
            with open(POOL_META_FILE, "r", encoding="utf-8") as f:
                loaded = yaml.safe_load(f)
                if isinstance(loaded, dict):
                    default_meta.update(loaded)
        except Exception:
            pass
        if not isinstance(default_meta.get("hints"), list):
            default_meta["hints"] = []
        return default_meta

    def _save_meta(self):
        try:
            with open(POOL_META_FILE, "w", encoding="utf-8") as f:
                yaml.dump(self.meta, f, default_flow_style=False, allow_unicode=True)
        except Exception:
            pass

    def reset_to_general(self):
        """Resets active pool to General notes and clears any in-memory secret key."""
        self.active_pool = POOL_GENERAL
        self._unlocked_key = None
        self.refresh_ui_cues()

    def is_semi_secure_active(self):
        return self.active_pool == POOL_SEMI_SECURE

    def get_active_pool_label(self):
        if self.is_semi_secure_active():
            return "Active pool: Semi-secure notes"
        return "Active pool: General notes"

    def get_active_storage_path(self):
        if self.is_semi_secure_active():
            return SEMI_SECURE_DATA_FILE
        return GENERAL_DATA_FILE

    def get_hints(self):
        return [str(h) for h in self.meta.get("hints", []) if str(h).strip()]

    def set_hints(self, hints_list):
        cleaned = [h.strip() for h in hints_list if isinstance(h, str) and h.strip()]
        self.meta["hints"] = cleaned
        self._save_meta()

    def register_editor_window(self, win, close_handler=None):
        """Tracks open pop-up editor windows so pool switches can prompt cleanly."""
        self._cleanup_editor_refs()
        self._open_editor_windows.append((win, close_handler))

    def unregister_editor_window(self, win):
        self._open_editor_windows = [
            (w, fn) for (w, fn) in self._open_editor_windows if w is not win and w.winfo_exists()
        ]

    def _cleanup_editor_refs(self):
        self._open_editor_windows = [
            (w, fn) for (w, fn) in self._open_editor_windows if w.winfo_exists()
        ]

    def _count_open_note_windows(self):
        self._cleanup_editor_refs()
        viewer_count = 0
        if hasattr(self.app, "active_note_windows"):
            stale = []
            for nid, win in self.app.active_note_windows.items():
                try:
                    if win.winfo_exists():
                        viewer_count += 1
                    else:
                        stale.append(nid)
                except Exception:
                    stale.append(nid)
            for nid in stale:
                self.app.active_note_windows.pop(nid, None)
        return viewer_count + len(self._open_editor_windows)

    def _close_all_open_note_windows(self):
        """Closes open viewer and editor windows, respecting editor unsaved-change prompts."""
        self._cleanup_editor_refs()
        for win, close_fn in list(self._open_editor_windows):
            if not win.winfo_exists():
                continue
            if callable(close_fn):
                close_fn()
            else:
                win.destroy()
            if win.winfo_exists():
                return False

        if hasattr(self.app, "active_note_windows"):
            for nid, win in list(self.app.active_note_windows.items()):
                try:
                    if win.winfo_exists():
                        win.destroy()
                except Exception:
                    pass
                self.app.active_note_windows.pop(nid, None)
        return True

    def _derive_master_key(self, password: str, salt: bytes) -> bytes:
        return hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            PBKDF2_ITERATIONS,
            dklen=64,
        )

    def _split_keys(self, master_key: bytes):
        return master_key[:32], master_key[32:]

    def _make_verifier(self, enc_key: bytes, mac_key: bytes) -> str:
        tag = hmac.new(mac_key, b"notriage-semi-secure-v1-verifier", hashlib.sha256).digest()
        return base64.b64encode(tag).decode("ascii")

    def configure_password(self, parent, password: str, hints_list=None):
        """Sets or updates the Semi-secure notes password and optional hints."""
        if not password:
            return False, "Password or PIN cannot be empty."
        salt = secrets.token_bytes(16)
        master = self._derive_master_key(password, salt)
        enc_key, mac_key = self._split_keys(master)

        existing_notes = []
        if self.meta.get("semi_secure_configured") and os.path.exists(SEMI_SECURE_DATA_FILE):
            if self._unlocked_key is not None:
                existing_notes = self._read_encrypted_notes(SEMI_SECURE_DATA_FILE, self._unlocked_key)

        self.meta["semi_secure_configured"] = True
        self.meta["salt_b64"] = base64.b64encode(salt).decode("ascii")
        self.meta["verifier_b64"] = self._make_verifier(enc_key, mac_key)
        if hints_list is not None:
            self.meta["hints"] = [h.strip() for h in hints_list if h.strip()]
        self._save_meta()
        self._unlocked_key = master

        if existing_notes:
            self._write_semi_secure_notes(existing_notes, master)
        return True, "Semi-secure notes password updated."

    def _verify_password_against_meta(self, password: str):
        if not self.meta.get("semi_secure_configured"):
            return None
        try:
            salt = base64.b64decode(self.meta["salt_b64"].encode("ascii"))
            expected_b64 = self.meta["verifier_b64"]
        except Exception:
            return None
        master = self._derive_master_key(password, salt)
        enc_key, mac_key = self._split_keys(master)
        actual_b64 = self._make_verifier(enc_key, mac_key)
        if hmac.compare_digest(actual_b64, expected_b64):
            return master
        return None

    def _keystream_xor(self, data: bytes, enc_key: bytes, nonce: bytes) -> bytes:
        out = bytearray(len(data))
        counter = 0
        offset = 0
        total = len(data)
        while offset < total:
            block = hashlib.sha256(
                enc_key + nonce + counter.to_bytes(8, "big")
            ).digest()
            take = min(32, total - offset)
            for i in range(take):
                out[offset + i] = data[offset + i] ^ block[i]
            offset += take
            counter += 1
        return bytes(out)

    def _serialize_encrypted_file(self, notes_list, master_key: bytes) -> str:
        enc_key, mac_key = self._split_keys(master_key)
        salt = base64.b64decode(self.meta["salt_b64"].encode("ascii"))
        nonce = secrets.token_bytes(16)
        yaml_bytes = yaml.safe_dump(
            notes_list, default_flow_style=False, allow_unicode=True
        ).encode("utf-8")
        compressed = zlib.compress(yaml_bytes, level=6)
        cipher = self._keystream_xor(compressed, enc_key, nonce)
        mac = hmac.new(
            mac_key,
            f"{FORMAT_VERSION}|{PBKDF2_ITERATIONS}|".encode("ascii") + salt + nonce + cipher,
            hashlib.sha256,
        ).digest()
        packed = salt + nonce + cipher + mac
        b64_payload = base64.b64encode(packed).decode("ascii")
        wrapped = "\n".join(b64_payload[i:i + 76] for i in range(0, len(b64_payload), 76))

        header = [
            "### Notriage Semi-Secure Notes Pool",
            "### Generated by Notriage — semi-secure note payload below.",
            f"### Format: {FORMAT_VERSION} | KDF: PBKDF2-SHA256 ({PBKDF2_ITERATIONS} iters) | Auth: HMAC-SHA256",
            "### Do not hand-edit the encoded payload block.",
            PAYLOAD_BEGIN,
            wrapped,
            PAYLOAD_END,
            "",
        ]
        return "\n".join(header)

    def _read_encrypted_notes(self, file_path: str, master_key: bytes):
        if not os.path.exists(file_path):
            return []
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                text = f.read()
        except Exception:
            return []

        if PAYLOAD_BEGIN not in text or PAYLOAD_END not in text:
            return []
        block = text.split(PAYLOAD_BEGIN, 1)[1].split(PAYLOAD_END, 1)[0]
        b64_compact = "".join(block.split())
        if not b64_compact:
            return []

        try:
            packed = base64.b64decode(b64_compact.encode("ascii"))
            if len(packed) < 16 + 16 + 32:
                return []
            salt = packed[:16]
            nonce = packed[16:32]
            mac = packed[-32:]
            cipher = packed[32:-32]
            enc_key, mac_key = self._split_keys(master_key)
            expected_mac = hmac.new(
                mac_key,
                f"{FORMAT_VERSION}|{PBKDF2_ITERATIONS}|".encode("ascii") + salt + nonce + cipher,
                hashlib.sha256,
            ).digest()
            if not hmac.compare_digest(mac, expected_mac):
                return []
            compressed = self._keystream_xor(cipher, enc_key, nonce)
            yaml_bytes = zlib.decompress(compressed)
            loaded = yaml.safe_load(yaml_bytes.decode("utf-8"))
            return loaded if isinstance(loaded, list) else []
        except Exception:
            return []

    def _write_semi_secure_notes(self, notes_list, master_key: bytes):
        content = self._serialize_encrypted_file(notes_list, master_key)
        with open(SEMI_SECURE_DATA_FILE, "w", encoding="utf-8") as f:
            f.write(content)

    def prompt_password_dialog(self, parent, setup_mode=False):
        """Prompts for Semi-secure password/PIN, showing hints when unlocking."""
        dlg = tk.Toplevel(parent)
        dlg.title("Semi-secure Notes Setup" if setup_mode else "Unlock Semi-secure Notes")
        dlg.transient(parent)
        dlg.grab_set()
        dlg.resizable(False, False)

        result = {"ok": False, "password": None, "hints": list(self.get_hints())}

        frame = ttk.Frame(dlg, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)

        msg = (
            "Create a password or PIN for Semi-secure notes:"
            if setup_mode
            else "Enter password or PIN for Semi-secure notes:"
        )
        ttk.Label(frame, text=msg, font=("Helvetica", 10, "bold")).pack(anchor=tk.W, pady=(0, 8))

        pw_var = tk.StringVar()
        pw_entry = ttk.Entry(frame, textvariable=pw_var, show="*", width=32)
        pw_entry.pack(fill=tk.X, pady=(0, 6))
        pw_entry.focus_set()

        confirm_var = tk.StringVar()
        confirm_entry = None
        if setup_mode:
            ttk.Label(frame, text="Confirm password or PIN:").pack(anchor=tk.W)
            confirm_entry = ttk.Entry(frame, textvariable=confirm_var, show="*", width=32)
            confirm_entry.pack(fill=tk.X, pady=(0, 8))

        hints_box = None
        new_hint_var = tk.StringVar()
        if setup_mode:
            ttk.Label(frame, text="Optional hints (stored in plain text):").pack(anchor=tk.W)
            hints_box = tk.Listbox(frame, height=3, width=32)
            for h in result["hints"]:
                hints_box.insert(tk.END, h)
            hints_box.pack(fill=tk.X, pady=(2, 4))

            hint_row = ttk.Frame(frame)
            hint_row.pack(fill=tk.X, pady=(0, 8))
            hint_entry = ttk.Entry(hint_row, textvariable=new_hint_var)
            hint_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))

            def add_hint():
                val = new_hint_var.get().strip()
                if val:
                    result["hints"].append(val)
                    hints_box.insert(tk.END, val)
                    new_hint_var.set("")

            ttk.Button(hint_row, text="Add hint", command=add_hint).pack(side=tk.RIGHT)
        else:
            hints = self.get_hints()
            if hints:
                ttk.Label(frame, text="Hints:", font=("Helvetica", 9, "bold")).pack(anchor=tk.W, pady=(4, 2))
                for h in hints:
                    ttk.Label(frame, text=f"• {h}", font=("Helvetica", 9, "italic")).pack(anchor=tk.W)

        status_lbl = ttk.Label(frame, text="", foreground="#b00020", font=("Helvetica", 9))
        status_lbl.pack(anchor=tk.W, pady=(4, 4))

        def on_submit(event=None):
            pw = pw_var.get()
            if not pw:
                status_lbl.config(text="Password or PIN cannot be empty.")
                return
            if setup_mode:
                if pw != confirm_var.get():
                    status_lbl.config(text="Passwords do not match.")
                    return
                if new_hint_var.get().strip():
                    result["hints"].append(new_hint_var.get().strip())
                ok, err = self.configure_password(parent, pw, result["hints"])
                if not ok:
                    status_lbl.config(text=err)
                    return
                result["ok"] = True
                result["password"] = pw
                dlg.destroy()
            else:
                master = self._verify_password_against_meta(pw)
                if master is None:
                    status_lbl.config(text="Incorrect password or PIN.")
                    return
                self._unlocked_key = master
                result["ok"] = True
                result["password"] = pw
                dlg.destroy()

        def on_cancel():
            dlg.destroy()

        btn_row = ttk.Frame(frame)
        btn_row.pack(fill=tk.X, pady=(6, 0))
        ttk.Button(btn_row, text="Cancel", command=on_cancel).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btn_row, text="Save" if setup_mode else "Unlock", command=on_submit).pack(side=tk.RIGHT)

        pw_entry.bind("<Return>", on_submit)
        if confirm_entry is not None:
            confirm_entry.bind("<Return>", on_submit)
        dlg.protocol("WM_DELETE_WINDOW", on_cancel)

        dlg.update_idletasks()
        px = parent.winfo_rootx() + max(20, (parent.winfo_width() - dlg.winfo_reqwidth()) // 2)
        py = parent.winfo_rooty() + max(20, (parent.winfo_height() - dlg.winfo_reqheight()) // 2)
        dlg.geometry(f"+{px}+{py}")
        parent.wait_window(dlg)
        return result["ok"]

    def save_single_semi_secure_note(self, note_record, parent=None) -> bool:
        """
        Saves or updates a single note inside the Semi-secure pool without changing
        the active pool mode (used for one-off semi-secure notes from General mode).
        """
        win = parent or self.app
        key = self._unlocked_key
        if key is None:
            setup_needed = not bool(self.meta.get("semi_secure_configured"))
            if not self.prompt_password_dialog(win, setup_mode=setup_needed):
                return False
            key = self._unlocked_key
            if key is None:
                return False

        notes = self._read_encrypted_notes(SEMI_SECURE_DATA_FILE, key)
        existing_idx = next(
            (i for i, n in enumerate(notes) if isinstance(n, dict) and n.get("id") == note_record.get("id")),
            None,
        )
        if existing_idx is not None:
            notes[existing_idx] = note_record
        else:
            notes.insert(0, note_record)

        self._write_semi_secure_notes(notes, key)
        if not self.is_semi_secure_active():
            self._unlocked_key = None
        return True

    def _confirm_clear_open_work(self, target_pool: str, parent) -> bool:
        """Prompts before switching pools if a draft is in progress or notes are open."""
        from_label = "Semi-secure notes" if self.is_semi_secure_active() else "General notes"
        to_label = "Semi-secure notes" if target_pool == POOL_SEMI_SECURE else "General notes"

        if callable(getattr(self.app, "_add_note_leave_guard", None)):
            if not self.app._add_note_leave_guard():
                return False

        open_count = self._count_open_note_windows()
        if open_count > 0:
            msg = (
                f"Before switching from {from_label} to {to_label}, "
                f"you'll need to close the currently open notes.\n\n"
                f"Close open note window(s) now and continue?"
            )
            if not messagebox.askokcancel("Close Open Notes First", msg, parent=parent):
                return False
            if not self._close_all_open_note_windows():
                return False
        return True

    def select_pool(self, target_pool: str, parent=None, navigate_after=False) -> bool:
        """Switches between General notes and Semi-secure notes with prompts for open notes."""
        win = parent or self.app
        if target_pool == self.active_pool:
            return True

        if not self._confirm_clear_open_work(target_pool, win):
            return False

        if target_pool == POOL_GENERAL:
            self.active_pool = POOL_GENERAL
            self._unlocked_key = None
            self.app.load_data()
            self.refresh_ui_cues()
            if navigate_after and hasattr(self.app, "show_recent_page"):
                self.app.show_recent_page()
            return True

        if target_pool == POOL_SEMI_SECURE:
            setup_needed = not bool(self.meta.get("semi_secure_configured"))
            if not self.prompt_password_dialog(win, setup_mode=setup_needed):
                return False
            self.active_pool = POOL_SEMI_SECURE
            self.app.load_data()
            self.refresh_ui_cues()
            if navigate_after and hasattr(self.app, "show_recent_page"):
                self.app.show_recent_page()
            return True

        return False

    def exit_semi_secure_mode(self, parent=None):
        """Exits Semi-secure mode back to General notes and refreshes the main view."""
        if not self.is_semi_secure_active():
            return True
        return self.select_pool(POOL_GENERAL, parent=parent or self.app, navigate_after=True)

    def read_notes(self):
        if self.is_semi_secure_active():
            if self._unlocked_key is None:
                return []
            return self._read_encrypted_notes(SEMI_SECURE_DATA_FILE, self._unlocked_key)

        if os.path.exists(GENERAL_DATA_FILE):
            try:
                with open(GENERAL_DATA_FILE, "r", encoding="utf-8") as f:
                    loaded = yaml.safe_load(f) or []
                    return loaded if isinstance(loaded, list) else []
            except Exception:
                return []
        return []

    def write_notes(self, notes_list):
        if self.is_semi_secure_active():
            if self._unlocked_key is None:
                return False
            self._write_semi_secure_notes(notes_list, self._unlocked_key)
            return True

        with open(GENERAL_DATA_FILE, "w", encoding="utf-8") as f:
            yaml.dump(notes_list, f, default_flow_style=False, allow_unicode=True)
        return True

    def register_pool_banner(self, parent_frame):
        """Creates and registers a top-of-view pool indicator bar with an Exit button in Semi-secure mode."""
        bar = tk.Frame(parent_frame, padx=8, pady=3)
        bar.pack(fill=tk.X, pady=(0, 6))

        lbl = tk.Label(
            bar,
            text=self.get_active_pool_label(),
            font=("Helvetica", 9, "bold"),
            anchor="w",
        )
        lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)

        exit_btn = tk.Button(
            bar,
            text="Exit Semi-secure mode",
            font=("Helvetica", 8, "bold"),
            padx=8,
            pady=1,
            command=lambda: self.exit_semi_secure_mode(parent=self.app),
        )

        self._banner_bars = [item for item in self._banner_bars if item[0].winfo_exists()]
        self._banner_bars.append((bar, lbl, exit_btn))
        self._apply_cue_to_banner(bar, lbl, exit_btn)
        return bar

    def register_border_target(self, widget):
        """Registers a container widget to receive a red border when Semi-secure is active."""
        self._border_targets = [w for w in self._border_targets if w.winfo_exists()]
        self._border_targets.append(widget)
        self._apply_cue_to_border(widget)

    def _apply_cue_to_banner(self, bar, lbl, exit_btn):
        if not bar.winfo_exists():
            return
        if self.is_semi_secure_active():
            bar.config(bg="#fdecea")
            lbl.config(
                text=self.get_active_pool_label(),
                bg="#fdecea",
                fg="#b00020",
            )
            if not exit_btn.winfo_ismapped():
                exit_btn.pack(side=tk.RIGHT)
        else:
            bar.config(bg="#eef2f6")
            lbl.config(
                text=self.get_active_pool_label(),
                bg="#eef2f6",
                fg="#222222",
            )
            if exit_btn.winfo_ismapped():
                exit_btn.pack_forget()

    def _apply_cue_to_border(self, widget):
        if not widget.winfo_exists():
            return
        try:
            if self.is_semi_secure_active():
                widget.config(highlightbackground="#cc0000", highlightcolor="#cc0000", highlightthickness=2)
            else:
                widget.config(highlightthickness=0)
        except Exception:
            pass

    def refresh_ui_cues(self):
        self._banner_bars = [item for item in self._banner_bars if item[0].winfo_exists()]
        for bar, lbl, exit_btn in self._banner_bars:
            self._apply_cue_to_banner(bar, lbl, exit_btn)

        self._border_targets = [w for w in self._border_targets if w.winfo_exists()]
        for w in self._border_targets:
            self._apply_cue_to_border(w)
