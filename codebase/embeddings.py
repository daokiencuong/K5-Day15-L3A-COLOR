"""Local semantic search for names, categories and addresses in the CSV."""

from functools import lru_cache
from math import hypot
from pathlib import Path


MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


@lru_cache(maxsize=1)
def encoder():
    try:
        from fastembed import TextEmbedding
    except ImportError:
        raise RuntimeError("Cần cài FastEmbed bằng python -m pip install -r requirements.txt.") from None
    cache = Path(__file__).resolve().parents[1] / ".cache" / "foodtour-embeddings"
    return TextEmbedding(model_name=MODEL, cache_dir=str(cache), threads=2)


def unit_vector(vector):
    length = hypot(*vector)
    return tuple(float(value) / length for value in vector) if length else tuple(float(value) for value in vector)


@lru_cache(maxsize=1)
def index_documents(documents):
    return {document: unit_vector(vector) for document, vector in zip(documents, encoder().embed(documents, batch_size=32))}


def relevance(documents, query):
    if not documents:
        return {}
    index = index_documents(tuple(dict.fromkeys(documents)))
    target = unit_vector(next(encoder().embed(query)))
    return {document: sum(left * right for left, right in zip(target, vector)) for document, vector in index.items()}
