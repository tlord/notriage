import re
import webbrowser
from tkinter import messagebox


POPULAR_TLDS = {
    "com",
    "org",
    "edu",
    "net",
    "info",
    "gov",
    "mil",
    "int",
    "io",
    "co",
    "ai",
    "app",
    "dev",
    "me",
    "tv",
    "us",
    "uk",
    "ca",
    "de",
    "fr",
    "hr",
    "ch",
    "at",
}

TRAILING_PUNCT = ').,!?:;"\'”’]>'

# Matches explicit http(s) URLs or bare domain.tld strings (optionally with path/query/fragment).
LINK_PATTERN = re.compile(
    r"(?i)\b(?:https?://[^\s<>()]+|(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}(?:/[^\s<>()]*)?)"
)


class LinkHelper:
    """Detects, styles, and opens hyperlinks inside read-only Tkinter Text widgets."""

    DEFAULT_STYLE = "bold"
    DEFAULT_COLOR = "#1a5fb4"
    VALID_STYLES = ("plain", "bold", "italic", "underline", "color")

    @classmethod
    def get_default_settings(cls):
        return {
            "links_clickable": True,
            "link_display_style": cls.DEFAULT_STYLE,
            "link_color": cls.DEFAULT_COLOR,
        }

    @staticmethod
    def _clean_match_bounds(text_str, start_idx, end_idx):
        candidate = text_str[start_idx:end_idx]
        while candidate and candidate[-1] in TRAILING_PUNCT:
            # Keep balanced closing parenthesis if an opening parenthesis was inside the URL.
            if candidate[-1] == ")" and candidate.count("(") >= candidate.count(")"):
                break
            candidate = candidate[:-1]
            end_idx -= 1
        return start_idx, end_idx, candidate

    @classmethod
    def _is_valid_link_candidate(cls, candidate):
        if not candidate:
            return False
        low = candidate.lower()
        if low.startswith(("http://", "https://")):
            return len(low) > len("https://x.yz")

        host_part = low.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
        parts = host_part.split(".")
        if len(parts) < 2:
            return False
        tld = parts[-1]
        if tld in POPULAR_TLDS:
            return True
        # Allow multi-segment paths/queries on other valid TLDs while avoiding accidental words.
        return ("/" in low or "?" in low) and re.match(r"^[a-z]{2,24}$", tld) is not None

    @classmethod
    def find_link_spans(cls, text_str):
        """Returns a list of (start_char_index, end_char_index, raw_link_text) tuples."""
        if not text_str:
            return []
        spans = []
        for match in LINK_PATTERN.finditer(text_str):
            s_idx, e_idx, cleaned = cls._clean_match_bounds(text_str, match.start(), match.end())
            if e_idx > s_idx and cls._is_valid_link_candidate(cleaned):
                spans.append((s_idx, e_idx, cleaned))
        return spans

    @staticmethod
    def normalize_url_for_open(raw_url):
        cleaned = (raw_url or "").strip().strip(TRAILING_PUNCT)
        if not cleaned:
            return ""
        if re.match(r"(?i)^https?://", cleaned):
            return cleaned
        return f"https://{cleaned}"

    @classmethod
    def open_url(cls, raw_url, parent=None):
        target_url = cls.normalize_url_for_open(raw_url)
        if not target_url:
            return False
        try:
            opened = webbrowser.open(target_url, new=2)
            if not opened:
                messagebox.showwarning(
                    "Browser Warning",
                    f"Could not confirm browser launch for:\n{target_url}",
                    parent=parent,
                )
            return bool(opened)
        except Exception as exc:
            messagebox.showerror(
                "Link Error",
                f"Failed to open link:\n{target_url}\n\n{exc}",
                parent=parent,
            )
            return False

    @classmethod
    def apply_links_to_text_widget(
        cls,
        text_widget,
        text_str,
        clickable=True,
        style_mode=None,
        link_color=None,
        start_index="1.0",
        parent=None,
    ):
        """
        Tags detected URLs in a read-only tk.Text widget starting at `start_index`.
        Applies visual style from `style_mode` and binds click/hover when `clickable` is True.
        """
        tag_name = "notriage_link"
        text_widget.tag_delete(tag_name)

        spans = cls.find_link_spans(text_str)
        if not spans:
            text_widget.config(cursor="")
            return

        chosen_style = (style_mode or cls.DEFAULT_STYLE).strip().lower()
        if chosen_style not in cls.VALID_STYLES:
            chosen_style = cls.DEFAULT_STYLE
        chosen_color = (link_color or cls.DEFAULT_COLOR).strip() or cls.DEFAULT_COLOR

        tag_kwargs = {}
        if chosen_style == "bold":
            tag_kwargs["font"] = ("Helvetica", 9, "bold")
        elif chosen_style == "italic":
            tag_kwargs["font"] = ("Helvetica", 9, "italic")
        elif chosen_style == "underline":
            tag_kwargs["underline"] = True
        elif chosen_style == "color":
            tag_kwargs["foreground"] = chosen_color

        text_widget.tag_configure(tag_name, **tag_kwargs)

        for idx_num, (s_char, e_char, raw_url) in enumerate(spans):
            span_tag = f"{tag_name}_{idx_num}"
            start_pos = f"{start_index} + {s_char} chars"
            end_pos = f"{start_index} + {e_char} chars"
            text_widget.tag_add(tag_name, start_pos, end_pos)
            text_widget.tag_add(span_tag, start_pos, end_pos)
            text_widget.tag_raise(span_tag)

            if clickable:
                text_widget.tag_bind(
                    span_tag,
                    "<Button-1>",
                    lambda event, u=raw_url: (cls.open_url(u, parent=parent), "break")[1],
                )
                text_widget.tag_bind(
                    span_tag,
                    "<Enter>",
                    lambda event, w=text_widget: w.config(cursor="hand2"),
                )
                text_widget.tag_bind(
                    span_tag,
                    "<Leave>",
                    lambda event, w=text_widget: w.config(cursor=""),
                )
            else:
                text_widget.tag_unbind(span_tag, "<Button-1>")
                text_widget.tag_unbind(span_tag, "<Enter>")
                text_widget.tag_unbind(span_tag, "<Leave>")
