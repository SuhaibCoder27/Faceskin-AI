"""Reads and checks the values typed into forms."""
import re


class FormError(ValueError):
    pass


def number(form, name: str, label: str, low: float, high: float,
           required: bool = True, integer: bool = False):
    text = (form.get(name) or "").strip()
    if not text:
        if required:
            raise FormError(f"{label} is required.")
        return None
    try:
        value = int(text) if integer else float(text)
    except ValueError:
        raise FormError(f"{label} must be a {'whole ' if integer else ''}number.")
    if not low <= value <= high:       # also rejects "nan" and "inf"
        raise FormError(f"{label} must be between {low:g} and {high:g}.")
    return value


def choice(form, name: str, label: str, allowed, required: bool = True):
    value = (form.get(name) or "").strip()
    if not value:
        if required:
            raise FormError(f"Please choose {label.lower()}.")
        return None
    if value not in allowed:
        raise FormError(f"{label} has an unknown value.")
    return value


def choices(form, name: str, allowed) -> list:
    return [v for v in form.getlist(name) if v in allowed]


def words(form, name: str, max_items: int = 15) -> list:
    """Turn 'peanut, brinjal' into ['peanut', 'brinjal'] with safe characters only."""
    items = []
    for part in (form.get(name) or "")[:300].split(","):
        cleaned = re.sub(r"[^a-z \-]", "", part.strip().lower()).strip()
        if len(cleaned) >= 3 and cleaned not in items:
            items.append(cleaned)
    return items[:max_items]
