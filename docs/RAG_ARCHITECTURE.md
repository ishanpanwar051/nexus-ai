# Nexus AI — Advanced RAG Architecture

## 1. Overview & Core Philosophy

The Nexus AI Retrieval-Augmented Generation (RAG) engine powers intelligent, context-grounded customer interactions without hallucination. In e-commerce customer support, answering shipping questions, warranty terms, or return policies incorrectly leads to customer dissatisfaction, chargebacks, and legal liability.

### Architectural Principles:
1. **Separation of Retrieval vs. Generation**: Retrieval quality is measured independently using information retrieval metrics (Precision@K, Recall@K, MRR) before response generation quality is evaluated.
2. **Hybrid Search Supremacy**: Dense vectors capture semantic intent (e.g., *"How long before my package arrives?"*), while BM25 captures precise lexical keywords (e.g., SKU codes, specific shipping carrier names, exact dollar policy thresholds). Reciprocal Rank Fusion (RRF) combines both.
3. **Strict Document Lifecycle**: Deleting or updating a document removes all associated vectors from Qdrant and chunks from Postgres immediately, ensuring outdated policies never leak into customer answers.
4. **Attribution & Grounding**: Every factual claim is backed by a verified source citation containing the document title, chunk index, and snippet.

---

## 2. Ingestion & Preprocessing Pipeline

```mermaid
flowchart TD
    DocUpload["Raw Document Upload\n(PDF, DOCX, TXT, MD, CSV, HTML)"]
    DocUpload --> HashCheck["SHA-256 Hash Calculation &\nDeduplication Check"]
    HashCheck -->|Duplicate Found| Reject["Reject / Link to Existing Version"]
    HashCheck -->|New Content| Parser["Format-Specific Parser\n(pypdf, python-docx, bs4, csv)"]
    
    Parser --> Cleaner["Text Normalization & Sanitization\n(Strip control chars, decode HTML, normalize whitespace)"]
    Cleaner --> Chunker["Semantic / Recursive Chunker\n(Chunk Size: 512 tokens, Overlap: 64 tokens)"]
    Chunker --> MetaEnrich["Metadata Enrichment\n(tenant_id, doc_id, chunk_index, heading)"]
    
    MetaEnrich --> EmbedQueue["Batch Embedding Generation\n(OpenAI text-embedding-3-small + Caching)"]
    EmbedQueue --> VectorStore[("Qdrant Vector Store\n(Payload Scoped by tenant_id)")]
    MetaEnrich --> RelationalStore[("PostgreSQL\n(document_chunks table)")]
    MetaEnrich --> BM25Index[("BM25 Inverted Index\n(Tenant Partitioned)")]
```

---

## 3. Hybrid Retrieval & Reranking Architecture

```mermaid
flowchart TD
    UserQuery["Customer Query"] --> QueryRewrite["Query Rewriter & Expander\n(Resolves conversational pronouns & context)"]
    
    QueryRewrite --> DenseRetrieval["Dense Vector Search\n(Qdrant Cosine Similarity\nTenant Filter)"]
    QueryRewrite --> SparseRetrieval["Sparse Keyword Search\n(BM25 Inverted Index\nTenant Filter)"]
    
    DenseRetrieval --> TopDense["Top N Dense Candidates"]
    SparseRetrieval --> TopSparse["Top N Sparse Candidates"]
    
    TopDense --> RRF["Reciprocal Rank Fusion (RRF)\nscore = 1 / (60 + rank)"]
    TopSparse --> RRF
    
    RRF --> FusedCandidates["Fused Candidate List"]
    FusedCandidates --> CrossEncoder["Cross-Encoder Reranker\n(Calculates Query-Document Cross-Attention)"]
    CrossEncoder --> Compression["Context Compressor & Deduplicator\n(Removes redundant sentences)"]
    Compression --> GroundedPrompt["Grounded Context Assembly\n(<retrieved_context>...)"]
```

### Reciprocal Rank Fusion (RRF) Formulation
$$RRF(d) = \sum_{m \in M} \frac{1}{k + r_m(d)}$$
Where:
- $M$ is the set of retrieval systems (Dense Qdrant and Sparse BM25).
- $r_m(d)$ is the rank of document $d$ in system $m$.
- $k$ is a constant smoothing parameter (standard default $k = 60$).

---

## 4. Multi-Format Parsers

1. **PDF**: Extracted page by page, preserving layout headings, handling multi-column tables.
2. **DOCX**: Structured extraction preserving paragraph hierarchy, bullet points, and tables.
3. **Markdown / TXT**: Header-based splitting (`#`, `##`, `###`) to maintain semantic sections.
4. **CSV / Tabular**: Row-as-record serialization with column headers prepended to each row context.
5. **HTML**: Clean DOM extraction using BeautifulSoup, stripping scripts, styles, and navigational chrome.

---

## 5. Dual Evaluation Framework

### 1. Retrieval Metrics (Automated Evaluation)
- **Precision@K**: Proportion of top-K retrieved chunks that are semantically relevant to the golden ground-truth test queries.
- **Recall@K**: Proportion of total relevant knowledge chunks successfully retrieved in top-K.
- **Mean Reciprocal Rank (MRR)**: Evaluates the rank position of the first truly relevant chunk:
  $$MRR = \frac{1}{|Q|} \sum_{i=1}^{|Q|} \frac{1}{\text{rank}_i}$$

### 2. Generation Metrics
- **Faithfulness / Groundedness**: Every factual statement generated must be entailed by the retrieved context chunks.
- **Answer Relevance**: Measures whether the generated answer directly addresses the customer's query.
- **Hallucination Rate**: Ratio of ungrounded or fabricated statements to total statements.
