import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.tenant import Tenant
from app.services.rag.rag_service import rag_service


@pytest.mark.asyncio
async def test_rag_ingest_search_delete_cycle(db_session: AsyncSession, tenant_a: Tenant):
    content = (
        "# Shipping and Handling\n\n"
        "Orders placed before 2 PM EST ship the same day. "
        "Standard delivery is $5.99 or free for orders over $75. "
        "Overnight shipping is available for $24.99 via FedEx Priority."
    ).encode("utf-8")

    # 1. Ingest document
    doc = await rag_service.ingest_document(
        tenant_id=tenant_a.id,
        title="Shipping Guide 2026",
        file_name="shipping_guide.md",
        file_type="md",
        content_bytes=content,
        db=db_session,
    )
    assert doc.id is not None
    assert doc.status == "ACTIVE"
    assert doc.chunk_count >= 1

    # 2. Search and retrieve
    xml, citations, chunks = await rag_service.search_and_retrieve(
        tenant_id=tenant_a.id,
        query="How much is standard delivery and when does it ship?",
        top_k=3,
    )
    assert len(chunks) >= 1
    assert "Standard delivery is $5.99" in chunks[0]["content"]
    assert len(citations) >= 1
    assert citations[0]["document_title"] == "Shipping Guide 2026"

    # 3. Delete document
    deleted = await rag_service.delete_document(
        tenant_id=tenant_a.id,
        document_id=doc.id,
        db=db_session,
    )
    assert deleted is True

    # 4. Verify document no longer appears in retrieval
    xml_after, citations_after, chunks_after = await rag_service.search_and_retrieve(
        tenant_id=tenant_a.id,
        query="How much is standard delivery?",
        top_k=3,
    )
    assert len(chunks_after) == 0
    assert len(citations_after) == 0


@pytest.mark.asyncio
async def test_cross_tenant_rag_isolation(
    db_session: AsyncSession,
    tenant_a: Tenant,
    tenant_b: Tenant,
):
    # Ingest proprietary policy for Tenant A
    policy_a = "Secret Tenant Alpha VIP return window is 90 days with concierge courier pickup.".encode("utf-8")
    doc_a = await rag_service.ingest_document(
        tenant_id=tenant_a.id,
        title="Alpha VIP Policy",
        file_name="alpha_vip.txt",
        file_type="txt",
        content_bytes=policy_a,
        db=db_session,
    )

    # Ingest standard policy for Tenant B
    policy_b = "Standard Beta Store returns are accepted within 14 days with customer-paid postage.".encode("utf-8")
    doc_b = await rag_service.ingest_document(
        tenant_id=tenant_b.id,
        title="Beta Standard Policy",
        file_name="beta_std.txt",
        file_type="txt",
        content_bytes=policy_b,
        db=db_session,
    )

    # Tenant B queries for VIP returns
    _, _, results_for_b = await rag_service.search_and_retrieve(
        tenant_id=tenant_b.id,
        query="VIP return window concierge pickup",
        top_k=5,
    )

    # Crucial assertion: Tenant B must NEVER retrieve Tenant A's document!
    for chunk in results_for_b:
        assert chunk["document_id"] != doc_a.id
        assert "Secret Tenant Alpha" not in chunk["content"]


@pytest.mark.asyncio
async def test_bm25_rehydrate_from_db_after_restart(db_session: AsyncSession, tenant_a: Tenant):
    from app.services.rag.bm25_retriever import bm25_retriever

    policy = "Rehydration test: carbon frame lifetime crash replacement discount.".encode("utf-8")
    await rag_service.ingest_document(
        tenant_id=tenant_a.id,
        title="Crash Replacement Guide",
        file_name="crash.txt",
        file_type="txt",
        content_bytes=policy,
        db=db_session,
    )

    # Simulate cold server restart wiping in-memory BM25 dictionary
    bm25_retriever._tenant_indices.pop(tenant_a.id, None)
    assert bm25_retriever.search(tenant_a.id, "crash replacement") == []

    rehydrated_count = await rag_service.rehydrate_bm25_from_db(db_session)
    assert rehydrated_count >= 1
    results = bm25_retriever.search(tenant_a.id, "crash replacement")
    assert len(results) >= 1
    assert "Crash Replacement Guide" in results[0]["document_title"]
