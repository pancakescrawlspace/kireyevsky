#!/usr/bin/env python3
"""Crop the scan around a word, to check a doubtful reading by eye.

Finds the word in the text layer (pdftotext -bbox gives its position),
renders the page at 300 dpi and cuts out that line with some context.

Usage: tools/crop.py PDF PDF_PAGE SUBSTRING OUT.png [NTH]
"""
import html
import re
import subprocess
import sys


def main():
    pdf, page, needle, out = sys.argv[1:5]
    nth = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    xml = subprocess.run(["pdftotext", "-bbox", "-f", page, "-l", page, pdf, "-"],
                         check=True, capture_output=True, text=True).stdout
    hits = [m for m in re.finditer(
        r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>',
        xml) if needle in html.unescape(m.group(5))]
    if len(hits) < nth:
        sys.exit(f"'{needle}' not found (hits: {len(hits)})")
    x0, y0, x1, y1 = (float(v) * 300 / 72 for v in hits[nth - 1].groups()[:4])
    png = out[:-4] + ".full"
    subprocess.run(["pdftoppm", "-r", "300", "-gray", "-png", "-singlefile",
                    "-f", page, "-l", page, pdf, png], check=True)
    top = max(0, int(y0) - 70)
    h = int(y1 - y0) + 140
    subprocess.run(["magick", png + ".png", "-crop", f"1700x{h}+0+{top}", "+repage",
                    "-resize", "70%", out], check=True)


if __name__ == "__main__":
    main()
