import pytest
from app.core.security import create_access_token, hash_password
from app.models.user import User
from app.services.approval_service import approval_service


@pytest.mark.asyncio
async def test_hitl_approval_end_to_end_and_security(
    client, db_session, tenant_a, tenant_b, token_alpha, token_beta
):
    headers_a = {"Authorization": f"Bearer {token_alpha}"}
    headers_b = {"Authorization": f"Bearer {token_beta}"}

    # 1. Start customer conversation under Tenant A
    conv_resp = await client.post(
        "/api/v1/conversations",
        json={"customer_email": "alice@example.com", "channel": "widget"},
        headers={"X-Tenant-ID": tenant_a.id},
    )
    assert conv_resp.status_code in (200, 201)
    conv_id = conv_resp.json()["data"]["id"]

    # 2. Policy Q&A should NOT create an ApprovalRequest
    faq_resp = await client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        json={"content": "Can I get a refund if an item arrives damaged?"},
        headers={"X-Tenant-ID": tenant_a.id},
    )
    assert faq_resp.status_code == 200
    assert faq_resp.json()["data"]["metadata"]["approval_required"] is False

    # 3. Unverified refund request on Order #1002 without matching email/phone MUST NOT create approval
    unverified_resp = await client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        json={
            "content": "Please refund my order #1002",
            "customer_email": "intruder@evil.com",
        },
        headers={"X-Tenant-ID": tenant_a.id},
    )
    assert unverified_resp.status_code == 200
    assert unverified_resp.json()["data"]["metadata"]["approval_required"] is False

    # 4. Verified refund request on Order #1001 creates PENDING ApprovalRequest (no auto-refund)
    refund_resp = await client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        json={
            "content": "Please refund my order #1001, my email is alice@example.com",
            "customer_email": "alice@example.com",
        },
        headers={"X-Tenant-ID": tenant_a.id},
    )
    assert refund_resp.status_code == 200
    refund_data = refund_resp.json()["data"]
    assert refund_data["metadata"]["approval_required"] is True
    approval_id = refund_data["metadata"]["approval_request_id"]
    assert approval_id is not None
    assert "PENDING" in refund_data["content"]

    # 5. Tenant B MUST NOT see or approve Tenant A's approval request
    cross_get = await client.get(f"/api/v1/approvals/{approval_id}", headers=headers_b)
    assert cross_get.status_code == 404

    cross_approve = await client.post(
        f"/api/v1/approvals/{approval_id}/approve",
        json={"execution_note": "Cross-tenant attempt"},
        headers=headers_b,
    )
    assert cross_approve.status_code in (403, 404)

    # 6. Support agent role without owner privilege MUST NOT be allowed to approve
    agent_user = User(
        tenant_id=tenant_a.id,
        email="support@alpha.com",
        hashed_password=hash_password("Password123!"),
        full_name="Support Agent",
        role="support_agent",
        is_active=True,
        is_verified=True,
    )
    db_session.add(agent_user)
    await db_session.commit()
    await db_session.refresh(agent_user)
    agent_token = create_access_token(
        subject=agent_user.id, tenant_id=tenant_a.id, role="support_agent"
    )
    agent_approve = await client.post(
        f"/api/v1/approvals/{approval_id}/approve",
        json={"execution_note": "Unauthorized agent attempt"},
        headers={"Authorization": f"Bearer {agent_token}"},
    )
    assert agent_approve.status_code == 403

    # 7. Store owner approves & executes cleanly
    owner_approve = await client.post(
        f"/api/v1/approvals/{approval_id}/approve",
        json={"execution_note": "Verified return condition"},
        headers=headers_a,
    )
    assert owner_approve.status_code == 200
    approved_obj = owner_approve.json()["data"]
    assert approved_obj["status"] == "EXECUTED"
    assert approved_obj["execution_result"]["order_number"] == "1001"
    assert len(approved_obj["audit_trail"]) == 3  # CREATED, APPROVED, EXECUTED

    # 8. Idempotency guard: duplicate approval attempt MUST fail with 409 Conflict
    dup_approve = await client.post(
        f"/api/v1/approvals/{approval_id}/approve",
        json={"execution_note": "Duplicate click"},
        headers=headers_a,
    )
    assert dup_approve.status_code == 409


@pytest.mark.asyncio
async def test_hitl_rejection_and_idempotent_creation(
    client, db_session, tenant_a, token_alpha
):
    headers_a = {"Authorization": f"Bearer {token_alpha}"}

    # Manual idempotent creation
    payload = {
        "requested_action": "CANCEL_ORDER",
        "order_number": "1002",
        "customer_email": "bob@example.com",
        "amount": "249.00",
        "reason": "Customer asked to cancel",
        "idempotency_key": "cancel-order-1002-once",
    }
    r1 = await client.post("/api/v1/approvals", json=payload, headers=headers_a)
    r2 = await client.post("/api/v1/approvals", json=payload, headers=headers_a)
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["data"]["id"] == r2.json()["data"]["id"]
    req_id = r1.json()["data"]["id"]

    # Reject with explicit reason
    rej = await client.post(
        f"/api/v1/approvals/{req_id}/reject",
        json={"rejection_reason": "Order has already shipped via carrier."},
        headers=headers_a,
    )
    assert rej.status_code == 200
    assert rej.json()["data"]["status"] == "REJECTED"
    assert "already shipped" in rej.json()["data"]["rejection_reason"]

    # Approving after rejection MUST fail with 409
    late_approve = await client.post(
        f"/api/v1/approvals/{req_id}/approve",
        json={},
        headers=headers_a,
    )
    assert late_approve.status_code == 409

    # Backend defense-in-depth check on service layer directly
    items, total = await approval_service.list_approvals(tenant_a.id, "REJECTED", 1, 10, db_session)
    assert total >= 1
    assert any(i.id == req_id for i in items)
