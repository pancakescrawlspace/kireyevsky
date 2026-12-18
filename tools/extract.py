#!/usr/bin/env python3
"""Extract one essay from the text layer of a scanned volume.

Writes a page-structured plain-text file (see text/README.md for the format):
running heads, signature marks and line-end hyphenation are removed, lines are
joined into paragraphs, footnotes are kept apart, and the original page
numbers are recorded so that the edition keeps the pagination of the 1911
volume.

Usage:
  tools/extract.py PDF FIRST_PDF_PAGE LAST_PDF_PAGE FIRST_PRINTED_PAGE HEAD OUT
HEAD is the running head; give several, separated by "|", when it differs
between left and right pages. e.g.
  tools/extract.py scans/kireevsky_pss_tom1_1911__ocr.pdf 91 114 85 \
      "ДЕВЯТНАДЦАТЫЙ ВѢКЪ." text/19vek.raw.txt
"""
import re
import subprocess
import sys

SHY = "\u00ad"


def page_lines(pdf, n):
    out = subprocess.run(
        ["pdftotext", "-layout", "-f", str(n), "-l", str(n), pdf, "-"],
        check=True, capture_output=True, text=True).stdout
    # the book's quotes are „…“; the text layer gives the closing one as "
    return out.replace("\f", "").replace('"', "“").split("\n")


def head_key(s):
    """A running head reduced to its letters, robust to the usual OCR slips:
    page numbers with debris ("•208", "17&"), 0 for О, Ъ/Ь for Ѣ."""
    toks = [t for t in s.split() if not re.fullmatch(r"[•*.,-]*\d{2,}[&*.,•-]*", t)]
    s = " ".join(toks).upper().replace("0", "О")
    s = re.sub(r"[^\w]|\d|_", "", s)
    return s.translate(str.maketrans("ЬѢ", "ЪЪ"))


def is_head(line, head):
    return any(head_key(line) == head_key(h) for h in head.split("|"))


def split_page(lines, head, first):
    """Return (title_lines, body_lines, footnote_lines); each body line is
    (is_paragraph_start, text)."""
    title, body, notes = [], [], []
    in_notes = False
    for ln in lines:
        if not ln.strip():
            continue
        if is_head(ln, head):
            continue
        if re.fullmatch(r"\s*\d{1,2}\s*\*?\s*", ln):     # signature mark "7*" (or "7")
            continue
        if first and not body and (ln.startswith(" " * 8)):
            title.append(ln.strip())                       # centred title
            continue
        m = re.match(r"\s*([*•♦]{1,3})\s*\)\s*", ln)       # footnote start: *) or **)
        if m:
            in_notes = True
            notes.append((True, ln[m.end():].rstrip()))   # notes go in order; *) for all
            continue
        indent = len(ln) - len(ln.lstrip(" "))
        if in_notes:
            notes.append((False, ln.strip()))
        else:
            body.append((indent >= 2, ln.strip()))
    return title, body, notes


def join(lines):
    """Join (is_start, text) lines into paragraphs [(is_start, text)]."""
    paras = []
    for start, text in lines:
        if start or not paras:
            paras.append([start, text])
            continue
        prev = paras[-1][1]
        if prev.endswith(SHY) or prev.endswith("-"):
            paras[-1][1] = prev[:-1] + text
        else:
            paras[-1][1] = prev + " " + text
    return [(s, t) for s, t in paras]


def main():
    pdf, a, b, printed, head, out = sys.argv[1:7]
    a, b, printed = int(a), int(b), int(printed)
    pages = []
    for i, n in enumerate(range(a, b + 1)):
        title, body, notes = split_page(page_lines(pdf, n), head, i == 0)
        pages.append([printed + i, title, join(body), join(notes)])
    # A word split across a page break goes to the page where it starts.
    for i in range(len(pages) - 1):
        paras = pages[i][2]
        last = paras[-1][1]
        if last.endswith(SHY) or last.endswith("-"):
            nxt = pages[i + 1][2]
            word, _, rest = nxt[0][1].partition(" ")
            paras[-1] = (paras[-1][0], last[:-1] + word)
            nxt[0] = (nxt[0][0], rest)
    with open(out, "w") as f:
        for num, title, paras, notes in pages:
            f.write(f"# {num}\n")
            for t in title:
                f.write(f"@title {t}\n")
            for j, (start, text) in enumerate(paras):
                cont = j == 0 and not start and not title
                f.write(("+ " if cont else "") + text.replace(SHY, "") + "\n")
            for start, text in notes:
                f.write(f"*) {text.replace(SHY, '')}\n")
            f.write("\n")


if __name__ == "__main__":
    main()
