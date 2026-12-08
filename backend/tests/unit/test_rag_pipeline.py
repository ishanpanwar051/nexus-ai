import pytest
from app.services.rag.chunking import SemanticChunker
from app.services.rag.compression import context_compressor
from app.services.rag.parsers import DocumentParser
from app.services.rag.reranker import reranker


def test_markdown_and_txt_cleaning():
    raw_md = "# Shipping Policy\n\n\n\nAll orders ship within 24 hours.\t\tFree shipping over $50."
    parsed = DocumentParser.clean_text(raw_md)
    assert "\t" not in parsed
    assert "\n\n\n" not in parsed
    assert "Free shipping over $50." in parsed


def test_html_parsing():
    html_bytes = b"<html><head><script>alert(1)</script></head><body><h1>Return Policy</h1><p>30-day returns accepted.</p></body></html>"
    parsed = DocumentParser.parse(html_bytes, "html")
    assert "alert" not in parsed
    assert "Return Policy" in parsed
    assert "30-day returns accepted." in parsed


def test_csv_parsing():
    csv_bytes = b"SKU,Name,Price\nSKU-100,Silk Shirt,$89.00\nSKU-200,Linen Pants,$65.00"
    parsed = DocumentParser.parse(csv_bytes, "csv")
    assert "SKU: SKU-100" in parsed
    assert "Name: Silk Shirt" in parsed
    assert "Price: $89.00" in parsed


def test_semantic_chunker():
    chunker = SemanticChunker(chunk_size_tokens=50, chunk_overlap_tokens=10)
    sample_text = (
        "# General Warranty\n\n"
        "We offer a comprehensive 2-year warranty on all electronic components. "
        "Normal wear and tear is not covered under this warranty.\n\n"
        "## Claim Process\n\n"
        "To initiate a claim, please contact support@store.com with your original receipt and order number. "
        "Our team will review your submission within 2 business days."
    )
    chunks = chunker.chunk_document(sample_text, document_title="Warranty Policy")
    assert len(chunks) >= 2
    assert chunks[0].metadata["document_title"] == "Warranty Policy"
    assert chunks[0].token_count > 0


def test_context_compressor():
    sample_chunks = [
        {
            "document_title": "Shipping Guide",
            "chunk_index": 0,
            "content": "Standard delivery takes 3 to 5 business days. Express takes 1 to 2 days.",
            "metadata": {"source_url": "https://store.com/shipping"},
        }
    ]
    xml, citations = context_compressor.compress_and_format(sample_chunks)
    assert "<retrieved_context>" in xml
    assert "Standard delivery takes 3 to 5 business days." in xml
    assert len(citations) == 1
    assert citations[0]["document_title"] == "Shipping Guide"


def test_reranker_scoring():
    query = "How long does standard delivery take?"
    candidates = [
        {
            "document_title": "Return Policy",
            "content": "Returns must be made within 30 days of purchase.",
            "score": 0.6,
        },
        {
            "document_title": "Shipping Policy",
            "content": "Standard delivery takes 3 to 5 business days across the United States.",
            "score": 0.5,
        },
    ]
    reranked = reranker.rerank(query, candidates, top_k=2)
    assert len(reranked) == 2
    # The shipping chunk should be ranked first because of high semantic keyword overlap
    assert reranked[0]["document_title"] == "Shipping Policy"
    assert reranked[0]["score"] > reranked[1]["score"]


@pytest.mark.asyncio
async def test_gemini_embedding_provider_selection(monkeypatch):
    from app.core.config import settings
    from app.services.rag.embeddings import embedding_service

    monkeypatch.setattr(settings, "USE_MOCK_LLM", False)
    monkeypatch.setattr(settings, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "AIza-test-embed-key")

    async def fake_gemini_embed(texts):
        return [[0.1] * settings.EMBEDDING_DIMENSION for _ in texts]

    monkeypatch.setattr(embedding_service, "_call_gemini_embeddings", fake_gemini_embed)
    vecs = await embedding_service.get_embeddings(["unique gemini test sentence 9981"])
    assert len(vecs) == 1
    assert len(vecs[0]) == settings.EMBEDDING_DIMENSION
    assert vecs[0][0] == 0.1
