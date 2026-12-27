import re

STOP = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "been",
    "being",
    "by",
    "do",
    "does",
    "for",
    "from",
    "has",
    "have",
    "how",
    "in",
    "into",
    "is",
    "it",
    "its",
    "of",
    "on",
    "or",
    "that",
    "the",
    "their",
    "these",
    "they",
    "this",
    "to",
    "two",
    "was",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "will",
    "with",
    "would",
    "according",
    "about",
    "both",
    "can",
    "compare",
    "different",
    "discuss",
    "each",
    "other",
    "between",
    "based",
    "using",
    "through",
}


def terms(q):
    return list(
        dict.fromkeys(
            t
            for t in re.findall(r"[^\W_]+", q.casefold())
            if len(t) > 1 and t not in STOP
        )
    )
