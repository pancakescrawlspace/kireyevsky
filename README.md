# Kireyevsky: glossed reading edition

A reading edition of I. V. Kireyevsky's essays (from the 1911 *Полное собрание
сочинений*, scans in `scans/`), in the original spelling, with the difficult
words glossed in English at the foot of every page. Done so far:
*Девятнадцатый вѣкъ* (1832), vol. 1, pp. 85–108.

## Build

    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # once
    .venv/bin/python tools/build.py text/19vek.txt        # → build/19vek.pdf
                                                          #   build/19vek-glossary.pdf

The second PDF is the glossary of basic vocabulary: every word of the essay
that the footers leave out because the reader is assumed to know it (and the
other words within the known range), with its forms as printed; the
international words are a section of their own. It follows `--known`.

Needs `typst` (0.15), poppler (`pdftotext`, `pdftoppm`) and, for checking
a new text, `tesseract` with `rus`. Font: PT Serif.

### Tuning the level

- `--known N`: the reader is assumed to know the N most frequent lemmas
  (default 1000; every word of the essay has a gloss, so any level works).
  Per page at 1000: about 55 glosses; at 2000: 50; at 3000: 45.
- `--repeat R`, `--gap G`: a word is glossed again on a later page at least
  G pages after the last time, on R pages at most (defaults 3, 3).
- `--cognates`: also gloss international words (революція, система …).
- `--mark none`: no dotted underline under glossed words.

## How it is made

1. `tools/extract.py` takes the essay from the PDF's text layer (running
   heads, signature marks and hyphenation removed; 1911 page numbers kept) →
   `text/19vek.raw.txt`.
2. `tools/ocr_check.py` OCRs the same pages with Tesseract and lists the
   disagreements; `tools/crop.py` cuts the scan around a word to check it by
   eye. Italics are not in the text layer and were taken from the page images.
3. `text/19vek.corrections.tsv` holds every correction (OCR errors, italics,
   three misprints of 1911, structure); `tools/fix.py` applies it →
   `text/19vek.txt`, the edited text.
4. `tools/build.py` lemmatises every word (old spelling converted to modern
   for pymorphy3 only), ranks it with the RNC frequency list
   (`data/freqrnc2011.csv`, Lyashevskaya & Sharoff 2009), looks up its gloss,
   and writes JSON that `typst/edition.typ` sets: each page takes as much
   text as fits together with its own glosses.

Glosses: `glosses/lexicon.tsv` (lemma → English; flags `arch`, `sense`,
`cog`, `easy`, `name`, `skip`), `glosses/forms.tsv` (per-form overrides),
`glosses/phrases.tsv` (idioms). The lexicon is meant to be shared by all
the essays; a new essay mostly needs its new words added. The build lists
any word above rank 300 that has no gloss yet.

For a new essay: find its pages, run steps 1–3, add the missing glosses,
build with `--title`/`--running` set.
