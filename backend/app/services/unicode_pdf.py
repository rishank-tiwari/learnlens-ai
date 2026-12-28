"""Cross-platform Unicode font registration, HarfBuzz shaping, and ActualText PDF support.

Supports English/Latin, Hindi (Devanagari), Gujarati, and mathematical symbols identically
on Windows and Linux/Vercel using bundled SIL OFL 1.1 Google Noto static TrueType fonts.
"""

from __future__ import annotations

import html
import logging
import re
import threading
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import ShapedFragWord, ShapedStr, TTFont, makeShapedFragWord, shapeFragWord as _rl_shape_frag_word
from reportlab.platypus import Paragraph
from reportlab.platypus import paragraph as _rl_paragraph_module

logger = logging.getLogger(__name__)

FONTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

FONT_SANS = "LearnLensSans"
FONT_SANS_BOLD = "LearnLensSans-Bold"
FONT_DEVANAGARI = "LearnLensDevanagari"
FONT_DEVANAGARI_BOLD = "LearnLensDevanagari-Bold"
FONT_GUJARATI = "LearnLensGujarati"
FONT_GUJARATI_BOLD = "LearnLensGujarati-Bold"
FONT_MATH = "LearnLensMath"

_INDIC_FONTS = frozenset({
    FONT_DEVANAGARI,
    FONT_DEVANAGARI_BOLD,
    FONT_GUJARATI,
    FONT_GUJARATI_BOLD,
})

_FONT_SPECS: tuple[tuple[str, str, bool], ...] = (
    (FONT_SANS, "NotoSans-Regular.ttf", True),
    (FONT_SANS_BOLD, "NotoSans-Bold.ttf", True),
    (FONT_DEVANAGARI, "NotoSansDevanagari-Regular.ttf", True),
    (FONT_DEVANAGARI_BOLD, "NotoSansDevanagari-Bold.ttf", True),
    (FONT_GUJARATI, "NotoSansGujarati-Regular.ttf", True),
    (FONT_GUJARATI_BOLD, "NotoSansGujarati-Bold.ttf", True),
    (FONT_MATH, "NotoSansMath-Regular.ttf", False),
)

_LOCK = threading.Lock()
_INITIALIZED = False
_SHAPING_HOOK_INSTALLED = False
_REGISTERED: dict[str, TTFont] = {}
_CMAPS: dict[str, dict[int, int]] = {}
_FALLBACK_REGULAR = "Helvetica"
_FALLBACK_BOLD = "Helvetica-Bold"


@dataclass(frozen=True)
class FontStatus:
    """Diagnostic status of bundled Unicode fonts and HarfBuzz shaping."""

    fonts_dir: str
    bundled_fonts_loaded: bool
    registered_fonts: tuple[str, ...]
    shaping_available: bool
    primary_regular: str
    primary_bold: str


def is_shaping_available() -> bool:
    """Return True when uharfbuzz is available to ReportLab for Indic shaping."""
    from reportlab.pdfbase import ttfonts as _ttfonts

    return _ttfonts.uharfbuzz is not None


def _is_devanagari(cp: int) -> bool:
    return (
        0x0900 <= cp <= 0x097F
        or 0x1CD0 <= cp <= 0x1CFF
        or 0xA8E0 <= cp <= 0xA8FF
    )


def _is_gujarati(cp: int) -> bool:
    return 0x0A80 <= cp <= 0x0AFF


def _is_indic_joiner_or_mark(cp: int) -> bool:
    return cp in (0x200C, 0x200D) or unicodedata.category(chr(cp)) in ("Mn", "Mc")


def contains_indic(text: str) -> bool:
    """Return True if text contains any Devanagari or Gujarati codepoint."""
    for ch in text:
        cp = ord(ch)
        if _is_devanagari(cp) or _is_gujarati(cp):
            return True
    return False


