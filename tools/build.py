#!/usr/bin/env python3
"""Build the glossed reading edition: text + glosses → Typst → PDF.

  .venv/bin/python tools/build.py [PIECE ...] [options]

A piece is a text/NAME.txt with its metadata in text/NAME.toml; with no
PIECE, all pieces are built. Each piece becomes build/NAME.pdf; the glossary
of basic vocabulary, build/glossary.pdf, is shared by all pieces and always
covers all of them.

Proficiency is set by --known N: the reader is assumed to know the N most
frequent Russian lemmas (RNC frequency list); every other word gets a gloss,
as do archaic words and common words in unfamiliar senses (lexicon flags).
"""
import argparse
import csv
import json
import os
import re
import subprocess
import sys
import time
import tomllib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kirlib as K  # noqa: E402

GLOSSES = os.path.join(K.ROOT, "glosses")


def norm(s):
    return s.lower().replace("ё", "е")


def read_tsv(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        lines = [l for l in f if l.strip() and not l.startswith("#")]
    for row in csv.reader(lines[1:], delimiter="\t", quoting=csv.QUOTE_NONE):
        rows.append(row + [""] * (4 - len(row)))
    return rows


def load_glosses(piece=None):
    """The shared lexicon, form overrides and phrases; with a piece, its own
    glosses (glosses/NAME.lexicon.tsv, NAME.forms.tsv, NAME.phrases.tsv:
    senses right only in that text) are laid over the shared ones."""
    lexicon = {}
    paths = [os.path.join(GLOSSES, "lexicon.tsv")]
    if piece and os.path.exists(os.path.join(GLOSSES, piece + ".lexicon.tsv")):
        paths.append(os.path.join(GLOSSES, piece + ".lexicon.tsv"))
    for path in paths:
        for lemma, gloss, flags, _ in read_tsv(path):
            lexicon[norm(lemma)] = (gloss, set(flags.split()))
    forms = {}
    paths = [os.path.join(GLOSSES, "forms.tsv")]
    if piece and os.path.exists(os.path.join(GLOSSES, piece + ".forms.tsv")):
        paths.append(os.path.join(GLOSSES, piece + ".forms.tsv"))
    for path in paths:
        for form, lemma, gloss, flags in read_tsv(path):
            forms[form] = (lemma, gloss or None, set(flags.split()) if flags else None)
    # a piece's own phrases (foreign passages, say) come first
    phrases = []
    paths = [os.path.join(GLOSSES, "phrases.tsv")]
    if piece and os.path.exists(os.path.join(GLOSSES, piece + ".phrases.tsv")):
        paths.insert(0, os.path.join(GLOSSES, piece + ".phrases.tsv"))
    for path in paths:
        for pattern, gloss, flags, _ in read_tsv(path):
            phrases.append((pattern, re.compile(r"(?<!\S)(?:" + pattern + r")(?!\S)", re.I),
                            gloss, set(flags.split())))
    return lexicon, forms, phrases


# ---------------------------------------------------------------- analysis

def strip_markup(text):
    """Remove _italic_ markers; return plain text and italic (start, end) spans."""
    plain, spans, start = [], [], None
    for ch in text:
        if ch == "_":
            if start is None:
                start = len(plain)
            else:
                spans.append((start, len(plain)))
                start = None
        else:
            plain.append(ch)
    return "".join(plain), spans


HINTS = [("GRND", "ger."), ("PRTF", "part."), ("PRTS", "part."),
         ("COMP", "comp."), ("Supr", "superl.")]


class Occurrence:
    """One glossable word or phrase in the text."""
    def __init__(self, key, form, lemma, hint, gloss, flags, spans, rank, head=""):
        self.key, self.form, self.lemma, self.hint = key, form, lemma, hint
        self.head = head  # dictionary form, as the glossary shows it
        self.gloss, self.flags, self.spans, self.rank = gloss, flags, spans, rank


def occurrences(plain, lexicon, forms, phrases, missing, page):
    toks = [t for t in K.words(plain)]
    # modern forms, keeping an initial capital (some phrases need it)
    mods = [(m[0].upper() + m[1:]) if w[0].isupper() else m
            for w, m in ((w, K.analyse(w)[0]) for w, _, _ in toks)]
    # phrases, matched on the modern forms joined by single spaces
    joined, starts = "", []
    for m in mods:
        starts.append(len(joined))
        joined += m + " "
    covered = [False] * len(toks)
    found = []
    for pattern, rx, gloss, flags in phrases:
        for m in rx.finditer(joined):
            i = starts.index(m.start()) if m.start() in starts else None
            if i is None:
                continue
            j = i
            while j < len(toks) and starts[j] < m.end():
                j += 1
            if any(covered[i:j]):
                continue
            for k in range(i, j):
                covered[k] = True
            # the phrase as printed: foreign ones keep their capitals, and a
            # long one (a sentence in German, say) is cut to its ends
            if j - i > 6:
                form = (plain[toks[i][1]:toks[i + 2][2]] + " … "
                        + plain[toks[j - 2][1]:toks[j - 1][2]])
            else:
                form = plain[toks[i][1]:toks[j - 1][2]]
            if not re.search("[a-zA-Z]", form):
                form = form.lower()
            found.append((i, Occurrence("phr:" + pattern, form, "", "", gloss, flags,
                                        [(s, e) for _, s, e in toks[i:j]], 0)))
    for i, (w, s, e) in enumerate(toks):
        if covered[i] or len(w) < 2 or re.search("[a-zA-Z]", w):
            continue
        low = w.lower()
        mod, lemma, tag, _ = K.analyse(w)
        # начало/начала with an infinitive (up to three words on, with only
        # adverbs, prepositions or pronouns between) is the verb начать
        if norm(lemma) == "начало":
            for j in range(i + 1, min(i + 4, len(toks))):
                jtag = K.analyse(toks[j][0])[2]
                if re.search(r"[,.;:!?—]", plain[toks[j - 1][2]:toks[j][1]]) \
                        or re.search(r"\b(VERB|ADJS|PRTS|NOUN|ADJF)\b", jtag):
                    break
                if "INFN" in jtag or toks[j][0].lower() == "себя":
                    lemma, tag = "начать", ""
                    break
        gloss = flags = None
        if low in forms:
            lemma, gloss, flags = forms[low]
            tag = ""
        lex = lexicon.get(norm(lemma))
        if gloss is None:
            gloss = lex[0] if lex else None
        if flags is None:
            flags = lex[1] if lex else set()
        rank = K.rank(lemma)
        if gloss is None:
            if rank > 300:
                missing.setdefault(lemma, (page, w))
            gloss = "?"
        hint = ""
        if norm(mod) != norm(lemma):
            hint = next((h for t, h in HINTS if t in tag), "")
        shown_lemma = "" if (norm(mod) == norm(lemma) or "name" in flags) else lemma
        form = w if "name" in flags else low
        found.append((i, Occurrence(norm(lemma), form, shown_lemma, hint, gloss, flags,
                                    [(s, e)], rank, head=lemma)))
    found.sort(key=lambda x: x[0])
    return [o for _, o in found]


def wanted(o, args):
    f = o.flags
    if "skip" in f or "easy" in f:
        return False
    if "cog" in f:
        return args.cognates and o.rank > args.known
    if o.key.startswith("phr:") or f & {"arch", "sense", "name"}:
        return True
    return o.rank > args.known


# --------------------------------------------------------------- glossary

def first_letters(s, n):
    return norm(s).replace("-", "")[:n]


def glossary(vocab, lexicon, args):
    """The words the footers leave out because the reader is assumed to know
    them (rank ≤ known, or flagged easy/cog), and every other word of rank
    ≤ known: one entry per lemma, with its forms as printed. A form far from
    its headword in the alphabet (его → он) gets a cross-reference.
    International words (cog) form a section of their own."""
    entries = {}
    for o in vocab:
        if o.key.startswith("phr:") or "name" in o.flags:
            continue
        key, flags, head, gloss = o.key, set(o.flags), o.head, o.gloss
        lex = lexicon.get(key)
        # placeholder entries such as тем "(from тот)" point to their lemma
        if lex and "skip" in lex[1]:
            m = re.search(r"from (\S+?)\)$", lex[0])
            if not m or norm(m.group(1)) not in lexicon:
                continue
            key = head = norm(m.group(1))
            lex, flags, gloss = lexicon[key], lexicon[key][1], lexicon[key][0]
        # leave out what is skipped, and rarer words that the footers gloss
        if "skip" in flags or (wanted(o, args) and o.rank > args.known):
            continue
        main = lex[0] if lex and "skip" not in lex[1] else gloss
        if main == "?":
            continue
        e = entries.setdefault(key, {"head": head, "gloss": main, "forms": {},
                                     "extra": {}, "cog": "cog" in flags})
        if "ё" in head and "ё" not in e["head"]:
            e["head"] = head
        e["forms"][o.form] = norm(K.analyse(o.form)[0])
        if gloss != "?" and gloss not in e["gloss"]:
            e["extra"][o.form] = gloss
    items, xrefs = [], {}
    for key, e in entries.items():
        h = norm(e["head"])
        n = 2 if len(h) >= 2 else 1
        forms = sorted((f for f in e["forms"] if norm(f) != h), key=lambda f: e["forms"][f])
        for f in forms:
            if first_letters(e["forms"][f], n) != first_letters(h, n):
                x = xrefs.setdefault((f, e["cog"]), {"sort": e["forms"][f], "to": []})
                if e["head"] not in x["to"]:
                    x["to"].append(e["head"])
        items.append({"sort": h, "head": e["head"], "gloss": e["gloss"], "forms": forms,
                      "extra": [[f, g] for f, g in e["extra"].items()], "cog": e["cog"]})
    items += [{"sort": x["sort"], "xref": [f], "to": x["to"], "cog": cog}
              for (f, cog), x in xrefs.items()]
    items.sort(key=lambda it: (it["sort"].replace("-", " "), "xref" in it))

    def section(cog):
        groups = []
        for it in (it for it in items if it["cog"] == cog):
            # consecutive cross-references to the same headword become one
            if "xref" in it and groups and "xref" in groups[-1]["items"][-1] \
                    and groups[-1]["items"][-1]["to"] == it["to"]:
                groups[-1]["items"][-1]["xref"] += it["xref"]
                continue
            letter = it["sort"][0].upper()
            if not groups or groups[-1]["letter"] != letter:
                groups.append({"letter": letter, "items": []})
            groups[-1]["items"].append(it)
        return groups
    return {"main": section(False), "cog": section(True)}


# ------------------------------------------------------------------ output

def tstr(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def segments(plain, italics, spans, notes_at):
    """Cut a paragraph into segments: runs of text with the same italics and
    occurrence, single spaces (where a page may break), note markers."""
    n = len(plain)
    ital = [0] * n
    for s, e in italics:
        for k in range(s, e):
            ital[k] = 1
    occ = [-1] * n
    for s, e, i in spans:
        for k in range(s, e):
            occ[k] = i
    note = [None] * n
    for at, length, nid in notes_at:
        for k in range(at, at + length):
            note[k] = nid
    segs, k = [], 0
    while k < n:
        if plain[k] == " ":
            if not segs or "s" not in segs[-1]:
                segs.append({"s": 1})
            k += 1
        elif note[k] is not None:
            segs.append({"n": note[k]})
            nid = note[k]
            while k < n and note[k] == nid:
                k += 1
        else:
            j = k
            while (j < n and plain[j] != " " and note[j] is None
                   and ital[j] == ital[k] and occ[j] == occ[k]):
                j += 1
            segs.append({"t": plain[k:j], "i": ital[k], "o": occ[k]})
            k = j
    return segs


def pieces():
    """All pieces, in the order of the 1911 volumes: [(name, meta)]."""
    found = []
    for fn in os.listdir(os.path.join(K.ROOT, "text")):
        if fn.endswith(".toml"):
            if not os.path.exists(os.path.join(K.ROOT, "text", fn[:-5] + ".txt")):
                print(f"(skipping {fn[:-5]}: no text/{fn[:-5]}.txt yet)")
                continue
            meta = tomllib.load(open(os.path.join(K.ROOT, "text", fn), "rb"))
            first = int(re.match(r"\d+", meta["pages"]).group(0))
            found.append((("I", "II", "III").index(meta["volume"]), first, fn[:-5], meta))
    return [(name, meta) for _, _, name, meta in sorted(found)]


def build(name, meta, args):
    """Analyse one piece and write build/NAME.json and build/NAME.typ.
    Return (missing glosses, all its occurrences)."""
    lexicon, forms, phrases = load_glosses(name)
    pages = K.read_text(os.path.join(K.ROOT, "text", name + ".txt"))
    typ = os.path.join(K.ROOT, "build", name + ".typ")
    missing, occs, blocks, segs, notes, vocab = {}, [], [], [], [], []
    # author's footnotes, in order; their markers "*)" are matched in order
    note_texts = [p for _, paras in pages for p in paras if p.kind == "note"]
    marker_count = 0

    def gloss_spans(plain, page):
        spans = []
        for o in occurrences(plain, lexicon, forms, phrases, missing, page):
            vocab.append(o)
            if not wanted(o, args):
                continue
            i = len(occs)
            occs.append({"k": o.key, "form": o.form, "lemma": o.lemma, "hint": o.hint,
                         "gloss": o.gloss, "lim": 1 if "name" in o.flags else args.repeat})
            spans += [(s, e, i) for s, e in o.spans]
        return spans

    for note in note_texts:
        plain, italics = strip_markup(note.text)
        notes.append(segments(plain, italics, gloss_spans(plain, 0), []))
    first = pages[0][0]
    for num, paras in pages:
        first_on_page = True
        for p in paras:
            if p.kind == "note":
                continue
            plain, italics = strip_markup(p.text)
            spans = gloss_spans(plain, num) if p.kind in ("p", "head", "right", "verse") else []
            notes_at = []
            for m in re.finditer(r"\*+\)", plain):     # *) or **)
                notes_at.append((m.start(), m.end() - m.start(), marker_count))
                marker_count += 1
            new = segments(plain, italics, spans, notes_at)
            marker = [{"pb": num}] if first_on_page and num != first else []
            first_on_page = False
            if p.kind == "p" and p.cont and blocks and blocks[-1]["kind"] == "p":
                segs.extend([{"s": 1}] + marker + new)
                blocks[-1]["end"] = len(segs)
                continue
            start = len(segs)
            segs.extend(marker + new)
            blocks.append({"kind": p.kind, "start": start, "end": len(segs)})
    if marker_count != len(notes):
        sys.exit(f"{marker_count} note markers but {len(notes)} notes")
    data = {"settings": {"gap": args.gap, "mark": args.mark, "first-page": first},
            "blocks": blocks, "segs": segs, "notes": notes, "occ": occs}
    os.makedirs(os.path.dirname(typ), exist_ok=True)
    json.dump(data, open(typ[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False)
    open(typ, "w", encoding="utf-8").write("\n".join([
        '#import "/typst/edition.typ": *',
        '#import "/typst/front.typ": *',
        f'#let meta = toml("/text/{name}.toml")',
        '#show: edition.with(title: meta.title, author: meta.at("author", default: "Иванъ Кирѣевскій"))',
        f"#front(meta, known: {args.known}, repeat: {args.repeat}, gap: {args.gap}, "
        f"cognates: {'true' if args.cognates else 'false'})",
        f'#essay(json("{name}.json"), running: meta.running)', ""]))
    return missing, vocab


def write_glossary(vocab, all_pieces, args):
    """The shared glossary of basic words, over all pieces: build/glossary.*"""
    lexicon, _, _ = load_glosses()
    gdata = glossary(vocab, lexicon, args)
    gdata["settings"] = {"known": args.known,
                         "pieces": [{"title": m["title"], "year": m["year"]}
                                    for _, m in all_pieces]}
    gtyp = os.path.join(K.ROOT, "build", "glossary.typ")
    json.dump(gdata, open(gtyp[:-4] + ".json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=0)
    open(gtyp, "w", encoding="utf-8").write(
        '#import "/typst/glossary.typ": *\n#glossary(json("glossary.json"))\n')
    count = lambda sec: (sum("head" in it for g in sec for it in g["items"]),
                         sum("xref" in it for g in sec for it in g["items"]))
    return gtyp, (*count(gdata["main"]), count(gdata["cog"])[0])


def compile_typst(typ, pdf):
    subprocess.run(["typst", "compile", "--root", K.ROOT, typ, pdf], check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pieces", nargs="*", metavar="PIECE",
                    help="pieces to build, as NAME or text/NAME.txt (default: all)")
    ap.add_argument("--known", type=int, default=1000,
                    help="assume the reader knows the N most frequent lemmas (default 1000)")
    ap.add_argument("--repeat", type=int, default=3,
                    help="gloss a word on at most this many pages (default 3)")
    ap.add_argument("--gap", type=int, default=3,
                    help="gloss a word again only this many pages later (default 3)")
    ap.add_argument("--cognates", action="store_true", help="gloss international words too")
    ap.add_argument("--mark", choices=["underline", "none"], default="underline",
                    help="how glossed words are marked in the text")
    ap.add_argument("--no-pdf", action="store_true",
                    help="only analyse and report missing glosses; write no PDF")
    args = ap.parse_args()
    all_pieces = pieces()
    names = [n for n, _ in all_pieces]
    todo = [os.path.basename(p).split(".")[0] for p in args.pieces] or names
    for n in todo:
        if n not in names:
            sys.exit(f"unknown piece {n!r} (pieces: {', '.join(names)})")
    vocab = []
    for name, meta in all_pieces:
        missing, occ = build(name, meta, args)
        vocab += occ
        if name not in todo:
            continue
        if missing:
            print(f"{name}: {len(missing)} lemmas above rank 300 have no gloss yet:")
            for lemma, (page, w) in sorted(missing.items(), key=lambda x: x[1]):
                print(f"   p. {page}: {w} ({lemma}, rank {K.rank(lemma)})")
        if args.no_pdf:
            continue
        typ = os.path.join(K.ROOT, "build", name + ".typ")
        print(f"{name}: typesetting ({time.strftime('%H:%M:%S')})", flush=True)
        compile_typst(typ, typ[:-4] + ".pdf")
        q = subprocess.run(["typst", "eval", "--root", K.ROOT, "--in", typ,
                            "query(<page-stats>).map(it => it.value)"],
                           check=True, capture_output=True, text=True)
        stats = json.loads(q.stdout)
        g = [s["glosses"] for s in stats]
        print(f"wrote build/{name}.pdf: {len(stats)} text pages, {sum(g)} glosses "
              f"(per page: min {min(g)}, max {max(g)}, mean {sum(g) / len(g):.1f})",
              flush=True)
    if args.no_pdf:
        return
    gtyp, (words, xr, cog) = write_glossary(vocab, all_pieces, args)
    print(f"glossary: typesetting ({time.strftime('%H:%M:%S')})", flush=True)
    compile_typst(gtyp, gtyp[:-4] + ".pdf")
    pages = subprocess.run(["pdfinfo", gtyp[:-4] + ".pdf"], capture_output=True,
                           text=True).stdout
    pages = re.search(r"Pages:\s+(\d+)", pages).group(1)
    print(f"wrote build/glossary.pdf ({', '.join(names)}): {pages} pages, {words} words, "
          f"{xr} cross-references, {cog} international words")


if __name__ == "__main__":
    main()
