# Kireyevsky: glossed reading edition

A reading edition of I. V. Kireyevsky's essays (from the 1911 *Полное собрание
сочинений*, scans in `scans/`), in the original spelling, with the difficult
words glossed in English at the foot of every page. Done so far, from vol. 1:

- `bio`: *Матеріалы для біографіи И. В. Кирѣевскаго*, by N. A. Elagin
  (1861), pp. 3–82
- `19vek`: *Девятнадцатый вѣкъ* (1832), pp. 85–108
- `khomyakov`: *Въ отвѣтъ А. С. Хомякову* (1838), pp. 109–120
- `evropa`: *О характерѣ просвѣщенія Европы и о его отношеніи къ
  просвѣщенію Россіи* (1852), pp. 174–222
- `nachala`: *О необходимости и возможности новыхъ началъ для философіи*
  (1856), pp. 223–264

## Build

    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # once
    .venv/bin/python tools/build.py           # every piece → build/NAME.pdf
                                              # + build/glossary.pdf
    .venv/bin/python tools/build.py evropa    # one piece (+ the glossary)
    .venv/bin/python tools/build.py evropa --no-pdf   # analyse only

Typst takes several minutes for a long piece (about 6 for `bio`), so run a
full build in tmux through `tools/build_job.sh`:

    tmux new-session -d -s build -c .
    tmux send-keys -t build 'bash tools/build_job.sh build/build.log 2>&1 | tee -ai build/build.log' Enter

The PDFs in `build/` are kept in the repository, so that they can be read
online; the other build files are not. A change to the shared glosses can
change every piece: rebuild all of them before committing it, or at least the
pieces whose words it touches.

`build/glossary.pdf` is the glossary of basic vocabulary, shared by all the
pieces: every word that the footers leave out because the reader is assumed
to know it (and the other words within the known range), with its forms as
printed; the international words are a section of their own. It always
covers every piece and follows `--known`.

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
   `text/NAME.raw.txt`. A hyphen at a line end is always taken as a word
   break, so compounds split there must be restored in the corrections.
   Lines set apart are marked from their indent: `@head` (centred: a
   heading, a letter's address), `@right` (flush right: a dateline or a
   signature), `@verse` (verse lines, run on with " / " in a note). A
   Latin H read for a Cyrillic initial Н is mended.
2. `tools/ocr_check.py` OCRs the same pages with Tesseract and lists the
   disagreements (for a long piece run it in tmux through
   `tools/ocr_job.sh`); `tools/crop.py` cuts the scan around a word to check
   it by eye. Italics are not in the text layer: `tools/italics.py` finds
   them by measuring the slant of every word on the page images (run with the
   system `python3`, which has numpy), and each hit is checked on the scan.
3. `text/NAME.corrections.tsv` holds every correction (OCR errors, italics,
   stress marks, misprints, notes, section breaks); `tools/fix.py` applies
   it → `text/NAME.txt`, the edited text.
4. `tools/build.py` lemmatises every word (old spelling converted to modern
   for pymorphy3 only), ranks it with the RNC frequency list
   (`data/freqrnc2011.csv`, Lyashevskaya & Sharoff 2009), looks up its gloss,
   and writes JSON that `typst/edition.typ` sets: each page takes as much
   text as fits together with its own glosses.

Each piece has `text/NAME.toml` with its title, running head, year, volume,
pages, an English note about it and the misprints corrected, and its author
when that is not Kireyevsky (`bio` is by Elagin); the title page
is made from it. The build takes every `text/NAME.toml` that has a
`text/NAME.txt`.

Glosses: `glosses/lexicon.tsv` (lemma → English; flags `arch`, `sense`,
`cog`, `easy`, `name`, `skip`), `glosses/forms.tsv` (per-form overrides),
`glosses/phrases.tsv` (idioms) are shared by all the pieces; a gloss that
holds for one piece only goes in `glosses/NAME.lexicon.tsv`,
`glosses/NAME.forms.tsv` or `glosses/NAME.phrases.tsv`, which override the
shared files for that piece. Words in Latin script get no word gloss: a
foreign passage is translated by a phrase in `NAME.phrases.tsv`, and a long
one is shown in the footer by its first and last words.
A new piece mostly needs its new words added. `--no-pdf` lists any word
above rank 300 that has no gloss yet.

For a new piece: find its pages, run steps 1–3, write `text/NAME.toml`,
add the missing glosses, build.
