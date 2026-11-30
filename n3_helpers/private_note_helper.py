import base64
import hashlib
import hmac
import os
import secrets
import time
import tkinter as tk
from tkinter import messagebox, ttk
import yaml
import zlib


CONFIG_DIR = os.path.expanduser("~/.config/notriage")
META_FILE = os.path.join(CONFIG_DIR, "private_note_meta.yaml")

PROTECTED_TAGS = {"private", "hush"}
UNLOCK_TTL_SECONDS = 20 * 60

FORMAT_VERSION = "v1"
PBKDF2_ITERATIONS = 200_000
LOCKED_CONTENT_PLACEHOLDER = "[Locked private/hush note — unlock with password or PIN to view]"


class PrivateNoteHelper:
    """Manages password/PIN auth, 20-minute unlock TTL, and per-note encryption for 'private' or 'hush' tags."""

    def __init__(self, app=None):
        self.app = app
        self._unlocked_key = None
        self._unlocked_until = 0.0
        os.makedirs(CONFIG_DIR, exist_ok=True)
        self.meta = self._load_meta()

    def _load_meta(self):
        default_meta = {
            "configured": False,
            "salt_b64": "",
            "verifier_b64": "",
            "hints": [],
        }
        if not os.path.exists(META_FILE):
            return default_meta
        try:
            with open(META_FILE, "r", encoding="utf-8") as f:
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
            with open(META_FILE, "w", encoding="utf-8") as f:
                yaml.dump(self.meta, f, default_flow_style=False, allow_unicode=True)
        except Exception:
            pass

    @staticmethod
    def has_protected_tag(note_or_tags) -> bool:
        if isinstance(note_or_tags, dict):
            tags = note_or_tags.get("tags", [])
        else:
            tags = note_or_tags or []
        return any(str(t).strip().lower() in PROTECTED_TAGS for t in tags)

    def is_unlocked(self) -> bool:
        if self._unlocked_key is None:
            return False
        if time.monotonic() >= self._unlocked_until:
            self.lock_now()
            return False
        return True

    def lock_now(self):
        self._unlocked_key = None
        self._unlocked_until = 0.0

    def remaining_seconds(self) -> int:
        if not self.is_unlocked():
            return 0
        return max(0, int(self._unlocked_until - time.monotonic()))

    def get_hints(self):
        return [str(h) for h in self.meta.get("hints", []) if str(h).strip()]

    def set_hints(self, hints_list):
        cleaned = [h.strip() for h in hints_list if isinstance(h, str) and h.strip()]
        self.meta["hints"] = cleaned
        self._save_meta()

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

    def _make_verifier(self, mac_key: bytes) -> str:
        tag = hmac.new(mac_key, b"notriage-private-tag-v1-verifier", hashlib.sha256).digest()
        return base64.b64encode(tag).decode("ascii")

    def configure_password(self, password: str, hints_list=None):
        if not password:
            return False, "Password or PIN cannot be empty."
        salt = secrets.token_bytes(16)
        master = self._derive_master_key(password, salt)
        _, mac_key = self._split_keys(master)

        self.meta["configured"] = True
        self.meta["salt_b64"] = base64.b64encode(salt).decode("ascii")
        self.meta["verifier_b64"] = self._make_verifier(mac_key)
        if hints_list is not None:
            self.meta["hints"] = [h.strip() for h in hints_list if h.strip()]
        self._save_meta()

        self._unlocked_key = master
        self._unlocked_until = time.monotonic() + UNLOCK_TTL_SECONDS
        return True, "Password or PIN saved (unlocked for 20 minutes)."

    def _verify_password(self, password: str):
        if not self.meta.get("configured"):
            return None
        try:
            salt = base64.b64decode(self.meta["salt_b64"].encode("ascii"))
            expected_b64 = self.meta["verifier_b64"]
        except Exception:
            return None
        master = self._derive_master_key(password, salt)
        _, mac_key = self._split_keys(master)
        actual_b64 = self._make_verifier(mac_key)
        if hmac.compare_digest(actual_b64, expected_b64):
            return master
        return None

    def _keystream_xor(self, data: bytes, enc_key: bytes, nonce: bytes) -> bytes:
        out = bytearray(len(data))
        counter = 0
        offset = 0
        total = len(data)
        while offset < total:
            block = hashlib.sha256(enc_key + nonce + counter.to_bytes(8, "big")).digest()
            take = min(32, total - offset)
            for i in range(take):
                out[offset + i] = data[offset + i] ^ block[i]
            offset += take
            counter += 1
        return bytes(out)

    def encrypt_text(self, plain_text: str, master_key: bytes) -> str:
        enc_key, mac_key = self._split_keys(master_key)
        salt = secrets.token_bytes(16)
        nonce = secrets.token_bytes(16)
        compressed = zlib.compress(plain_text.encode("utf-8"), level=6)
        cipher = self._keystream_xor(compressed, enc_key, nonce)
        mac = hmac.new(
            mac_key,
            f"{FORMAT_VERSION}|".encode("ascii") + salt + nonce + cipher,
            hashlib.sha256,
        ).digest()
        packed = salt + nonce + cipher + mac
        return f"{FORMAT_VERSION}:" + base64.b64encode(packed).decode("ascii")

    def decrypt_text(self, encoded_payload: str, master_key: bytes):
        if not encoded_payload or ":" not in encoded_payload:
            return None
        ver, b64_part = encoded_payload.split(":", 1)
        if ver != FORMAT_VERSION:
            return None
        try:
            packed = base64.b64decode(b64_part.encode("ascii"))
            if len(packed) < 16 + 16 + 32:
                return None
            salt = packed[:16]
            nonce = packed[16:32]
            mac = packed[-32:]
            cipher = packed[32:-32]
            enc_key, mac_key = self._split_keys(master_key)
            expected_mac = hmac.new(
                mac_key,
                f"{FORMAT_VERSION}|".encode("ascii") + salt + nonce + cipher,
                hashlib.sha256,
            ).digest()
            if not hmac.compare_digest(mac, expected_mac):
                return None
            compressed = self._keystream_xor(cipher, enc_key, nonce)
            return zlib.decompress(compressed).decode("utf-8")
        except Exception:
            return None

    def prompt_password_dialog(self, parent, setup_mode=False, reason_text=""):
        """Prompts for password/PIN to set up or unlock a 20-minute private/hush window."""
        win = parent or self.app
        dlg = tk.Toplevel(win)
        dlg.title("Set Password / PIN" if setup_mode else "Unlock Private / Hush Notes")
        dlg.transient(win)
        dlg.grab_set()
        dlg.resizable(False, False)

        result = {"ok": False, "hints": list(self.get_hints())}

        frame = ttk.Frame(dlg, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)

        if reason_text:
            ttk.Label(frame, text=reason_text, font=("Helvetica", 9), wraplength=340).pack(anchor=tk.W, pady=(0, 8))

        prompt_msg = (
            "Create a password or PIN for 'private' and 'hush' notes:"
            if setup_mode
            else "Enter password or PIN (unlocks for 20 minutes):"
        )
        ttk.Label(frame, text=prompt_msg, font=("Helvetica", 10, "bold")).pack(anchor=tk.W, pady=(0, 6))

        pw_var = tk.StringVar()
        pw_entry = ttk.Entry(frame, textvariable=pw_var, show="*", width=34)
        pw_entry.pack(fill=tk.X, pady=(0, 6))
        pw_entry.focus_set()

        confirm_var = tk.StringVar()
        confirm_entry = None
        if setup_mode:
            ttk.Label(frame, text="Confirm password or PIN:").pack(anchor=tk.W)
            confirm_entry = ttk.Entry(frame, textvariable=confirm_var, show="*", width=34)
            confirm_entry.pack(fill=tk.X, pady=(0, 8))

        hints_box = None
        new_hint_var = tk.StringVar()
        if setup_mode:
            ttk.Label(frame, text="Optional hints (stored in plain text):").pack(anchor=tk.W)
            hints_box = tk.Listbox(frame, height=3, width=34)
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
                    status_lbl.config(text="Passwords or PINs do not match.")
                    return
                if new_hint_var.get().strip():
                    result["hints"].append(new_hint_var.get().strip())
                ok, err = self.configure_password(pw, result["hints"])
                if not ok:
                    status_lbl.config(text=err)
                    return
                result["ok"] = True
                dlg.destroy()
            else:
                master = self._verify_password(pw)
                if master is None:
                    status_lbl.config(text="Incorrect password or PIN.")
                    return
                self._unlocked_key = master
                self._unlocked_until = time.monotonic() + UNLOCK_TTL_SECONDS
                result["ok"] = True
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
        px = win.winfo_rootx() + max(20, (win.winfo_width() - dlg.winfo_reqwidth()) // 2)
        py = win.winfo_rooty() + max(20, (win.winfo_height() - dlg.winfo_reqheight()) // 2)
        dlg.geometry(f"+{px}+{py}")
        win.wait_window(dlg)
        return result["ok"]

    def ensure_unlocked(self, parent=None, reason_text="") -> bool:
        """Ensures the 20-minute unlock window is active; prompts for setup or unlock if needed."""
        if self.is_unlocked():
            return True
        setup_needed = not bool(self.meta.get("configured"))
        return self.prompt_password_dialog(parent or self.app, setup_mode=setup_needed, reason_text=reason_text)

    def prepare_for_disk_write(self, notes_list, parent=None):
        """Returns a copy of notes_list safe for YAML disk storage with protected notes encrypted."""
        out = []
        for item in notes_list:
            if not isinstance(item, dict):
                out.append(item)
                continue
            rec = dict(item)
            if self.has_protected_tag(rec):
                plain_body = rec.get("_plain_content")
                if plain_body is None:
                    existing_payload = rec.get("private_payload", "")
                    if existing_payload and self.is_unlocked():
                        decrypted = self.decrypt_text(existing_payload, self._unlocked_key)
                        plain_body = decrypted if decrypted is not None else rec.get("content", "")
                    else:
                        plain_body = rec.get("content", "")
                if plain_body != LOCKED_CONTENT_PLACEHOLDER and self.is_unlocked():
                    rec["private_payload"] = self.encrypt_text(plain_body, self._unlocked_key)
                elif not rec.get("private_payload"):
                    rec["private_payload"] = ""
                rec["content"] = LOCKED_CONTENT_PLACEHOLDER
                rec.pop("_plain_content", None)
            else:
                rec.pop("private_payload", None)
                rec.pop("_plain_content", None)
            out.append(rec)
        return out

    def reveal_note_content(self, note: dict, parent=None, reason_text=""):
        """Returns decrypted content string for a protected note if unlocked (prompting if needed), else None."""
        if not self.has_protected_tag(note):
            return note.get("content", "")

        if not self.ensure_unlocked(parent=parent, reason_text=reason_text):
            return None

        payload = note.get("private_payload", "")
        if payload:
            decrypted = self.decrypt_text(payload, self._unlocked_key)
            if decrypted is not None:
                note["_plain_content"] = decrypted
                return decrypted

        cached = note.get("_plain_content")
        if cached is not None:
            return cached

        raw = note.get("content", "")
        if raw and raw != LOCKED_CONTENT_PLACEHOLDER:
            note["_plain_content"] = raw
            return raw

        return ""
