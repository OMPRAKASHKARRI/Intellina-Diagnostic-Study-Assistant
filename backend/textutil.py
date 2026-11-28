import re

STOPWORDS = set("""a an the and or but if then of in on at to for from by with without about as is are was were be been being
this that these those it its into over under between within than so such not no nor can could should would may might will
shall do does did done has have had having which who whom whose what when where why how also each other any all some more most
very their there they them we you your our us he she his her i me my one two three first second per via use used using
explain describe define tell give show find derive discuss mention write state calculate please""".split())
# note: "first" is kept as a stopword for hashing noise only in embeddings; topic matching uses keep_all


def stem(w: str) -> str:
    for suf in ("ations", "ation", "ings", "ing", "ies", "es", "ed", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


def tokens(text: str, drop_stop: bool = True):
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if drop_stop and (w in STOPWORDS or len(w) < 2):
            continue
        out.append(stem(w))
    return out


def token_set(text: str, drop_stop: bool = True) -> set:
    return set(tokens(text, drop_stop))


def coverage(small: str, big: str) -> float:
    """Fraction of `small`'s content tokens that appear in `big`."""
    s = token_set(small, drop_stop=False) - {stem(w) for w in ("the", "of", "and", "a", "an", "in", "to")}
    if not s:
        return 0.0
    return len(s & token_set(big, drop_stop=False)) / len(s)


def split_sentences(text: str):
    text = re.sub(r"\s+", " ", text).strip()
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text) if s.strip()]
