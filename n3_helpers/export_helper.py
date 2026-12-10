### approx UTC: 2026-12-08, 21:17 (Texas time: 2026-12-08, 03:17 PM)

import os
import datetime

from flag_helper import FlagHelper


class ExportHelper:
    @staticmethod
    def export_notes(notes, query_type_label, query_value, counter_str):
        """
        Exports a list of notes to a clean Markdown file in a daily Desktop folder.
        """
        if not notes:
            return False, "No notes provided for export."

        flag_cfg = FlagHelper.load_config()
        sanitized_notes = []
        for n in notes:
            if isinstance(n, dict):
                rec = dict(n)
                if "tags" in rec and isinstance(rec["tags"], list):
                    rec["tags"] = FlagHelper.strip_valid_flag_tags(rec["tags"], cfg=flag_cfg)
                sanitized_notes.append(rec)
            else:
                sanitized_notes.append(n)

        today_str = datetime.date.today().strftime("%Y-%m-%d")
        desktop_path = os.path.expanduser("~/Desktop")
        export_folder_name = f"notriage-exports-{today_str}"
        export_folder_path = os.path.join(desktop_path, export_folder_name)

        try:
            os.makedirs(export_folder_path, exist_ok=True)
        except Exception as e:
            return False, f"Could not create export folder: {e}"

        # Clean up query value for file naming (e.g. tag name or search words)
        safe_value = "".join(c if c.isalnum() else "-" for c in query_value).strip("-").lower()
        if not safe_value:
            safe_value = "notes"

        file_name = f"notriage-export-{query_type_label}-{safe_value}-{today_str}-{counter_str}.md"
        file_path = os.path.join(export_folder_path, file_name)

        md_lines = []
        md_lines.append(f"# Notriage Export — {query_type_label}: {query_value}")
        md_lines.append(f"Exported on: {today_str} | Total Notes: {len(sanitized_notes)}")
        md_lines.append("\n---\n")

        for idx, note in enumerate(sanitized_notes):
            # Title handling
            title = note.get('title', '').strip()
            if not title or title == "(No title provided)":
                title_display = "(Untitled note)"
            else:
                title_display = title

            date_display = note.get('date', 'YYYY-MM-DD')
            content = note.get('content', '')

            # Format note structure (Title, Date beneath, content, no IDs or tags)
            md_lines.append(f"### {title_display}")
            md_lines.append(f"**Date:** {date_display}\n")
            md_lines.append(content)

            # Add a bold division between notes (except after the last one)
            if idx < len(sanitized_notes) - 1:
                md_lines.append("\n\n***\n\n")

        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write("\n".join(md_lines))
            return True, f"Successfully exported to:\n{file_path}"
        except Exception as e:
            return False, f"Failed to write export file: {e}"

### approx UTC: 2026-12-08, 21:17 (Texas time: 2026-12-08, 03:17 PM)
