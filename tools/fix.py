#!/usr/bin/env python3
"""Apply a corrections table to an extracted text, page by page.

Each correction names a page and an exact string that must occur exactly
once on that page ("\\n" stands for a line break). Afterwards, prints any
characters that still look like OCR debris.

Usage: tools/fix.py RAW.txt CORRECTIONS.tsv OUT.txt
"""
import csv
import re
import sys


def main():
    raw, table, out = sys.argv[1:4]
    blocks = re.split(r"(?m)^(?=# \d+$)", open(raw).read())
    pages = {int(b.split("\n", 1)[0][2:]): b for b in blocks if b.startswith("# ")}
    errors = 0
    with open(table, newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            n = int(row["page"])
            old = row["old"].replace("\\n", "\n")
            new = row["new"].replace("\\n", "\n")
            count = pages[n].count(old)
            if count != 1:
                print(f"p. {n}: {old!r} occurs {count} times", file=sys.stderr)
                errors += 1
                continue
            pages[n] = pages[n].replace(old, new)
    if errors:
        sys.exit(f"{errors} corrections did not apply; nothing written")
    text = "".join(pages[n] for n in sorted(pages))
    open(out, "w").write(text)
    # What is left that looks like debris: Latin letters inside Cyrillic words,
    # stray symbols, digits, spaces before punctuation, unbalanced underscores.
    for n in sorted(pages):
        body = "\n".join(l for l in pages[n].split("\n")
                         if l and not l.startswith(("# ", "*) ")))
        for m in re.finditer(r"\w*[a-zA-Z]\w*[а-яА-ЯѣѢіІ]\w*|\w*[а-яА-ЯѣѢ]\w*[a-zA-Z]\w*"
                             r"|[|\[\]'`\"\\<>{}]|\d+|\s[,.;:!?]|\S-\s|\s-\S", body):
            print(f"   check p. {n}: {body[max(0, m.start() - 25):m.end() + 25]!r}")
        if pages[n].count("_") % 2:
            print(f"   check p. {n}: odd number of '_'")


if __name__ == "__main__":
    main()
