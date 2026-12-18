#!/usr/bin/env python3
"""Find italic words in the scan, which the text layer does not mark.

Italic type leans: shearing a word's image back by the right amount makes
its strokes vertical, so the column profile of its ink is sharpest. For each
word of the text layer (pdftotext -bbox) this finds the shear that does
that; italic words come out near tan(15°) ≈ 0.27, roman ones near 0.
Prints, page by page, the runs of words that look italic, with context,
for checking by eye.

Usage: python3 tools/italics.py PDF FIRST_PDF_PAGE LAST_PDF_PAGE WORKDIR [--tsv OUT]
(needs numpy; page images are cached in WORKDIR as pN.png, 300 dpi)
"""
import html
import os
import re
import subprocess
import sys

import numpy as np

DPI = 300
SHEARS = np.arange(-0.10, 0.46, 0.04)
ITALIC = 0.08      # best shear at or above this: italic


def page_image(pdf, n, work):
    png = os.path.join(work, f"p{n}.png")
    if not os.path.exists(png):
        subprocess.run(["pdftoppm", "-r", str(DPI), "-gray", "-png", "-singlefile",
                        "-f", str(n), "-l", str(n), pdf, png[:-4]], check=True)
    w, h = map(int, subprocess.run(["magick", "identify", "-format", "%w %h", png],
                                   check=True, capture_output=True, text=True).stdout.split())
    raw = subprocess.run(["magick", png, "-colorspace", "gray", "-depth", "8", "gray:-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.uint8).reshape(h, w)


def words(pdf, n):
    xml = subprocess.run(["pdftotext", "-bbox", "-f", str(n), "-l", str(n), pdf, "-"],
                         check=True, capture_output=True, text=True).stdout
    return [(html.unescape(m.group(5)), *(float(v) * DPI / 72 for v in m.groups()[:4]))
            for m in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" '
                                 r'yMax="([\d.]+)">(.*?)</word>', xml)]


def slant(img, x0, y0, x1, y1):
    """The shear that makes the word's strokes most nearly vertical."""
    crop = img[max(0, int(y0) - 2):int(y1) + 2, max(0, int(x0) - 2):int(x1) + 2] < 128
    # only the main band between baseline and x-height: descenders (у, д, р)
    # and ascenders are slanted strokes even in roman type
    rows = crop.sum(axis=1)
    if rows.max() == 0:
        return None
    band = np.nonzero(rows >= 0.45 * rows.max())[0]
    crop = crop[band.min():band.max() + 1]
    ys, xs = np.nonzero(crop)
    if len(xs) < 40:
        return None
    yc = (crop.shape[0] - 1) / 2
    best, best_s = -1.0, 0.0
    for s in SHEARS:
        x = np.round(xs + s * (ys - yc)).astype(int)
        h = np.bincount(x - x.min())
        sharp = float((h.astype(np.int64) ** 2).sum())
        if sharp > best:
            best, best_s = sharp, s
    return round(float(best_s), 2)


def main():
    args = sys.argv[1:]
    tsv = None
    if "--tsv" in args:
        i = args.index("--tsv")
        tsv = open(args[i + 1], "w")
        del args[i:i + 2]
    pdf, a, b, work = args[0], int(args[1]), int(args[2]), args[3]
    os.makedirs(work, exist_ok=True)
    for n in range(a, b + 1):
        img = page_image(pdf, n, work)
        ws = words(pdf, n)
        # words of one or two letters give no reliable estimate
        sl = [None if len(re.sub(r"\W", "", w[0])) <= 2 else slant(img, *w[1:]) for w in ws]
        if tsv:
            for (t, *_), s in zip(ws, sl):
                tsv.write(f"{n}\t{t}\t{'' if s is None else s}\n")
        # runs of italic-looking words; short words (no estimate) join a run
        # when both neighbours are italic
        ital = [s is not None and s >= ITALIC for s in sl]
        for i in range(1, len(ws) - 1):
            if sl[i] is None and ital[i - 1] and ital[i + 1]:
                ital[i] = True
        runs, i = [], 0
        while i < len(ws):
            if ital[i]:
                j = i
                while j < len(ws) and ital[j]:
                    j += 1
                runs.append((i, j))
                i = j
            else:
                i += 1
        print(f"== PDF page {n}: {len(ws)} words, {sum(ital)} italic-looking", flush=True)
        for i, j in runs:
            before = " ".join(w[0] for w in ws[max(0, i - 3):i])
            after = " ".join(w[0] for w in ws[j:j + 2])
            run = " ".join(w[0] for w in ws[i:j])
            shears = ",".join("-" if s is None else f"{s:.2f}" for s in sl[i:j])
            print(f"   {before} [{run}] {after}    ({shears})")


if __name__ == "__main__":
    main()
