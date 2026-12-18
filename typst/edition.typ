// Template for the glossed reading edition.
//
// tools/build.py writes the essay as JSON: blocks (paragraphs, title, …) made
// of segments (words, spaces, markers), and for each glossable occurrence its
// gloss. The text is set here page by page: each page takes as much text as
// fits together with the glosses for that text, which run on as one
// paragraph at the foot of the page.

#let ink = luma(15%)
#let soft = luma(42%)
#let faint = luma(62%)

#let body-size = 12pt
#let gloss-size = 9.16pt   // same ratio to the body as 8.4 : 11
#let indent = 1.4em

// Text area: A4 minus the margins below.
#let margins = (top: 2.1cm, bottom: 1.6cm, x: 2.4cm)
#let text-width = 210mm - 2 * margins.x
#let text-height = 297mm - margins.top - margins.bottom

#let edition(title: "", author: "Иванъ Кирѣевскій", body) = {
  set document(title: title, author: author)
  set page(paper: "a4", margin: margins)
  set text(font: "PT Serif", size: body-size, lang: "ru", fill: ink, hyphenate: true)
  set par(justify: true, leading: 0.66em, spacing: 0.66em,
          first-line-indent: (amount: indent, all: true))
  body
}

// ------------------------------------------------------------- the text

// A word glossed at the foot of this page.
#let mark-styles = (
  underline: it => underline(stroke: (paint: faint, thickness: 0.55pt, dash: "dotted"),
                             offset: 2.4pt, evade: false, it),
  "none": it => it,
)

// Where a page of the 1911 volume begins.
#let page-marker(n) = text(size: 0.62em, fill: soft, baseline: -0.45em, str(n)) + h(0.15em)

#let render-seg(s, marked, mark) = {
  if "pb" in s { page-marker(s.pb) }
  else if "n" in s { super(marked.at("n" + str(s.n), default: "*") + ")") }
  else if "s" in s { [ ] }
  else {
    let c = if s.i == 1 { emph(s.t) } else { s.t }
    if s.o >= 0 and str(s.o) in marked { mark(c) } else { c }
  }
}

#let render-segs(segs, marked, mark) = segs.map(s => render-seg(s, marked, mark)).join()

#let essay-title(body) = align(center, block(above: 1.0cm, below: 0.35cm,
  text(size: 19pt, weight: "bold", body)))
#let essay-sub(body) = align(center, block(above: 0.2cm, below: 0.25cm, text(size: 12pt, body)))
#let essay-date(body) = align(center, block(below: 0.7cm, text(size: 12pt, style: "italic", body)))
// Lines set apart in letters: a heading or salutation (centred), a date or
// signature (flush right), a line of verse.
#let text-head(body) = align(center, block(above: 1.1em, below: 0.6em, body))
#let text-right(body) = block(width: 100%, above: 0.5em, below: 0.5em, {
  set par(first-line-indent: 0pt, justify: false)
  align(right, body)
})
#let text-verse(body) = pad(left: 3em, {
  set par(first-line-indent: 0pt, justify: false, hanging-indent: 1em)
  body
})
#let section-gap = v(1.1em)
#let section-rule = align(center, block(above: 0.7em, below: 0.9em,
  line(length: 3cm, stroke: 0.5pt + soft)))

// The part [a, b) of the essay's segments, as blocks.
#let render-text(data, a, b, marked, mark) = {
  for blk in data.blocks {
    let (s, e) = (calc.max(blk.start, a), calc.min(blk.end, b))
    if s > e or (s == e and blk.kind not in ("rule", "gap")) { continue }
    if blk.kind in ("rule", "gap") {
      if blk.start >= a and blk.start < b { if blk.kind == "rule" { section-rule } else { section-gap } }
      continue
    }
    let body = render-segs(data.segs.slice(s, e), marked, mark)
    if blk.kind == "title" { essay-title(body) }
    else if blk.kind == "date" { essay-date(body) }
    else if blk.kind == "sub" { essay-sub(body) }
    else if blk.kind == "head" { text-head(body) }
    else if blk.kind == "right" { text-right(body) }
    else if blk.kind == "verse" { text-verse(body) }
    else {
      let first = s == blk.start
      let last = e == blk.end
      par(first-line-indent: if first { (amount: indent, all: true) } else { 0pt },
          body + if not last { linebreak(justify: true) })
    }
  }
}

// --------------------------------------------------------------- glosses

#let hint-text(h) = text(size: 0.88em, fill: soft, h)

#let gloss-run(o) = {
  text(weight: "bold", o.form)
  if o.hint != "" { [ ]; hint-text(o.hint) }
  if o.lemma != "" { [ ]; text(style: "italic", fill: soft, o.lemma) }
  [ ]
  o.gloss
}

