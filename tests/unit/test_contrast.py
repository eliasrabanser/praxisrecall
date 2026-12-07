"""
Contrast of the colours of the user interface (NFA-13, WCAG 2.2, 1.4.3).

The test reads the stylesheet and computes the contrast ratio of every
text colour with the backgrounds it appears on, as a contrast checker
does. Rules with text and background colour are checked as a pair;
text colours of other rules are checked on the light page backgrounds
or, in the navigation, on its dark blue.
"""

import re
from pathlib import Path

import pytest

STYLESHEET = (
    Path(__file__).resolve().parents[2]
    / "src"
    / "praxisrecall"
    / "web"
    / "static"
    / "css"
    / "app.css"
)
#: Minimum contrast ratio of normal text (WCAG 2.2, 1.4.3, NFA-13).
MINIMUM = 4.5
#: Text of the navigation on its dark backgrounds.
NAVIGATION = (".sidebar", ".brand", ".nav-link", ".user-", ".due-filter a[")
#: Decorative characters hidden from screen readers, such as the dot
#: between facts; WCAG exempts pure decoration from 1.4.3.
DECORATIVE = (".dot",)
#: Opacity of completed appointments in the calendar.
COMPLETED_OPACITY = 0.75


def rules() -> list[tuple[str, dict[str, str]]]:
    """Return selector and declarations of every rule of the stylesheet."""
    css = re.sub(
        r"/\*.*?\*/", "", STYLESHEET.read_text(encoding="utf-8"), flags=re.S
    )
    found = []
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        declarations = dict(
            (name.strip(), value.strip())
            for name, value in re.findall(r"([\w-]+)\s*:\s*([^;]+);", body)
        )
        found.append((" ".join(selector.split()), declarations))
    return found


def variables() -> dict[str, str]:
    """Return the colour variables of :root by name."""
    root = dict(rules())[":root"]
    return {
        name: value for name, value in root.items() if value.startswith("#")
    }


def colour(value: str) -> str | None:
    """Resolve a colour value to #rrggbb, or None if it is no colour."""
    match = re.fullmatch(r"var\((--[\w-]+)\)", value)
    if match:
        value = variables().get(match.group(1), "")
    if re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return value.lower()
    return None


def channels(hex_colour: str) -> tuple[float, float, float]:
    """Return the red, green and blue channel between 0 and 1."""
    return tuple(int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5))


def luminance(hex_colour: str) -> float:
    """Return the relative luminance of a colour (WCAG 2.2)."""
    linear = [
        part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4
        for part in channels(hex_colour)
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(first: str, second: str) -> float:
    """Return the contrast ratio of two colours, from 1 to 21."""
    lighter, darker = sorted(
        (luminance(first), luminance(second)), reverse=True
    )
    return (lighter + 0.05) / (darker + 0.05)


def blend(front: str, back: str, opacity: float) -> str:
    """Return the colour of front with an opacity over back."""
    mixed = [
        round((f * opacity + b * (1 - opacity)) * 255)
        for f, b in zip(channels(front), channels(back), strict=True)
    ]
    return "#" + "".join(f"{part:02x}" for part in mixed)


def test_contrast_formula_matches_wcag():
    """Black on white is 21 : 1, equal colours are 1 : 1."""
    assert contrast("#000000", "#ffffff") == pytest.approx(21)
    assert contrast("#777777", "#777777") == pytest.approx(1)
    assert contrast("#767676", "#ffffff") == pytest.approx(4.54, abs=0.01)


def test_text_on_its_own_background():
    """Badges, chips, messages and buttons have readable text."""
    checked = 0
    for selector, declarations in rules():
        text = colour(declarations.get("color", ""))
        background = colour(
            declarations.get("background", "")
            or declarations.get("background-color", "")
        )
        if text and background:
            ratio = contrast(text, background)
            assert ratio >= MINIMUM, (selector, text, background, ratio)
            checked += 1
    assert checked >= 25


def test_text_on_the_page_backgrounds():
    """Text colours without own background are readable on every page."""
    palette = variables()
    light = (palette["--color-cream"], palette["--color-surface"])
    dark = (palette["--color-navy"], palette["--color-navy-active"])
    checked = 0
    for selector, declarations in rules():
        text = colour(declarations.get("color", ""))
        if (
            not text
            or "background" in declarations
            or "background-color" in declarations
        ):
            continue
        if selector.startswith(DECORATIVE):
            continue
        backgrounds = dark if selector.startswith(NAVIGATION) else light
        for background in backgrounds:
            ratio = contrast(text, background)
            assert ratio >= MINIMUM, (selector, text, background, ratio)
            checked += 1
    assert checked >= 60


def test_appointments_in_the_calendar():
    """Text on every kind of appointment, also completed ones (US-13)."""
    palette = variables()
    ink, surface = palette["--color-ink"], palette["--color-surface"]
    kinds = {
        selector: declarations["--kind-bg"]
        for selector, declarations in rules()
        if selector.startswith(".kind-") and "--kind-bg" in declarations
    }
    assert len(kinds) == 5
    for selector, background in kinds.items():
        assert contrast(ink, background) >= MINIMUM, selector
        faded = contrast(
            blend(ink, surface, COMPLETED_OPACITY),
            blend(background, surface, COMPLETED_OPACITY),
        )
        assert faded >= MINIMUM, (selector, faded)
