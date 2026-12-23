"""Lightweight RAG retrieval (BM25, standard library only; no vector service needed)."""
import math
import re
from collections import Counter

PAGE_TAG = re.compile(r'\[صفحه (\d+)\]')
_NORMALIZE = str.maketrans('يكىۀة۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', 'یکیهه01234567890123456789', 'ـًٌٍَُِّْ')
STOP = set('و در به از که را با برای این آن است شد می یک تا بر چه چیست کدام the a an of to in is are and or for on what which how'.split())

def tokens(text: str) -> list[str]:
    text = text.translate(_NORMALIZE).replace('\u200c', ' ').lower()
    return [w for w in re.findall(r'\w+', text) if w not in STOP and len(w) > 1]

def page_chunks(text: str, size: int = 1200, overlap: int = 200) -> list[dict]:
    parts = PAGE_TAG.split(text)
    pages = [(None, parts[0])] + [(int(parts[i]), parts[i + 1]) for i in range(1, len(parts), 2)]
    chunks = []
    for page, body in pages:
        body = body.strip()
        start = 0
        while start < len(body):
            end = min(start + size, len(body))
            chunks.append({'page': page, 'text': body[start:end]})
            if end == len(body):
                break
            start = end - overlap
    return chunks

def retrieve(chunks: list[dict], query: str, k: int = 4) -> list[dict]:
    docs = [Counter(tokens(c['text'])) for c in chunks]
    if not docs:
        return []
    average = sum(sum(d.values()) for d in docs) / len(docs) or 1
    terms = set(tokens(query))
    frequency = {t: sum(t in d for d in docs) for t in terms}
    scored = []
    for index, d in enumerate(docs):
        length = sum(d.values())
        score = sum(math.log(1 + (len(docs) - frequency[t] + .5) / (frequency[t] + .5)) *
                    d[t] * 2.5 / (d[t] + 1.5 * (.25 + .75 * length / average))
                    for t in terms if d[t])
        if score > 0:
            scored.append((score, index))
    return [chunks[i] for _, i in sorted(scored, key=lambda s: (-s[0], s[1]))[:k]]
