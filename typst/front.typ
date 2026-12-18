// Title page and reader's guide for one piece of the glossed edition.
// `meta` is the piece's text/NAME.toml.
#import "edition.typ": soft, faint

#let front(meta, known: 1000, repeat: 3, gap: 3, cognates: false) = {
  let md(s) = eval(s, mode: "markup")
  page(header: none, footer: none, {
    set align(center)
    v(5.5cm)
    text(size: 13pt, tracking: 0.06em, upper(meta.at("author", default: "Иванъ Кирѣевскій")))
    v(0.9cm)
    block(width: 100%, par(justify: false, leading: 0.5em,
      text(size: if meta.title.len() > 60 { 20pt } else { 26pt }, weight: "bold",
           hyphenate: false, meta.title)))
    if "subtitle" in meta {
      v(0.15cm)
      text(size: 13pt, meta.subtitle)
    }
    v(0.35cm)
    text(size: 13pt, style: "italic", meta.year)
    v(1.6cm)
    text(size: 11pt, fill: soft, lang: "en")[A reading edition with glosses on every page]
    v(1fr)
    text(size: 9pt, fill: soft, lang: "en")[Text: _Полное собраніе сочиненій И. В. Кирѣевскаго_, т. #meta.volume, Москва: Путь, 1911, pp. #meta.pages]
  })

  page(header: none, footer: none)[
    #set text(size: 10.5pt, lang: "en", hyphenate: false)
    #set par(justify: true, first-line-indent: 0pt, spacing: 0.75em, leading: 0.55em)
    #show heading: it => block(above: 1.15em, below: 0.55em, text(size: 11.5pt, weight: "bold", it.body))

    = About this edition

    #md(meta.about) The text here is that of the 1911 collected works, in its original (pre-1918) spelling. Small grey numbers in the text mark where the pages of the 1911 volume begin; the header gives the 1911 pages that each page covers.

    The text was taken from the text layer of the scan, checked against an independent OCR and against the page images, and corrected; italics, which the text layer lacked, were restored from the page images. #md(meta.at("corrections", default: ""))

    = The glosses

    The glosses assume a reader who knows the #known most frequent Russian words (by the lemma frequency list of Lyashevskaya and Sharoff, based on the Russian National Corpus). Every other word is glossed at the foot of the page where it occurs, at its first occurrence on that page, and marked in the text with a dotted underline. A word comes back in the glosses on a later page if it occurs there at least #gap pages after it was last glossed, on #repeat pages at most. Archaic words, archaic forms, set phrases and common words used in an unfamiliar sense are glossed whatever their frequency#if not cognates [; international words such as революція or философія are not]. The words that are not glossed are listed, with their meanings, in the glossary of basic vocabulary (glossary.pdf) that serves all the pieces of this edition.


    Each gloss gives the word as printed, in *bold*; the dictionary form in modern spelling, in _italics_, where it differs; and the meaning in this context. Grey labels: #text(fill: soft)[part.] participle, #text(fill: soft)[ger.] gerund (adverbial participle), #text(fill: soft)[comp.] comparative, #text(fill: soft)[superl.] superlative.

    = Reading the old spelling

    #{
      set par(justify: false)
      let old(x) = text(weight: "bold", x)
      grid(columns: (auto, auto, 1fr), column-gutter: 1.3em, row-gutter: 0.6em,
        text(fill: soft)[old], text(fill: soft)[modern], text(fill: soft)[example],
        old[ѣ], [е], [вѣкъ = век, мнѣніе = мнение],
        old[і], [и (before vowels)], [Россія = Россия],
        old[-ъ (word-final)], [not written], [духъ = дух, всѣхъ = всех],
        old[-аго, -яго], [-ого, -его], [новаго = нового, древняго = древнего],
        old[-ыя, -ія], [-ые, -ие (adj. plural)], [новыя = новые, другія = другие],
        old[-ію; -ою, -ею], [-ью; -ой, -ей], [жизнію = жизнью, текущею = текущей],
        old[без-, раз-, воз-, из-], [бес-, рас-, вос-, ис-], [безпристрастный = беспристрастный (before a voiceless consonant)],
        old[ея; онѣ], [её; они (fem.)], [],
        old[ѳ, ѵ], [ф, и (rare)], [],
      )
    }

    = Archaic words that recur

    #{
      grid(columns: (1fr, 1fr), column-gutter: 1.5em, row-gutter: 0.45em,
        [*сей, сія, сіе* this (= этот)], [*ибо* for, because],
        [*оный* that, the said (= тот)], [*нежели* than (= чем)],
        [*кой, коего, коихъ* which (= который)], [*пред(ъ)* before (= перед)],
        [*долженствовать* to be bound to], [*подлѣ* beside],
        [*надобно* one must (= надо)], [*покуда* as long as (= пока)],
      )
    }
  ]
}
