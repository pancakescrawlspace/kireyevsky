#!/usr/bin/env python3
"""Cross-check the PDF text layer against an independent Tesseract OCR.

Renders each page, OCRs it with Tesseract (rus), and aligns the two word
sequences after normalising away what Tesseract cannot know (pre-reform
letters, final hard sign, case, punctuation). Prints every disagreement with
context, one page at a time; most are Tesseract's errors, but each one is a
place to look at in the scan.

Usage: tools/ocr_check.py PDF FIRST LAST WORKDIR
"""
import difflib
import os
import re
import subprocess
import sys

TABLE = str.maketrans({"ѣ": "е", "і": "и", "i": "и", "ѳ": "ф", "ѵ": "и",
                       "ё": "е", "\u00ad": ""})


def key(word):
    """Alignment key: case, pre-reform letters and hard/soft signs ignored."""
    w = word.lower().translate(TABLE).replace("й", "и")
    return w.replace("ъ", "").replace("ь", "")


# Tesseract's modern-Russian model has no pre-reform letters; these are the
# substitutions it makes for them. A disagreement fully explained by them is
# not reported.
CONFUSABLE = [
    ("ні", "(?:н.{0,2}|ш|ю)"),
    ("ѣ", "[ъьфвбеыэтц]{0,2}"),
    ("і", "[иiшттюемйнпг]{0,2}"),
    ("i", "[иiшттюемйнпг]{0,2}"),
    ("ъ", "[ъьб]?"),
    ("ь", "[ъьб]?"),
    ("и", "[ийн]"),
]


def explained(layer_words, tess_words):
    """True if the Tesseract reading is a known misreading of the layer's."""
    lay = "".join(layer_words).lower().replace("ё", "е")
    tess = "".join(tess_words).lower()
    pat, i = "", 0
    while i < len(lay):
        for src, rx in CONFUSABLE:
            if lay.startswith(src, i):
                pat += rx
                i += len(src)
                break
        else:
            pat += re.escape(lay[i])
            i += 1
    return re.fullmatch(pat, tess.replace("ъ", "").replace("ь", "")) is not None \
        or re.fullmatch(pat, tess) is not None


def raw_tokens(text):
    text = re.sub(r"[-\u00ad]\s*\n\s*", "", text)
    return re.findall(r"[^\W\d_]+", text)


def main():
    pdf, a, b, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    total = 0
    for n in range(a, b + 1):
        png = os.path.join(work, f"p{n:03d}.png")
        txt = os.path.join(work, f"p{n:03d}.tess")
        if not os.path.exists(png):
            subprocess.run(["pdftoppm", "-r", "300", "-gray", "-png", "-singlefile",
                            "-f", str(n), "-l", str(n), pdf, png[:-4]], check=True)
        if not os.path.exists(txt + ".txt"):
            subprocess.run(["tesseract", png, txt, "-l", "rus", "--psm", "6"],
                           check=True, capture_output=True)
        layer = subprocess.run(["pdftotext", "-f", str(n), "-l", str(n), pdf, "-"],
                               check=True, capture_output=True, text=True).stdout
        tess = open(txt + ".txt").read()
        L = raw_tokens(layer)
        T = [w.lower() for w in raw_tokens(tess)]
        sm = difflib.SequenceMatcher(None, [key(w) for w in L], [key(w) for w in T],
                                     autojunk=False)
        diffs = [op for op in sm.get_opcodes()
                 if op[0] != "equal" and not explained(L[op[1]:op[2]], T[op[3]:op[4]])]
        total += len(diffs)
        print(f"== PDF page {n}: {len(L)} words, {len(diffs)} disagreements",
              flush=True)
        for tag, i1, i2, j1, j2 in diffs:
            print(f"   [{' '.join(L[max(0, i1 - 3):i1])}] layer: "
                  f"{' '.join(L[i1:i2])!r:28} tess: {' '.join(T[j1:j2])!r}",
                  flush=True)
    print(f"== total disagreements: {total}", flush=True)


if __name__ == "__main__":
    main()
