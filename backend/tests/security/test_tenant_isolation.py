import pytest
from httpx import AsyncClient
from app.models.tenant import Tenant


@pytest.mark.asyncio
async def test_tenant_settings_isolation(
    client: AsyncClient,
    tenant_a: Tenant,
    tenant_b: Tenant,
    token_alpha: str,
    token_beta: str,
):
    # Store Owner A accesses current store
    res_a = await client.get(
        "/api/v1/tenants/current",
        headers={"Authorization": f"Bearer {token_alpha}"},
    )
    assert res_a.status_code == 200
    data_a = res_a.json()["data"]
    assert data_a["id"] == tenant_a.id
    assert data_a["slug"] == tenant_a.slug

    # Store Owner B accesses current store
    res_b = await client.get(
        "/api/v1/tenants/current",
        headers={"Authorization": f"Bearer {token_beta}"},
    )
    assert res_b.status_code == 200
    data_b = res_b.json()["data"]
    assert data_b["id"] == tenant_b.id
    assert data_b["slug"] == tenant_b.slug



@pytest.mark.asyncio
async def test_cross_tenant_header_spoofing_prevented(
    client: AsyncClient,
    tenant_a: Tenant,
    tenant_b: Tenant,
    token_alpha: str,
):
    # Store Owner A tries to spoof X-Tenant-ID to access Store B's data
    res = await client.get(
        "/api/v1/tenants/current",
        headers={
            "Authorization": f"Bearer {token_alpha}",
            "X-Tenant-ID": tenant_b.id,  # Malicious header spoof
        },
    )
    # Must be strictly rejected with 403 Forbidden
    assert res.status_code == 403
    assert "Cannot access tenant resources outside assigned tenant" in res.json()["message"]


@pytest.mark.asyncio
async def test_unauthenticated_access_rejected(client: AsyncClient):
    res = await client.get("/api/v1/tenants/current")
    assert res.status_code == 401

    scan_res = await client.post("/api/v1/security/scan", json={"text": "hello"})
    assert scan_res.status_code == 401


@pytest.mark.asyncio
async def test_security_events_null_tenant_isolation_and_resource_ownership(
    client: AsyncClient,
    db_session,
    tenant_a: Tenant,
    tenant_b: Tenant,
    token_alpha: str,
    token_beta: str,
):
    from app.models.audit import SecurityEvent
    from app.models.knowledge import KnowledgeDocument

    # Seed one unscoped/global security event + one Tenant A event
    db_session.add(
        SecurityEvent(
            tenant_id=None,
            event_type="GLOBAL_SYSTEM_PROBE",
            severity="HIGH",
            raw_payload_snippet="Global threat probe",
            mitigation_taken="BLOCKED",
        )
    )
    db_session.add(
        SecurityEvent(
            tenant_id=tenant_a.id,
            event_type="PROMPT_INJECTION",
            severity="HIGH",
            raw_payload_snippet="Tenant A probe",
            mitigation_taken="BLOCKED",
        )
    )
    doc_a = KnowledgeDocument(
        tenant_id=tenant_a.id,
        title="Alpha Confidential Policy",
        file_name="alpha_policy.txt",
        file_type="txt",
        file_size_bytes=120,
        content_hash="hash_alpha_123",
        status="INDEXED",
    )
    db_session.add(doc_a)
    await db_session.commit()
    await db_session.refresh(doc_a)

    # Tenant B store_owner MUST NOT see either Tenant A events OR unscoped (tenant_id=None) events
    sec_b = await client.get(
        "/api/v1/security/events",
        headers={"Authorization": f"Bearer {token_beta}"},
    )
    assert sec_b.status_code == 200
    event_types_b = {e["event_type"] for e in sec_b.json()["data"]}
    assert "GLOBAL_SYSTEM_PROBE" not in event_types_b
    assert "PROMPT_INJECTION" not in event_types_b

    # Tenant A store_owner sees ONLY Tenant A event, NOT unscoped global event
    sec_a = await client.get(
        "/api/v1/security/events",
        headers={"Authorization": f"Bearer {token_alpha}"},
    )
    assert sec_a.status_code == 200
    event_types_a = {e["event_type"] for e in sec_a.json()["data"]}
    assert "PROMPT_INJECTION" in event_types_a
    assert "GLOBAL_SYSTEM_PROBE" not in event_types_a

    # Tenant B MUST NOT delete or access Tenant A knowledge doc or conversations
    del_doc = await client.delete(
        f"/api/v1/knowledge/documents/{doc_a.id}",
        headers={"Authorization": f"Bearer {token_beta}"},
    )
    assert del_doc.status_code == 404

    conv_a = await client.post(
        "/api/v1/conversations",
        json={"customer_email": "alice@example.com"},
        headers={"X-Tenant-ID": tenant_a.id},
    )
    conv_a_id = conv_a.json()["data"]["id"]
    cross_conv = await client.get(
        f"/api/v1/conversations/{conv_a_id}",
        headers={"X-Tenant-ID": tenant_b.id},
    )
    assert cross_conv.status_code == 404

