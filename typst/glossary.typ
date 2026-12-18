// The glossary of basic words, shared by all pieces of the edition: the
// words that the edition assumes the reader knows and so does not gloss at
// the foot of the page. tools/build.py writes it as JSON (build/glossary.json)
// from the vocabulary of all the pieces.
//
// Entries: (head, gloss, forms, extra: ((form, gloss), …)) or cross-references
// (xref: (form, …), to: (head, …)), grouped by initial letter, in two
// sections: the main list and the international words.

#import "edition.typ": ink, soft, faint

#let entry(e) = {
  [#metadata(e.at("head", default: e.at("xref", default: ("",)).first()))<gl-head>]
  if "xref" in e {
    par[*#e.xref.join(", ")* #text(fill: soft)[→] #e.to.join(", ")]
  } else {
    let extra = e.extra.map(((f, g)) => [; *#f* #g]).join()
    let forms = if e.forms.len() > 0 {
      [ #text(fill: soft)[— #emph(e.forms.join(", "))]]
    }
    par[*#e.head* #e.gloss#extra#forms]
  }
}

#let letter-group(g) = {
  block(sticky: true, above: 1.1em, below: 0.45em,
        text(size: 1.25em, weight: "bold", fill: soft, g.letter))
  for e in g.items { entry(e) }
}

#let glossary(data) = {
  let s = data.settings
  set document(title: "Kireyevsky: basic vocabulary", author: "Иван Киреевский")
  set page(paper: "a4", margin: (top: 2.3cm, bottom: 2cm, x: 2cm),
    header: context {
      // first and last headword on this page, as in a dictionary
      let here-page = here().page()
      let heads = query(<gl-head>).filter(h => h.location().page() == here-page)
      set text(size: 9pt, fill: soft)
      grid(columns: (1fr, auto, 1fr), align: (left, center, right),
        counter(page).display(),
        text(tracking: 0.04em)[КИРѢЕВСКІЙ] + [ · basic vocabulary],
        if heads.len() > 0 { heads.first().value + [ – ] + heads.last().value })
      v(-0.3em)
      line(length: 100%, stroke: 0.4pt + faint)
    },
    footer: none)
  set text(font: "PT Serif", size: 10.5pt, lang: "ru", fill: ink, hyphenate: false)
  set par(justify: false, leading: 0.5em, spacing: 0.42em,
          first-line-indent: 0pt, hanging-indent: 1.2em)

  block(width: 100%, below: 1.2em, {
    text(size: 17pt, weight: "bold")[Иванъ Кирѣевскій]
    h(0.6em)
    text(size: 13pt, fill: soft, lang: "en")[Basic vocabulary]
    v(0.2em)
    set text(size: 9.5pt, lang: "en")
    set par(justify: true, hanging-indent: 0pt, leading: 0.55em, spacing: 0.6em)
    [The words of the pieces in this edition (#s.pieces.map(p => [_#p.title _ (#p.year)]).join("; ")) that are not glossed at the foot of the page, because the glosses assume you know them: the #s.known most frequent words of Russian and a few easy ones. Those among them that a footer does gloss, for an old or special sense, are here too. International words (#emph[система], #emph[революція] …) are listed apart, at the end.]
    parbreak()
    [*Headwords* are in modern spelling and in dictionary form; after the meaning, in grey italics, come the forms that occur in the texts, as printed. A form that is far from its headword in the alphabet has an entry of its own that points to it: *его* #text(fill: soft)[→] он.]
  })

  columns(2, gutter: 1.4em, {
    for g in data.main { letter-group(g) }
    if data.cog.len() > 0 {
      colbreak()
      block(sticky: true, above: 0em, below: 0.6em, width: 100%, {
        text(size: 13pt, weight: "bold", lang: "en")[International words]
      })
      for g in data.cog { letter-group(g) }
    }
  })
}
