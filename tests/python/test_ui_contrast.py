"""Text colours must reach 4.5:1 on every surface they sit on, in both themes."""
import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[2] / "packages" / "ui" / "src" / "styles.css").read_text(encoding="utf-8")

SURFACES = ("paper", "sheet")
TEXT = ("ink", "graphite", "proof", "caution", "hold", "accent")
ON_WASH = ("proof", "caution", "hold", "accent")


def luminance(colour: str) -> float:
    channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def ratio(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def themes() -> dict[str, dict[str, str]]:
    blocks = re.findall(r":root(\[data-theme=\"dark\"\])?\s*\{(.*?)\}", CSS, re.S)
    found = {}
    for dark, body in blocks:
        found["dark" if dark else "light"] = dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", body))
    return found


def test_both_themes_are_defined():
    assert set(themes()) == {"light", "dark"}


def test_text_contrast():
    weak = []
    for theme, tokens in themes().items():
        pairs = [(fg, bg) for fg in TEXT for bg in SURFACES] + [(n, f"{n}-wash") for n in ON_WASH]
        for fg, bg in pairs:
            value = ratio(tokens[fg], tokens[bg])
            if value < 4.5:
                weak.append(f"{theme}: {fg} on {bg} {value:.2f}")
    assert not weak, weak