def _safe_shape_frag_word(word, features=None, force: bool = False):
    """Shape mixed-font word tokens per contiguous font run so HarfBuzz never mixes GIDs.

    ReportLab's built-in shapeFragWord shapes an entire whitespace-separated token using
    F[0].fontName, which corrupts glyphs when two fonts share a token (e.g. ``√16`` or
    ``(गणित)``). This wrapper splits multi-font tokens by fontName and invokes HarfBuzz
    exclusively on Indic runs, then returns a proper ShapedFragWord preserving spacing.
    """
    if len(word) <= 1 or isinstance(word, ShapedFragWord):
        return word
    if any(isinstance(text, ShapedStr) for _, text in word[1:]):
        return word

    runs: list[tuple[str, list]] = []
    for frag, text in word[1:]:
        if hasattr(frag, "cbDefn"):
            return _rl_shape_frag_word(word) if features is None else _rl_shape_frag_word(word, features=features, force=force)
        if not text:
            continue
        fn = frag.fontName
        if runs and runs[-1][0] == fn:
            runs[-1][1].append((frag, text))
        else:
            runs.append((fn, [(frag, text)]))

    if not runs:
        return word

    has_indic_run = any(fn in _INDIC_FONTS for fn, _ in runs)
    if not has_indic_run:
        return word

    if len(runs) == 1:
        clean_word = [
            word[0],
            *[
                (f, s if type(s) is str else s.encode("utf-8").decode("utf-8"))
                for f, s in word[1:]
            ],
        ]
        return _rl_shape_frag_word(clean_word) if features is None else _rl_shape_frag_word(clean_word, features=features, force=force)

    total_width = 0.0
    out_items: list = []
    for fn, items in runs:
        sub_width = sum(pdfmetrics.stringWidth(s, fn, f.fontSize) for f, s in items)
        sub_word = [sub_width, *items]
        if fn in _INDIC_FONTS:
            clean_items = [
                (f, s if type(s) is str else s.encode("utf-8").decode("utf-8"))
                for f, s in items
            ]
            sub_word = [sub_width, *clean_items]
            sub_word = _rl_shape_frag_word(sub_word) if features is None else _rl_shape_frag_word(sub_word, features=features, force=force)
        total_width += sub_width if not isinstance(sub_word[0], (int, float)) else sub_word[0]
        out_items.extend(sub_word[1:])

    return makeShapedFragWord(word)([total_width, *out_items])


def register_learnlens_fonts(*, fonts_dir: Path | None = None) -> tuple[str, str]:
    """Register bundled Noto static TTF fonts and install safe Indic shaping hook."""
    global _INITIALIZED, _SHAPING_HOOK_INSTALLED
    target_dir = fonts_dir or FONTS_DIR
    with _LOCK:
        if _INITIALIZED and fonts_dir is None:
            if FONT_SANS in _REGISTERED and FONT_SANS_BOLD in _REGISTERED:
                return FONT_SANS, FONT_SANS_BOLD
            return _FALLBACK_REGULAR, _FALLBACK_BOLD

        loaded: dict[str, TTFont] = {}
        cmaps: dict[str, dict[int, int]] = {}
        for font_name, filename, shapable in _FONT_SPECS:
            path = target_dir / filename
            if not path.is_file():
                logger.warning("Bundled font missing: %s", path)
                continue
            try:
                ttf = TTFont(font_name, str(path), shapable=shapable)
                pdfmetrics.registerFont(ttf)
                loaded[font_name] = ttf
                cmaps[font_name] = ttf.face.charToGlyph
            except Exception:
                logger.exception("Failed to register bundled font %s from %s", font_name, path)

        if FONT_SANS in loaded and FONT_SANS_BOLD in loaded:
            pdfmetrics.registerFontFamily(
                FONT_SANS,
                normal=FONT_SANS,
                bold=FONT_SANS_BOLD,
                italic=FONT_SANS,
                boldItalic=FONT_SANS_BOLD,
            )
        if FONT_DEVANAGARI in loaded and FONT_DEVANAGARI_BOLD in loaded:
            pdfmetrics.registerFontFamily(
                FONT_DEVANAGARI,
                normal=FONT_DEVANAGARI,
                bold=FONT_DEVANAGARI_BOLD,
                italic=FONT_DEVANAGARI,
                boldItalic=FONT_DEVANAGARI_BOLD,
            )
        if FONT_GUJARATI in loaded and FONT_GUJARATI_BOLD in loaded:
            pdfmetrics.registerFontFamily(
                FONT_GUJARATI,
                normal=FONT_GUJARATI,
                bold=FONT_GUJARATI_BOLD,
                italic=FONT_GUJARATI,
                boldItalic=FONT_GUJARATI_BOLD,
            )

        if fonts_dir is None:
            _REGISTERED.clear()
            _REGISTERED.update(loaded)
            _CMAPS.clear()
            _CMAPS.update(cmaps)
            _INITIALIZED = True

        if not _SHAPING_HOOK_INSTALLED and is_shaping_available():
            _rl_paragraph_module.shapeFragWord = _safe_shape_frag_word
            _SHAPING_HOOK_INSTALLED = True

        if FONT_SANS in loaded and FONT_SANS_BOLD in loaded:
            return FONT_SANS, FONT_SANS_BOLD
        logger.warning("Bundled Noto fonts unavailable; falling back to Helvetica.")
        return _FALLBACK_REGULAR, _FALLBACK_BOLD


