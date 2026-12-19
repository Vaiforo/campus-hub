"""Поиск по материалам о проверке сервисов CampusHub."""

import json
import re
from pathlib import Path

import snowballstemmer
from rank_bm25 import BM25Okapi

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "docs/testing.md"
QUESTIONS = json.loads((ROOT / "tests/rag/questions.json").read_text(encoding="utf-8"))
RESULTS = ROOT / "results/rag"
URL = "https://github.com/Vaiforo/campus-hub/blob/e1c1d49cb011f9ed7c8dc59a10494d620c0ed4d2/docs/testing.md"
CHUNKS = []
for section in SOURCE.read_text(encoding="utf-8").split("\n## ")[1:]:
    title, body = section.split("\n", 1)
    CHUNKS.append({
        "title": title,
        "text": " ".join(body.split()),
        "url": f"{URL}#{title.lower()}",
    })


def tokens(text):
    words = re.findall(r"[а-яa-z0-9_]+", text.lower().replace("ё", "е"))
    return snowballstemmer.stemmer("russian").stemWords(
        [word for word in words if len(word) > 1 or word.isdigit()]
    )


INDEX = BM25Okapi([tokens(c["title"] + " " + c["text"]) for c in CHUNKS])


def retrieve(question, top_k):
    if top_k not in (1, 3):
        raise ValueError("top_k должен быть 1 или 3")
    scores = INDEX.get_scores(tokens(question))
    ranked = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)
    return [CHUNKS[i] for i in ranked[:top_k] if scores[i] > 0]
