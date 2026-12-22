import re
from datetime import datetime
from typing import Optional


def find_dt_field(table) -> Optional[str]:
    for fn in table.field_names:
        if fn.upper() == "DT":
            return fn
    return None


def parse_dt(value) -> Optional[datetime]:
    """Parse the Dt column value from various formats and types."""
    if value is None:
        return None

    # Already a Python datetime
    if isinstance(value, datetime):
        return value

    # datetime.date or dbf.Date or similar with .year/.month/.day
    if hasattr(value, "year") and hasattr(value, "month") and hasattr(value, "day"):
        try:
            return datetime(int(value.year), int(value.month), int(value.day))
        except (ValueError, TypeError, AttributeError):
            pass

    # Convert to string and clean up
    text = str(value).strip()
    if not text:
        return None

    # Remove any null bytes, extra whitespace
    text = text.replace("\x00", "").strip()
    if not text:
        return None

    # Try standard strptime formats
    formats = [
        "%d/%m/%Y %I:%M:%S %p",   # 01/03/2026 08:44:14 AM
        "%m/%d/%Y %I:%M:%S %p",   # 03/01/2026 08:44:14 AM
        "%d/%m/%Y %H:%M:%S",      # 01/03/2026 08:44:14
        "%m/%d/%Y %H:%M:%S",      # 03/01/2026 08:44:14
        "%Y%m%d%H%M%S",           # 20260301084414
        "%Y%m%d",                 # 20260301
        "%d-%m-%Y %I:%M:%S %p",
        "%m-%d-%Y %I:%M:%S %p",
        "%d-%m-%Y %H:%M:%S",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue

    # Last resort: try to find any date-like pattern in the string
    # Pattern: DD/MM/YYYY or MM/DD/YYYY
    match = re.search(r'(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})', text)
    if match:
        a, b, y = int(match.group(1)), int(match.group(2)), int(match.group(3))
        # Try DD/MM/YYYY first
        try:
            return datetime(y, b, a)
        except ValueError:
            pass
        # Try MM/DD/YYYY
        try:
            return datetime(y, a, b)
        except ValueError:
            pass

    # Pattern: YYYY-MM-DD or YYYYMMDD
    match = re.search(r'(\d{4})[/\-]?(\d{2})[/\-]?(\d{2})', text)
    if match:
        try:
            return datetime(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            pass

    return None


def is_locked(path: str) -> bool:
    """
    Return True if file appears to be locked by another process.
    On Windows, opening rb+ will fail if another process holds a deny-write handle.
    """
    import os
    if not os.path.isfile(path):
        return False
    try:
        with open(path, 'rb+'):
            return False
    except Exception:
        return True