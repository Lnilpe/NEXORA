"""Deterministic retrieval of stored conversation messages."""

import re
from collections import Counter


def _terms(text):
    return set(re.findall(r"[^\W\d_]{3,}", text.casefold()))


def search_history(history, query, limit=5):
    """Return matching stored messages, ranked by lexical overlap.

    History must contain only messages the caller is authorized to read.
    The caller should exclude the current question from history.
    This is lexical retrieval, not semantic memory.
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Поисковый запрос не может быть пустым.")
    if type(limit) is not int or limit < 1:
        raise ValueError("Некорректный лимит поиска.")

    terms = _terms(query)
    if not terms:
        return []

    candidates = []
    frequencies = Counter()
    for index, message in enumerate(history):
        if message["role"] not in {"user", "assistant"}:
            continue
        overlap = terms & _terms(message["content"])
        if overlap:
            frequencies.update(overlap)
            candidates.append((index, message, overlap))

    ranked = sorted(
        candidates,
        key=lambda item: (
            sum(1 / frequencies[word] for word in item[2]),
            item[0],
        ),
        reverse=True,
    )
    return [dict(message) for _, message, _ in ranked[:limit]]
