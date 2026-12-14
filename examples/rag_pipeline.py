"""Minimal keyless Haystack pipeline indexing all 78 Rider-Waite-Smith tarot cards
and retrieving cards relevant to a natural-language question via BM25.
"""

from haystack import Pipeline
from haystack.components.retrievers.in_memory import InMemoryBM25Retriever
from haystack.components.writers import DocumentWriter
from haystack.document_stores.in_memory import InMemoryDocumentStore

from taros_tarot_haystack import TarosTarotDeckLoader


def main() -> None:
    store = InMemoryDocumentStore()

    indexing = Pipeline()
    indexing.add_component("loader", TarosTarotDeckLoader())
    indexing.add_component("writer", DocumentWriter(document_store=store))
    indexing.connect("loader.documents", "writer.documents")
    indexing.run({})

    query_pipe = Pipeline()
    query_pipe.add_component("retriever", InMemoryBM25Retriever(document_store=store, top_k=3))
    result = query_pipe.run({"retriever": {"query": "new beginnings leap of faith trust"}})

    print(f"Indexed {store.count_documents()} cards. Top 3 matches:")
    for doc in result["retriever"]["documents"]:
        print(f"  - {doc.meta['name']} ({doc.meta['source_url']})")


if __name__ == "__main__":
    main()
