import re
import datetime

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


def _build_valid_iso(year: int, month: int, day: int):
    """Validates year/month/day and returns ('YYYY-MM-DD', True), or None if invalid."""
    try:
        dt = datetime.date(year, month, day)
        return dt.strftime("%Y-%m-%d"), True
    except ValueError:
        return None


def _expand_two_digit_year(yy: int) -> int:
    """Expands 2-digit year into 2000s (e.g., 06 -> 2006, 26 -> 2026)."""
    return 2000 + yy


def normalize_date(raw_str: str, default_year: int = None) -> tuple[str, bool]:
    """
    Liberally parses human-entered dates into descending ISO format ('YYYY-MM-DD').
    On numeric ambiguity (e.g. '06/07/08'), assumes Year-Month-Day.
    Returns (iso_date_str, is_valid).
    """
    if not raw_str or not raw_str.strip():
        return "YYYY-MM-DD", False

    if default_year is None:
        default_year = datetime.date.today().year

    # Strip optional leading 'date:' or 'date ' label
    s = re.sub(r'^\s*date\s*:?\s*', '', raw_str, flags=re.IGNORECASE).strip()
    if not s:
        return "YYYY-MM-DD", False

    # Preserve existing placeholder support (e.g. 2026-MM-DD or YYYY-MM-DD)
    if re.match(r'^(20\d{2}|YYYY|20Y{2}|202Y)-(MM|\d{2})-(DD|\d{2})$', s, re.IGNORECASE):
        return s.upper(), True

    # Normalize punctuation: remove periods/commas, collapse slashes/dashes/spaces
    cleaned = re.sub(r'[.,]+', ' ', s)
    cleaned = re.sub(r'[/\-]+', ' ', cleaned)
    tokens = [t for t in cleaned.split() if t]

    if not tokens or len(tokens) > 3:
        return "YYYY-MM-DD", False

    # --- CASE A: Named month present (e.g., 'Nov 26 2026', '14 Nov 2026', '2026 Nov 14', 'Nov 26') ---
    month_idx = None
    month_val = None
    for i, tok in enumerate(tokens):
        low = tok.lower()
        if low in MONTH_MAP:
            if month_val is not None:
                return "YYYY-MM-DD", False  # Two month names in one line -> not a date
            month_idx = i
            month_val = MONTH_MAP[low]

    if month_val is not None:
        rem = [t for i, t in enumerate(tokens) if i != month_idx]
        if not all(t.isdigit() for t in rem):
            return "YYYY-MM-DD", False

        if len(rem) == 1:
            # Yearless date like 'Nov. 26' or '26 Nov'
            day_val = int(rem[0])
            res = _build_valid_iso(default_year, month_val, day_val)
            return res if res else ("YYYY-MM-DD", False)

        if len(rem) == 2:
            a, b = rem[0], rem[1]
            # 4-digit year first: '2026 Nov 15' or '2026 15 Nov'
            if len(a) == 4:
                res = _build_valid_iso(int(a), month_val, int(b))
                return res if res else ("YYYY-MM-DD", False)
            # 4-digit year last: 'Nov 14 2026' or '14 Nov 2026'
            if len(b) == 4:
                res = _build_valid_iso(int(b), month_val, int(a))
                return res if res else ("YYYY-MM-DD", False)
            # 2-digit year handling when month is named
            if month_idx == 0:
                # 'Nov 14 26' -> month, day, year
                res = _build_valid_iso(_expand_two_digit_year(int(b)), month_val, int(a))
                return res if res else ("YYYY-MM-DD", False)
            if month_idx == 1:
                # '26 Nov 14' -> Y-M-D if first > 31 else D-M-Y if second > 31, else assume Y-M-D
                if int(b) > 31:
                    res = _build_valid_iso(_expand_two_digit_year(int(b)), month_val, int(a))
                else:
                    res = _build_valid_iso(_expand_two_digit_year(int(a)), month_val, int(b))
                return res if res else ("YYYY-MM-DD", False)

        return "YYYY-MM-DD", False

    # --- CASE B: Purely numeric dates ---
    # Support compact 6-digit ('261127') or 8-digit ('20261127') strings
    if len(tokens) == 1 and tokens[0].isdigit():
        raw_num = tokens[0]
        if len(raw_num) == 8:
            tokens = [raw_num[:4], raw_num[4:6], raw_num[6:8]]
        elif len(raw_num) == 6:
            tokens = [raw_num[:2], raw_num[2:4], raw_num[4:6]]
        else:
            return "YYYY-MM-DD", False

    if len(tokens) != 3 or not all(t.isdigit() for t in tokens):
        return "YYYY-MM-DD", False

    t0, t1, t2 = tokens
    n0, n1, n2 = int(t0), int(t1), int(t2)

    # 4-digit year first: '2026-11-27' (or transposed '2026-26-11')
    if len(t0) == 4:
        res = _build_valid_iso(n0, n1, n2)
        if res:
            return res
        # Kindness fallback: if month > 12 and day <= 12, try swapping month/day
        if n1 > 12 and n2 <= 12:
            res_swapped = _build_valid_iso(n0, n2, n1)
            if res_swapped:
                return res_swapped
        return "YYYY-MM-DD", False

    # 4-digit year last: '11-14-2026' or '14-11-2026'
    if len(t2) == 4:
        # Try Month-Day-Year first, then Day-Month-Year if month > 12
        res = _build_valid_iso(n2, n0, n1)
        if res:
            return res
        res_dmy = _build_valid_iso(n2, n1, n0)
        if res_dmy:
            return res_dmy
        return "YYYY-MM-DD", False

    # Ambiguous 2-digit groups (e.g., '06/07/08' or '26-11-27'): assume Year-Month-Day
    if len(t0) <= 2 and len(t1) <= 2 and len(t2) <= 2:
        year_val = _expand_two_digit_year(n0)
        res = _build_valid_iso(year_val, n1, n2)
        if res:
            return res
        if n1 > 12 and n2 <= 12:
            res_swapped = _build_valid_iso(year_val, n2, n1)
            if res_swapped:
                return res_swapped

    return "YYYY-MM-DD", False