#let gloss-footer(occs) = {
  set text(size: gloss-size, hyphenate: false)
  set par(justify: true, leading: 0.43em, first-line-indent: 0pt, spacing: 0pt)
  block(above: 0pt, below: 5pt, line(length: 100%, stroke: 0.4pt + faint))
  par(occs.map(gloss-run).join([ #text(fill: soft, size: 0.8em, baseline: -0.08em)[•] ]))
}

#let notes-block(data, ids, marked, mark) = {
  block(above: 0.9em, below: 0.35em, line(length: 2.2cm, stroke: 0.4pt + soft))
  set text(size: 9pt)
  set par(first-line-indent: (amount: indent, all: true), leading: 0.5em, spacing: 0.4em)
  for (k, i) in ids.enumerate() {
    par[#("*" * (k + 1))) #render-segs(data.notes.at(i), marked, mark)]
  }
}

// ------------------------------------------------------------ pagination

// Occurrences in [a, b), in reading order (a note's at its marker), and the
// notes whose markers fall there.
#let occurrences-in(data, a, b) = {
  let (occs, seen, notes) = ((), (:), ())
  for s in data.segs.slice(a, b) {
    let group = if "n" in s { notes.push(s.n); data.notes.at(s.n) } else { (s,) }
    for t in group {
      if "o" in t and t.o >= 0 and str(t.o) not in seen {
        seen.insert(str(t.o), true)
        occs.push(t.o)
      }
    }
  }
  (occs, notes)
}

// Which occurrences get a gloss on page p, given where each word was last
// glossed: the first on the page, unless glossed fewer than `gap` pages ago
// or already on as many pages as allowed.
#let select(data, occs, history, p) = {
  let (chosen, keys, list) = ((:), (:), ())
  for i in occs {
    let o = data.occ.at(i)
    if o.k in keys { continue }
    let h = history.at(o.k, default: ())
    if h.len() > 0 and (h.len() >= o.lim or p - h.last() < data.settings.gap) { continue }
    keys.insert(o.k, true)
    chosen.insert(str(i), true)
    list.push(o)
  }
  (chosen, list)
}

#let page-body(data, a, b, history, p, mark, fill: false) = {
  let (occs, notes) = occurrences-in(data, a, b)
  let (marked, list) = select(data, occs, history, p)
  // the notes on this page are marked *), **), … in order, as in 1911
  for (k, id) in notes.enumerate() { marked.insert("n" + str(id), "*" * (k + 1)) }
  render-text(data, a, b, marked, mark)
  if notes.len() > 0 { notes-block(data, notes, marked, mark) }
  if fill { v(1fr) }
  if list.len() > 0 { v(1.1em); gloss-footer(list) }
}

#let essay(data, running: "") = context {
  let mark = mark-styles.at(data.settings.mark)
  // Places where a page may end: before a space (the next page starts after
  // it) or at the end of a block.
  let breaks = ()
  for (k, s) in data.segs.enumerate() { if "s" in s { breaks.push((k, k + 1)) } }
  for blk in data.blocks { breaks.push((blk.end, blk.end)) }
  breaks = breaks.sorted(key: x => x.at(0)).dedup()
  let n = data.segs.len()
  let (a, p, history, first-page) = (0, 1, (:), data.settings.first-page)
  while a < n {
    let fits(b) = measure(block(width: text-width,
      page-body(data, a, b, history, p, mark))).height <= text-height - 2pt
    // Binary search for the last break that still fits.
    let cands = breaks.filter(x => x.at(0) > a)
    let (lo, hi) = (0, cands.len() - 1)
    if fits(cands.at(hi).at(0)) { lo = hi } else {
      while hi - lo > 1 {
        let mid = calc.div-euclid(lo + hi, 2)
        if fits(cands.at(mid).at(0)) { lo = mid } else { hi = mid }
      }
    }
    // Leave the last page more than a stub: if little would remain, end
    // this page earlier.
    let min-tail = 120
    if cands.at(lo).at(1) < n and n - cands.at(lo).at(1) < min-tail {
      let earlier = cands.slice(0, lo + 1).filter(x => x.at(0) <= n - min-tail)
      if earlier.len() > 0 { lo = cands.position(x => x == earlier.last()) }
    }
    let (b, next) = cands.at(lo)
    // 1911 pages on this page
    let pages = (first-page,)
    for s in data.segs.slice(a, b) { if "pb" in s { pages.push(s.pb) } }
    let span = if pages.len() == 1 or pages.first() == pages.last() { str(pages.first()) }
               else { str(pages.first()) + "–" + str(pages.last()) }
    let (occs, _) = occurrences-in(data, a, b)
    let (_, list) = select(data, occs, history, p)
    page(header: {
        set text(size: 8.5pt, fill: soft)
        grid(columns: (1fr, auto, 1fr), str(p), text(tracking: 0.08em, upper(running)),
             align(right)[1911: #span])
      },
      footer: none,
      { page-body(data, a, b, history, p, mark, fill: true)
        [#metadata((page: p, glosses: list.len(), orig: span, words: b - a)) <page-stats>] })
    for o in list { history.insert(o.k, history.at(o.k, default: ()) + (p,)) }
    first-page = pages.last()
    (a, p) = (next, p + 1)
  }
}
