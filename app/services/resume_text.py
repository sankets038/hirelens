"""Recognize list markers without rewriting the stored resume or its offsets."""

# PDF extraction can turn a bullet into DELETE or a private-use font glyph.
PDF_MARKERS = "\x7f\uf0b7\uf0a7"
LIST_MARKERS = "•*▪◦‣●–—-" + PDF_MARKERS


def list_text(line: str) -> str:
    return line.lstrip(LIST_MARKERS + " \t\u00a0")