def get_font_status() -> FontStatus:
    """Return current font registration and HarfBuzz shaping status."""
    reg, bold = register_learnlens_fonts()
    return FontStatus(
        fonts_dir=str(FONTS_DIR),
        bundled_fonts_loaded=reg == FONT_SANS and bold == FONT_SANS_BOLD,
        registered_fonts=tuple(sorted(_REGISTERED.keys())),
        shaping_available=is_shaping_available(),
        primary_regular=reg,
        primary_bold=bold,
    )


def _select_font_for_char(ch: str, *, bold: bool, prev_indic_font: str | None) -> tuple[str, str | None]:
    """Select the exact registered font for a single Unicode character."""
    cp = ord(ch)
    sans = FONT_SANS_BOLD if bold and FONT_SANS_BOLD in _CMAPS else FONT_SANS
    deva = FONT_DEVANAGARI_BOLD if bold and FONT_DEVANAGARI_BOLD in _CMAPS else FONT_DEVANAGARI
    guja = FONT_GUJARATI_BOLD if bold and FONT_GUJARATI_BOLD in _CMAPS else FONT_GUJARATI

    if sans not in _CMAPS:
        return (_FALLBACK_BOLD if bold else _FALLBACK_REGULAR), None

    if _is_devanagari(cp) and deva in _CMAPS and cp in _CMAPS[deva]:
        return deva, deva
    if _is_gujarati(cp) and guja in _CMAPS and cp in _CMAPS[guja]:
        return guja, guja
    if prev_indic_font and _is_indic_joiner_or_mark(cp) and prev_indic_font in _CMAPS:
        if cp in _CMAPS[prev_indic_font]:
            return prev_indic_font, prev_indic_font
    # Keep whitespace neutral so ReportLab breaks lines cleanly and shapes each Indic word separately.
    if ch.isspace():
        return sans, None
    if cp in _CMAPS[sans]:
        return sans, None
    if FONT_MATH in _CMAPS and cp in _CMAPS[FONT_MATH]:
        return FONT_MATH, None
    for candidate in (deva, guja, FONT_SANS, FONT_DEVANAGARI, FONT_GUJARATI):
        if candidate in _CMAPS and cp in _CMAPS[candidate]:
            next_indic = candidate if candidate in _INDIC_FONTS else None
            return candidate, next_indic
    return sans, None


def segment_by_font(text: str, *, bold: bool = False) -> list[tuple[str, str]]:
    """Split normalized Unicode text into contiguous ``(font_name, segment)`` runs."""
    register_learnlens_fonts()
    normalized = unicodedata.normalize("NFC", text or "")
    if not normalized:
        return []
    runs: list[tuple[str, list[str]]] = []
    prev_indic: str | None = None
    for ch in normalized:
        font_name, prev_indic = _select_font_for_char(ch, bold=bold, prev_indic_font=prev_indic)
        if runs and runs[-1][0] == font_name:
            runs[-1][1].append(ch)
        else:
            runs.append((font_name, [ch]))
    return [(fn, "".join(chars)) for fn, chars in runs]


