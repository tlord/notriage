import datetime
import os
import re


def _build_primer_notes(run_date_str):
    return [
        {
            "id": f"nt-primer-01-{run_date_str.replace('-', '')}",
            "date": run_date_str,
            "primary_tag": "notriage",
            "tags": ["notriage", "software", "help", "primer"],
            "title": "Welcome to Notriage!",
            "content": (
                "Hi! This is Notriage, a utility for taking notes, or organizing existing ones. "
                "Unless you're reading this note outside of the Notriage app, in which case it's "
                "just a text file that's *intended* to be read in the Notriage app. Hey, things "
                "happen, and it's meant to be readable by a plain-text editor, too.\n\n"
                "I'm going on the assumption that you're using Notriage, though.\n\n"
                "In that case, you can:\n"
                "- edit this note's content (go ahead! try it!)\n"
                "- add, delete, or edit the listed tags. You can supply a tag like \"dandelion\" "
                "or \"goathead\" or \"frumph\" without harming anything.\n"
                "- delete this note (don't worry: you can regenerate it from the About & Help section)"
            ),
            "created_at": datetime.datetime.now().isoformat(),
        },
        {
            "id": f"nt-primer-02-{run_date_str.replace('-', '')}",
            "date": run_date_str,
            "primary_tag": "notriage",
            "tags": ["notriage", "software", "help", "primer", "tags", "florpy"],
            "title": "A bit about tags",
            "content": (
                "Notriage uses tags (small text descriptors) to describe notes. If you visit "
                "\"Browse tags\" in the main menu to the left, you will see a list of the tags "
                "that are currently in use.\n\n"
                "Every note has at least one tag. If there are none supplied along with a note, "
                "it will be at least tagged \"sort\" -- so you know to sort it!\n\n"
                "Adding, deleting, or editing tags is simple. Just open a note to edit (or start "
                "a new note) and click in the tags field, then type away.\n\n"
                "Tags don't have spaces, so \"PBS Newshour\" is not a valid tag. \"PBS-Newshour\" "
                "is, though -- it's just a little long. I suggest 10 or fewer characters.\n\n"
                "Tags don't care about spelling; you can use your own abbreviations (abbrevs) or "
                "other shorthand (like \"Geo101\" or \"POTUS\"). You can use nonsense words, too, "
                "like \"florpy.\""
            ),
            "created_at": datetime.datetime.now().isoformat(),
        },
        {
            "id": f"nt-primer-03-{run_date_str.replace('-', '')}",
            "date": run_date_str,
            "primary_tag": "notriage",
            "tags": ["notriage", "software", "help", "ingestion", "primer"],
            "title": "Ingestion, not indigestion",
            "content": (
                "You may have a bunch of notes in text files; I know I do. If you want to import "
                "them to Notriage for easier sorting and reference, it's simple, and takes just a "
                "little bit of prep work to the text file, so Notriage knows where each note begins "
                "and ends.\n\n"
                "You can find more information and examples in the About & Help section, but here's "
                "the essence:\n\n"
                "(1) Be sure your note is in plain text -- Notriage will not be able to ingest "
                "complicated word-processing documents.\n\n"
                "(2) Surround each note with a separator  (\"$$$\" or \"///\" -- both work) on a "
                "line by itself.\n\n"
                "(3) If you want to include a date, some tags, or a title for the note, you can "
                "do so. Or you can leave them out, and Notriage will leave them blank for you to "
                "fill in later as you please.\n\n"
                "That should be enough to get started!"
            ),
            "created_at": datetime.datetime.now().isoformat(),
        },
    ]


class PrimerHelper:
    @staticmethod
    def build_primer_notes(run_date=None):
        if isinstance(run_date, datetime.datetime):
            date_str = run_date.strftime("%Y-%m-%d")
        elif isinstance(run_date, datetime.date):
            date_str = run_date.strftime("%Y-%m-%d")
        elif isinstance(run_date, str) and run_date.strip():
            date_str = run_date.strip()
        else:
            date_str = datetime.date.today().strftime("%Y-%m-%d")
        return _build_primer_notes(date_str)

    @staticmethod
    def add_primer_notes_to_list(notes_list, run_date=None):
        target = list(notes_list) if isinstance(notes_list, list) else []
        primer_notes = PrimerHelper.build_primer_notes(run_date=run_date)
        existing_ids = {n.get("id") for n in target if isinstance(n, dict)}
        base_ts = int(datetime.datetime.now().timestamp() * 1000)
        for idx, note in enumerate(primer_notes):
            if note["id"] in existing_ids:
                slug = re.sub(r"[^a-zA-Z0-9]", "", note.get("title", "primer"))[:10] or "primer"
                note["id"] = f"nt-{base_ts + idx}-{slug}"
            target.append(note)
        return target, len(primer_notes)

    @staticmethod
    def populate_initial_pool(app_instance, run_date=None):
        if app_instance is None:
            return 0
        if not isinstance(getattr(app_instance, "notes_data", None), list):
            app_instance.notes_data = []
        app_instance.notes_data, added = PrimerHelper.add_primer_notes_to_list(
            app_instance.notes_data, run_date=run_date
        )
        if hasattr(app_instance, "save_data"):
            app_instance.save_data()
        return added
