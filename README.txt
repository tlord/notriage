The idea:

    Notriage is a simple information organizer.

    It can either act as a frontend for entering new notes, or ingest lightly-formatted notes contained in plaintext files (singly, or in batches).

    Notriage creates a better version (scannable / categorized / searchable) of those notes based on provided dates and tags. Tags and dates can be provided later, too.

Why?

    I have many scattered notes and text files, and would like to put them in to a more useful, more searchable, more unified format. I'll never capture them all, but so far, this has already proven useful. Also, I like tags.

Why not?

    (Because there are many such projects / apps / utilities out there that probably do a better job, and are in tune with subtleties about which I know nothing? Because this effort is obviously naive, and within the capabilities of any first-year-of-high-school actual programmer?) Those are decent reasons to ignore this!

Why else not?

    It is not a full, whole-system search utility; it can only find things within the pool of Notriage entries.
    It does not handle images; a scanned-in napkin sketch doesn't work
    It is inherently local (even if you could sync the notes file to a cloud repository)
    Though it's fast enough for single-person use with hundreds (thousands?) of notes,  it is a single-person application, not really suted for collaboration

Notes:

    Notriage is plain-text and YAML oriented. If everything but the file containing notes is lost, those notes should still be straightforwardly human-readable.

    So far, development has been conducted mostly using Gemini for the heavy lifting.