def format_multilingual_xml(text: str, *, bold: bool = False) -> str:
    """Convert plain Unicode text into script-tagged ReportLab Paragraph XML."""
    runs = segment_by_font(text, bold=bold)
    if not runs:
        return ""
    return "".join(f'<font name="{fn}">{escape(seg)}</font>' for fn, seg in runs)


def _xml_to_plain_text(markup: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", markup, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text)


class MultilingualParagraph(Paragraph):
    """ReportLab Paragraph with script-specific Noto fonts, safe HarfBuzz shaping, and ActualText.

    Visually renders shaped Devanagari and Gujarati conjuncts/matras via uharfbuzz while
    emitting ISO 32000-1 ``/Span <</ActualText <FEFF...>>> BDC ... EMC`` so PDFium, Chrome,
    Edge, Preview, and Adobe Acrobat copy/extract exact Unicode text.
    """

    def __init__(self, xml_text: str, style: ParagraphStyle, *, plain_text: str | None = None) -> None:
        super().__init__(xml_text, style)
        self._actual_text = unicodedata.normalize(
            "NFC", plain_text if plain_text is not None else _xml_to_plain_text(xml_text)
        )
        self._has_indic = contains_indic(self._actual_text)

    def draw(self) -> None:
        if self._has_indic and self._actual_text:
            hex_u16 = (b"\xfe\xff" + self._actual_text.encode("utf-16-be")).hex().upper()
            self.canv._code.append(f"/Span <</ActualText <{hex_u16}>>> BDC")
            try:
                super().draw()
            finally:
                self.canv._code.append("EMC")
        else:
            super().draw()


def make_paragraph(text: str | None, style: ParagraphStyle, *, bold: bool = False) -> MultilingualParagraph:
    """Build a MultilingualParagraph from plain Unicode text (safely escaped)."""
    cleaned = unicodedata.normalize("NFC", (text or "").strip())
    is_bold = bold or style.fontName in (FONT_SANS_BOLD, FONT_DEVANAGARI_BOLD, FONT_GUJARATI_BOLD, _FALLBACK_BOLD)
    xml = format_multilingual_xml(cleaned, bold=is_bold)
    return MultilingualParagraph(xml, style, plain_text=cleaned)


def make_rich_paragraph(lines: list[str], style: ParagraphStyle, *, bold: bool = False) -> MultilingualParagraph:
    """Build a multi-line MultilingualParagraph joined with ``<br/>`` from plain text lines."""
    normalized_lines = [unicodedata.normalize("NFC", (ln or "").strip()) for ln in lines if (ln or "").strip()]
    is_bold = bold or style.fontName in (FONT_SANS_BOLD, FONT_DEVANAGARI_BOLD, FONT_GUJARATI_BOLD, _FALLBACK_BOLD)
    xml = "<br/>".join(format_multilingual_xml(ln, bold=is_bold) for ln in normalized_lines)
    return MultilingualParagraph(xml, style, plain_text="\n".join(normalized_lines))


def check_text_coverage(text: str) -> dict[str, object]:
    """Check whether every non-whitespace character in text has a glyph in the bundled fonts."""
    register_learnlens_fonts()
    normalized = unicodedata.normalize("NFC", text or "")
    missing: list[dict[str, str]] = []
    fonts_used: set[str] = set()
    for ch in normalized:
        if ch.isspace():
            continue
        cp = ord(ch)
        found_font = None
        for fn in (FONT_SANS, FONT_DEVANAGARI, FONT_GUJARATI, FONT_MATH):
            if fn in _CMAPS and cp in _CMAPS[fn]:
                found_font = fn
                break
        if found_font:
            fonts_used.add(found_font)
        else:
            missing.append({"char": ch, "codepoint": f"U+{cp:04X}"})
    return {
        "fully_covered": len(missing) == 0,
        "missing": missing,
        "fonts_used": sorted(fonts_used),
    }
