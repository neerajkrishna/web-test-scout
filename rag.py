"""
RAG layer: embeds scraped page data into ChromaDB and retrieves
relevant chunks for test generation prompts.
"""

import json
from dataclasses import asdict
from typing import Any

import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

COLLECTION_NAME = "web_pages"
EMBED_MODEL = "all-MiniLM-L6-v2"


def _page_to_chunks(page: dict) -> list[tuple[str, str, dict]]:
    """Returns list of (chunk_id, text, metadata) tuples for a page."""
    base_id = page["url"].replace("://", "_").replace("/", "_")
    chunks = []

    # Main content chunk
    content = (
        f"URL: {page['url']}\n"
        f"Title: {page['title']}\n"
        f"Headings: {', '.join(page['headings'])}\n"
        f"Text: {page['text_content']}"
    )
    chunks.append((f"{base_id}_content", content, {"url": page["url"], "type": "content"}))

    # Interactive elements chunk
    buttons = [b.get("text") or b.get("type", "") for b in page["buttons"]]
    inputs = [f"{i.get('type')} name={i.get('name')} placeholder={i.get('placeholder')}" for i in page["inputs"]]
    forms = [f"form action={f.get('action')} method={f.get('method')} fields={f.get('fieldCount')}" for f in page["forms"]]

    interactive = (
        f"URL: {page['url']}\n"
        f"Buttons: {', '.join(buttons)}\n"
        f"Inputs: {'; '.join(inputs)}\n"
        f"Forms: {'; '.join(forms)}"
    )
    chunks.append((f"{base_id}_interactive", interactive, {"url": page["url"], "type": "interactive"}))

    return chunks


def build_index(pages: list[dict], persist_dir: str = "./chroma_db") -> chromadb.Collection:
    client = chromadb.PersistentClient(path=persist_dir)

    # Drop and recreate to allow re-indexing
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass

    ef = SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL)
    collection = client.create_collection(COLLECTION_NAME, embedding_function=ef)

    ids, texts, metas = [], [], []
    for page in pages:
        for chunk_id, text, meta in _page_to_chunks(page):
            ids.append(chunk_id)
            texts.append(text)
            metas.append(meta)

    collection.add(documents=texts, ids=ids, metadatas=metas)
    print(f"Indexed {len(ids)} chunks from {len(pages)} pages")
    return collection


def load_index(persist_dir: str = "./chroma_db") -> chromadb.Collection:
    client = chromadb.PersistentClient(path=persist_dir)
    ef = SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL)
    return client.get_collection(COLLECTION_NAME, embedding_function=ef)


def retrieve(collection: chromadb.Collection, query: str, n_results: int = 5) -> list[str]:
    results = collection.query(query_texts=[query], n_results=n_results)
    return results["documents"][0] if results["documents"] else []


def build_context(collection: chromadb.Collection, queries: list[str], n_per_query: int = 3) -> str:
    seen: set[str] = set()
    chunks: list[str] = []
    for q in queries:
        for doc in retrieve(collection, q, n_results=n_per_query):
            if doc not in seen:
                seen.add(doc)
                chunks.append(doc)
    return "\n\n---\n\n".join(chunks)
