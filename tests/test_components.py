import unittest

from haystack import Pipeline
from haystack.components.retrievers.in_memory import InMemoryBM25Retriever
from haystack.components.writers import DocumentWriter
from haystack.document_stores.in_memory import InMemoryDocumentStore

from taros_tarot_haystack import (
    TarosTarotCardLookup,
    TarosTarotDailyCard,
    TarosTarotDeckLoader,
)
from taros_tarot_haystack.components import normalize_card_slug


class TestTarosTarotHaystack(unittest.TestCase):
    def test_loader_returns_78_documents(self) -> None:
        loader = TarosTarotDeckLoader()
        out = loader.run()
        self.assertEqual(len(out["documents"]), 78)
        self.assertEqual(len(TarosTarotDeckLoader(arcana="major").run()["documents"]), 22)
        self.assertEqual(len(TarosTarotDeckLoader(suit="cups").run()["documents"]), 14)

    def test_slug_allowlist_and_traversal_rejection(self) -> None:
        self.assertEqual(normalize_card_slug("The Fool"), "the-fool")
        self.assertEqual(normalize_card_slug("3 of cups"), "three-of-cups")
        self.assertIsNone(normalize_card_slug("../etc/passwd"))
        self.assertIsNone(normalize_card_slug("not-a-card"))
        with self.assertRaises(ValueError):
            TarosTarotCardLookup(offline=True).run("../etc/passwd")

    def test_offline_lookup(self) -> None:
        res = TarosTarotCardLookup(offline=True).run("Queen of Pentacles")
        self.assertEqual(res["document"].meta["slug"], "queen-of-pentacles")
        self.assertIn("Queen of Pentacles", res["document"].content)

    def test_daily_card_date_validation(self) -> None:
        with self.assertRaises(ValueError):
            TarosTarotDailyCard().run(date="not-a-date")

    def test_haystack_rag_pipeline_end_to_end(self) -> None:
        store = InMemoryDocumentStore()
        pipe = Pipeline()
        pipe.add_component("loader", TarosTarotDeckLoader())
        pipe.add_component("writer", DocumentWriter(document_store=store))
        pipe.connect("loader.documents", "writer.documents")
        pipe.run({})
        self.assertEqual(store.count_documents(), 78)

        retriever = InMemoryBM25Retriever(document_store=store, top_k=3)
        hits = retriever.run(query="leap of faith new beginnings")["documents"]
        self.assertTrue(any(d.meta["slug"] == "the-fool" for d in hits))


if __name__ == "__main__":
    unittest.main()
