"""Small local retrieval over the approved knowledge file."""

import re
from dataclasses import dataclass
from pathlib import Path

KNOWLEDGE = Path(__file__).parent / "knowledge" / "churn.md"
STOP_WORDS = frozenset(
    "a an and are as at be by can do for from how i in is it me of on or the to what when with".split()
)
ARABIC_ALIASES = {
    "تسرب": ("churn",),
    "العملاء": ("customer", "churn"),
    "العميل": ("customer",),
    "معدل": ("rate",),
    "احتمال": ("probability",),
    "احتمالية": ("probability",),
    "التنبؤ": ("prediction", "predict"),
    "توقع": ("prediction",),
    "الخدمة": ("service",),
}


@dataclass(frozen=True)
class Document:
    id: str
    title: str
    text: str


def tokens(text: str) -> set[str]:
    words = set(re.findall(r"[^\W_]+", text.lower())) - STOP_WORDS
    return words | {alias for word in words for alias in ARABIC_ALIASES.get(word, ())}


def load_documents(path: Path = KNOWLEDGE) -> list[Document]:
    sections = path.read_text(encoding="utf-8").split("\n## ")
    documents = []
    for index, section in enumerate(sections[1:], start=1):
        title, _, text = section.partition("\n")
        if title.strip() and text.strip():
            documents.append(Document(f"churn-{index}", title.strip(), text.strip()))
    return documents


def retrieve(query: str, documents: list[Document], limit: int = 3) -> list[Document]:
    query_tokens = tokens(query)
    scored = [
        (len(query_tokens & tokens(f"{doc.title} {doc.text}")), doc)
        for doc in documents
    ]
    scored.sort(key=lambda item: (-item[0], item[1].id))
    return [doc for score, doc in scored if score > 0][:limit]
