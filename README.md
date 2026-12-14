# taros-tarot-haystack

[Haystack](https://haystack.deepset.ai/) components and keyless MCP examples for the 78-card Rider-Waite-Smith tarot deck and the public [Taro's Tarot API](https://tarostarot.com/developers).

No account or API key is required.

## Components

- **`TarosTarotDeckLoader`** — Loads all 78 Rider-Waite-Smith tarot cards (22 Major Arcana + 56 Minor Arcana) locally as Haystack `Document` objects with upright/reversed keywords, meanings, suit, element, and canonical reference URLs.
- **`TarosTarotDailyCard`** — Fetches a deterministic daily card (`date="YYYY-MM-DD"`) or random draw (`mode="random"`) from `https://tarostarot.com/api/v1/daily-card` and emits a Haystack `Document` plus raw JSON dict.
- **`TarosTarotCardLookup`** — Resolves any card name, shorthand (`"3 of cups"`), or slug against a strict 78-card allowlist via `https://tarostarot.com/api/v1/cards/<slug>` (or `offline=True`).

## Installation

```bash
pip install git+https://github.com/TaroSchenker/taros-tarot-haystack.git
```

## Quick Start: Local 78-Card RAG Pipeline

```python
from haystack import Pipeline
from haystack.components.retrievers.in_memory import InMemoryBM25Retriever
from haystack.components.writers import DocumentWriter
from haystack.document_stores.in_memory import InMemoryDocumentStore
from taros_tarot_haystack import TarosTarotDeckLoader

store = InMemoryDocumentStore()
indexing = Pipeline()
indexing.add_component("loader", TarosTarotDeckLoader())
indexing.add_component("writer", DocumentWriter(document_store=store))
indexing.connect("loader.documents", "writer.documents")
indexing.run({})

retriever = InMemoryBM25Retriever(document_store=store, top_k=3)
docs = retriever.run(query="new beginnings leap of faith")["documents"]
for doc in docs:
    print(doc.meta["name"], "->", doc.meta["source_url"])
```

## Using the Hosted MCP Server via `mcp-haystack`

Taro's Tarot also runs an open, keyless Streamable HTTP MCP server (`com.tarostarot/tarot-card-reader`) at `https://tarostarot.com/api/mcp`:

```python
from haystack_integrations.tools.mcp import MCPToolset, StreamableHttpServerInfo

server = StreamableHttpServerInfo(url="https://tarostarot.com/api/mcp")
toolset = MCPToolset(
    server_info=server,
    tool_names=["draw_tarot_card", "lookup_tarot_card"],
    eager_connect=True,
)
```

Pass `toolset` directly to a Haystack `Agent` alongside your chat generator.

## Testing

```bash
python -m unittest discover -s tests -v
```

## Links & License

- Website: https://tarostarot.com/
- API & MCP Documentation: https://tarostarot.com/developers
- 78-Card Meanings Library: https://tarostarot.com/tarot-card-meanings
- License: MIT
