"""A small tokenizer for English museum text, including catalogue numbers."""
from collections import Counter
from pathlib import Path
import re
from statistics import mean, median, pstdev
import unicodedata

# Figure 1, COMM034 Coursework 2026. Filtering applies only to the word ranking.
STOP = set("""
i me my myself we our ours ourselves you your yours yourself yourselves he him
his himself she her hers herself it its itself they them their theirs themselves
what which who whom this that these those am is are was were be been being have
has had having do does did doing a an the and but if or because as until while
of at by for with about against between into through during before after above
below to from up down in out on off over under again further then once here there
when where why how all any both each few more most other some such no nor not
only own same so than too very s t can will just don should now
""".split())
# Keep decimals, abbreviations, catalogue marks and apostrophes within words.
SCAN = re.compile(
    r"(?P<title>\b(?:dr|ms|mrs|mr|no|fig|approx|st|c)\.(?=\s+\w))"
    r"|(?P<word>\d+(?:[.,:]\d+)+|[^\W_]+(?:[-'][^\W_]+)*)"
    r"|(?P<end>[.?!…]+|\n[ \t]*\n)"
)


def sentences(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    text = text.replace("’", "'").replace("\r\n", "\n").replace("\r", "\n")
    group = []
    for m in SCAN.finditer(text):
        if m.lastgroup == "end":
            if group:
                yield group
                group = []
        else:
            group.append(m.group().rstrip("."))
    if group:
        yield group


def rank(counts, limit):
    # Alphabetical ties give stable comparisons even when paragraphs move.
    pairs = sorted(counts.items(), key=lambda p: (-p[1], p[0]))[:limit]
    return [{"term": t, "count": n} for t, n in pairs]


def inspect_label(raw):
    words, openings, sizes = Counter(), Counter(), []
    for sentence in sentences(raw.decode("utf-8-sig")):
        sizes.append(len(sentence))
        openings[sentence[0]] += 1
        words.update(w for w in sentence if w not in STOP)
    return {
        "words": sum(sizes), "sentences": len(sizes),
        "terms": rank(words, 50), "openings": rank(openings, 30),
        "lengths": {
            "mean": mean(sizes) if sizes else None,
            "median": median(sizes) if sizes else None,
            "sd": pstdev(sizes) if sizes else None,
            "histogram": [{"words": n, "sentences": k}
                          for n, k in sorted(Counter(sizes).items())],
            "longest": max(sizes, default=0)
        },
    }


def word_frequency(filename):
    return inspect_label(Path(filename).read_bytes())["terms"]


def sentence_starts(filename):
    return inspect_label(Path(filename).read_bytes())["openings"]


def sentence_lengths(filename):
    stats = inspect_label(Path(filename).read_bytes())["lengths"]
    return {key: stats[key] for key in ("mean", "median", "sd")}
