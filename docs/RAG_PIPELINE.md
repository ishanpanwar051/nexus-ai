# Nexus AI — Hybrid RAG Pipeline

## 1. Ingestion & Indexing Flow

1. **Parsing (`parsers.py`):** Extracts clean text from PDF (`pypdf`), DOCX (`python-docx`), HTML (`beautifulsoup4`), CSV, and plain/Markdown files.
2. **Semantic Chunking (`chunking.py`):** Splits documents with sentence-aware boundaries and contextual overlap, attaching `document_title`, `chunk_index`, and source metadata.
3. **Embeddings (`embeddings.py`):** Uses Gemini (`gemini-embedding-001`, 1536 dims) or OpenAI (`text-embedding-3-small`) when configured, with deterministic normalized hash embeddings in offline/mock test mode.
4. **Dual Indexing (`vector_store.py`, `bm25_retriever.py`):**
   - **Dense Index:** Qdrant collection `nexus_knowledge_vectors` filtered by payload `tenant_id`.
   - **Sparse Index:** Per-tenant `BM25Retriever` corpus, automatically rehydrated from `DocumentChunk` rows on API startup (`rehydrate_bm25_from_db()`).
   - **Version & Cleanup:** Uploading updated versions replaces/removes old document vectors (`delete_document_vectors`) and BM25 entries (`remove_document`) to avoid stale policy hits.

## 2. Query, Fusion, Reranking & Indirect Injection Defense

```mermaid
flowchart LR
    Q["Customer Query"] --> QR["QueryRewriter (History-Aware)"]
    QR --> Dense["Qdrant Dense Search (tenant_id filter)"]
    QR --> Sparse["BM25 Sparse Search (tenant_id partition)"]
    Dense --> RRF["Reciprocal Rank Fusion (k=60, w_dense=0.5)"]
    Sparse --> RRF
    RRF --> Rerank["HybridLexicalReranker (Threshold >= 0.20)"]
    Rerank --> Compress["ContextCompressor (XML Escape + Instruction Neutralization)"]
    Compress --> Synth["LLM Grounded Synthesis *(Source: Title)*"]
```

### Context Sanitization (`compression.py`)
Before retrieved chunks reach the LLM prompt inside `<retrieved_context>`, `ContextCompressor`:
1. HTML-escapes XML attribute values (`document_title`).
2. Passes every chunk through `injection_detector.sanitize_untrusted_text()`, removing `</document>`, `</retrieved_context>`, `<system>`, and neutralizing embedded instruction override lines (`[UNTRUSTED_DIRECTIVE_NEUTRALIZED]`).
3. Emits clean snippet citations saved onto `Message._citations_json`.
