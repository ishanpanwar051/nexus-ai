# Nexus AI — Database Schema Specification

## 1. Overview

Nexus AI employs **PostgreSQL 16** as its primary ACID-compliant relational store and **Qdrant** as its specialized vector similarity engine.

Every multi-tenant relational table strictly enforces tenant isolation via:
1. Mandatory `tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE`.
2. Composite indexes on `(tenant_id, id)` and tenant-filtered lookup columns.
3. PostgreSQL Row-Level Security (RLS) enforcement.

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    TENANTS ||--o{ USERS : "employs"
    TENANTS ||--o{ SHOPIFY_STORES : "owns"
    TENANTS ||--o{ KNOWLEDGE_DOCUMENTS : "manages"
    TENANTS ||--o{ CONVERSATIONS : "hosts"
    TENANTS ||--o{ SUPPORT_TICKETS : "tracks"
    TENANTS ||--o{ AUDIT_LOGS : "generates"
    TENANTS ||--o{ SECURITY_EVENTS : "records"

    USERS ||--o{ REFRESH_TOKENS : "issues"
    USERS ||--o{ SUPPORT_TICKETS : "assigned_to"
    USERS ||--o{ AUDIT_LOGS : "triggers"

    KNOWLEDGE_DOCUMENTS ||--o{ DOCUMENT_CHUNKS : "contains"
    CONVERSATIONS ||--o{ MESSAGES : "contains"
    CONVERSATIONS ||--o{ SUPPORT_TICKETS : "escalates_to"

    TENANTS {
        UUID id PK
        VARCHAR name
        VARCHAR slug UK
        VARCHAR primary_domain
        VARCHAR plan
        VARCHAR status
        JSONB settings
        TIMESTAMP created_at
        TIMESTAMP updated_at
    }

    USERS {
        UUID id PK
        UUID tenant_id FK "nullable for platform_admin"
        VARCHAR email UK
        VARCHAR hashed_password
        VARCHAR full_name
        VARCHAR role "platform_admin, store_owner, support_agent, customer"
        BOOLEAN is_active
        BOOLEAN is_verified
        TIMESTAMP created_at
        TIMESTAMP updated_at
    }

    REFRESH_TOKENS {
        UUID id PK
        UUID user_id FK
        UUID tenant_id FK
        VARCHAR token_hash UK
        TIMESTAMP expires_at
        BOOLEAN revoked
        VARCHAR replaced_by
        TIMESTAMP created_at
    }

    SHOPIFY_STORES {
        UUID id PK
        UUID tenant_id FK UK
        VARCHAR shop_domain UK
        BYTEA access_token_enc
        VARCHAR scopes
        BYTEA webhook_secret_enc
        BOOLEAN is_active
        TIMESTAMP installed_at
        TIMESTAMP updated_at
    }

    KNOWLEDGE_DOCUMENTS {
        UUID id PK
        UUID tenant_id FK
        VARCHAR title
        VARCHAR file_name
        VARCHAR file_type
        INTEGER file_size_bytes
        VARCHAR content_hash
        INTEGER version
        VARCHAR status "PENDING, INDEXING, ACTIVE, FAILED, ARCHIVED"
        INTEGER chunk_count
        JSONB metadata_json
        TIMESTAMP created_at
        TIMESTAMP updated_at
    }

    DOCUMENT_CHUNKS {
        UUID id PK
        UUID tenant_id FK
        UUID document_id FK
        INTEGER chunk_index
        TEXT content
        INTEGER token_count
        VARCHAR embedding_id
        JSONB metadata_json
        TIMESTAMP created_at
    }

    CONVERSATIONS {
        UUID id PK
        UUID tenant_id FK
        UUID customer_id FK "nullable"
        VARCHAR customer_email
        VARCHAR status "ACTIVE, RESOLVED, ESCALATED"
        VARCHAR channel "widget, email, admin"
        TEXT summary
        INTEGER csat_rating "1-5"
        TIMESTAMP created_at
        TIMESTAMP updated_at
    }

    MESSAGES {
        UUID id PK
        UUID tenant_id FK
        UUID conversation_id FK
        VARCHAR role "customer, assistant, system, agent"
        TEXT content
        JSONB citations_json
        JSONB metadata_json
        INTEGER latency_ms
        TIMESTAMP created_at
    }

    SUPPORT_TICKETS {
        UUID id PK
        UUID tenant_id FK
        UUID conversation_id FK
        VARCHAR customer_email
        VARCHAR subject
        TEXT description
        VARCHAR priority "LOW, MEDIUM, HIGH, URGENT"
        VARCHAR status "OPEN, IN_PROGRESS, RESOLVED, CLOSED"
        UUID assigned_to_user_id FK
        VARCHAR escalation_reason
        TEXT agent_notes
        TIMESTAMP created_at
        TIMESTAMP updated_at
    }

    AUDIT_LOGS {
        UUID id PK
        UUID tenant_id FK "nullable for global events"
        UUID user_id FK "nullable"
        VARCHAR action
        VARCHAR resource_type
        VARCHAR resource_id
        VARCHAR ip_address
        VARCHAR user_agent
        JSONB details_json
        TIMESTAMP created_at
    }

    SECURITY_EVENTS {
        UUID id PK
        UUID tenant_id FK "nullable"
        VARCHAR event_type "PROMPT_INJECTION, JAILBREAK, RATE_LIMIT, BOLA_ATTEMPT"
        VARCHAR severity "LOW, MEDIUM, HIGH, CRITICAL"
        TEXT raw_payload_snippet
        VARCHAR ip_address
        VARCHAR mitigation_taken
        TIMESTAMP created_at
    }
```

---

## 3. Row-Level Security (RLS) Architecture

To guarantee defense-in-depth against software bugs or accidental un-scoped queries:

```sql
-- Enable RLS on all tenant-owned tables
ALTER TABLE knowledge_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE document_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE support_tickets ENABLE ROW LEVEL SECURITY;
ALTER TABLE shopify_stores ENABLE ROW LEVEL SECURITY;

-- Tenant Isolation Policy Example
CREATE POLICY tenant_isolation_policy ON conversations
    FOR ALL
    USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);
```

---

## 4. Vector Database Schema (Qdrant)

Nexus AI utilizes Qdrant collections partitioned logically using payload-based tenancy:

### Collection: `nexus_knowledge_vectors`
- **Vector Parameters**: Size: 1536 (OpenAI `text-embedding-3-small`) or 384 (FastEmbed `all-MiniLM-L6-v2`), Distance: `Cosine`.
- **Payload Schema**:
  ```json
  {
    "id": "uuid-chunk-id",
    "tenant_id": "uuid-tenant-id",
    "document_id": "uuid-doc-id",
    "chunk_index": 0,
    "title": "Shipping and Delivery Policy 2026",
    "file_type": "pdf",
    "source_url": "https://store.example.com/policies/shipping",
    "content": "Standard domestic delivery takes 3 to 5 business days...",
    "created_at": "2026-11-14T19:00:00Z"
  }
  ```
- **Payload Indexes**:
  - `tenant_id`: Keyword index (Mandatory filter on every search).
  - `document_id`: Keyword index (Enables atomic deletion of all vectors for replaced/deleted documents).
