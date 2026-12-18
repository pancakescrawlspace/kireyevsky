"""Shared code: reading the edited text, tokenising, lemmatising, ranking."""
import csv
import functools
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------- the text

class Para:
    """A paragraph (or a piece of one) on one page."""
    def __init__(self, kind, text, cont=False):
        self.kind = kind          # "p", "title", "sub", "date", "rule", "note"
        self.text = text          # with _italic_ markup
        self.cont = cont          # continues a paragraph from the previous page


def read_text(path):
    """Return [(page_number, [Para])] from a text file in text/ format."""
    pages = []
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line:
            continue
        if line.startswith("# "):
            pages.append((int(line[2:]), []))
        elif line.startswith("@title "):
            pages[-1][1].append(Para("title", line[7:]))
        elif line.startswith("@date "):
            pages[-1][1].append(Para("date", line[6:]))
        elif line.startswith("@sub "):
            pages[-1][1].append(Para("sub", line[5:]))
        elif line.startswith(("@head ", "@right ", "@verse ")):  # set apart:
            kind, _, rest = line[1:].partition(" ")      # centred, flush right, verse line
            pages[-1][1].append(Para(kind, rest))
        elif line in ("@rule", "@gap"):           # section break: a rule, or space
            pages[-1][1].append(Para(line[1:], ""))
        elif line.startswith("*) "):
            pages[-1][1].append(Para("note", line[3:]))
        elif line.startswith("+ "):
            pages[-1][1].append(Para("p", line[2:], cont=True))
        else:
            pages[-1][1].append(Para("p", line))
    return pages


# A stress mark (combining acute, as in что́, бо́льшія) belongs to its word.
ACUTE = "\u0301"
WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|\u0301)*(?:-[^\W\d_](?:[^\W\d_]|\u0301)*)*")


def words(text):
    """Word tokens with their spans, ignoring the italic markup. The token is
    given without stress marks; its span includes them."""
    return [(m.group(0).replace(ACUTE, ""), m.start(), m.end()) for m in WORD.finditer(text)]


# ------------------------------------------------------- spelling → modern

TABLE = str.maketrans({"ѣ": "е", "Ѣ": "Е", "і": "и", "І": "И", "ѳ": "ф", "Ѳ": "Ф",
                       "ѵ": "и", "Ѵ": "И"})
VOICELESS = "кпстфхцчшщ"


SPECIAL = {  # pre-reform form → modern form, where rules don't reach
    "ея": "её", "нея": "неё", "онѣ": "они", "однѣ": "одни",
    "разсчетъ": "расчёт", "разсчетамъ": "расчётам",
    "еслибы": "если бы", "однакоже": "однако", "возмемъ": "возьмём",
    "тысящелѣтіе": "тысячелетие", "зависило": "зависело",
    "отрослей": "отраслей", "борящимся": "борющимся",
    "осьмнадцатаго": "восемнадцатого", "восьмнадцатаго": "восемнадцатого",
    "италіянскія": "итальянские", "блогоденствіе": "благоденствие",
    "розыскателемъ": "разыскателем", "сверхъ-чувственное": "сверхчувственное",
    "контръ-революцію": "контрреволюцию", "то-есть": "то есть",
}

# Suffix rewrites (old → new), tried on every candidate until nothing changes.
ENDINGS = [("агося", "егося"), ("агося", "огося"), ("ягося", "егося"),
           ("аго", "ого"), ("аго", "его"), ("яго", "его"),
           ("ыя", "ые"), ("ия", "ие"), ("ию", "ью"), ("иею", "ией"),
           ("ою", "ой"), ("ею", "ей")]
INFIXES = [("ия", "иа"), ("разс", "расс"), ("безп", "бесп"), ("безс", "бесс"),
           ("безт", "бест"), ("безк", "беск"), ("изс", "исс")]


def modern_candidates(word):
    """Plausible modern spellings of a pre-reform word, most likely first."""
    low = word.lower()
    w = low.translate(TABLE)
    if w.endswith("ъ"):
        w = w[:-1]
    w = w.replace("ъ-", "-")
    out = [SPECIAL[low]] if low in SPECIAL else []
    out.append(w)
    i = 0
    while i < len(out) and len(out) < 40:
        base = out[i]
        for old, new in ENDINGS:
            if base.endswith(old):
                c = base[:-len(old)] + new
                if c not in out:
                    out.append(c)
        for old, new in INFIXES:
            if old in base[:-1]:
                c = base.replace(old, new)
                if c not in out:
                    out.append(c)
        m = re.match(r"(без|раз|роз|воз|из|низ|чрез|через)(?=[" + VOICELESS + "])", base)
        if m:
            c = m.group(1)[:-1] + "с" + base[len(m.group(1)):]
            if c not in out:
                out.append(c)
        i += 1
    return out


OLD_LOOKING = re.compile(r"(аго|яго|агося|ыя|ия)$")


# ------------------------------------------------------------ lemmatising

@functools.lru_cache(maxsize=None)
def morph():
    import pymorphy3
    return pymorphy3.MorphAnalyzer()


@functools.lru_cache(maxsize=None)
def analyse(word):
    """(modern form, lemma, POS tag string, known?) for a pre-reform word."""
    m = morph()
    cands = modern_candidates(word)
    for c in cands:
        p = m.parse(c)
        if p and p[0].is_known:
            return c, p[0].normal_form, str(p[0].tag), True
    best = next((c for c in cands if not OLD_LOOKING.search(c)), cands[0])
    if "-" in word:
        # a compound (отвлеченно-разсудочное, Европейско-Русскомъ): inflect by
        # its last part, keep the others as they are (modernised)
        head, _, last = word.rpartition("-")
        mod, lemma, tag, known = analyse(last)
        first = "-".join(analyse(h)[0] for h in head.split("-"))
        return first + "-" + mod, first.lower() + "-" + lemma, tag, known
    p = m.parse(best)[0]
    return best, p.normal_form, str(p.tag), False


# -------------------------------------------------------------- frequency

@functools.lru_cache(maxsize=None)
def ranks():
    """lemma → frequency rank (1 = most frequent) from the RNC list."""
    best = {}
    path = os.path.join(ROOT, "data", "freqrnc2011.csv")
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            lemma = row["Lemma"].replace("ё", "е")
            best[lemma] = max(best.get(lemma, 0.0), float(row["Freq(ipm)"]))
    order = sorted(best, key=lambda k: -best[k])
    return {lemma: i + 1 for i, lemma in enumerate(order)}


def rank(lemma):
    return ranks().get(lemma.replace("ё", "е"), 10**6)
