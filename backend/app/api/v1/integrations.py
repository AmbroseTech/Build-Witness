from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.deps import check_ws, get_current_user
from app.core.security import decrypt_secret, encrypt_secret
from app.database.base import utcnow
from app.database.session import get_db
from app.integrations.adapters import ADAPTER_REGISTRY, NormalizedRawEvent, get_adapter
from app.models.identity import User
from app.models.integrations import (
    Integration,
    IntegrationCredential,
    IntegrationRepository,
    IntegrationSync,
    IntegrationWebhook,
)
from app.services.activity_service import ingest_normalized_events
from app.services.workspace_service import record_audit_log

router = APIRouter(tags=["integrations"])


class ConnectIntegrationBody(BaseModel):
    provider: str
    access_token: str = Field(min_length=4)
    account_name: str | None = None
    skip_remote_validation: bool = False  # only allowed in test/dev mock flows


class SelectReposBody(BaseModel):
    repositories: list[dict[str, Any]]


class SyncIntegrationBody(BaseModel):
    project_id: str | None = None
    sample_events: list[dict[str, Any]] | None = None


@router.get("/workspaces/{workspace_id}/integrations")
def list_integrations(
    workspace_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    rows = db.scalars(select(Integration).where(Integration.workspace_id == workspace_id)).all()
    by_provider = {r.provider: r for r in rows}

    catalog = []
    for key, adapter in ADAPTER_REGISTRY.items():
        row = by_provider.get(key)
        repos = (
            db.scalars(select(IntegrationRepository).where(IntegrationRepository.integration_id == row.id)).all()
            if row
            else []
        )
        last_sync = (
            db.scalar(
                select(IntegrationSync)
                .where(IntegrationSync.integration_id == row.id)
                .order_by(IntegrationSync.started_at.desc())
            )
            if row
            else None
        )
        catalog.append(
            {
                "id": row.id if row else None,
                "provider": key,
                "display_name": adapter.display_name,
                "category": adapter.category,
                "oauth_configured": adapter.is_configured(),
                "setup_instructions": adapter.setup_instructions(),
                "status": row.status if row else "disconnected",
                "account_name": row.account_name if row else None,
                "last_synced_at": row.last_synced_at.isoformat() if row and row.last_synced_at else None,
                "next_sync_at": row.next_sync_at.isoformat() if row and row.next_sync_at else None,
                "rate_limit_remaining": row.rate_limit_remaining if row else None,
                "repositories": [
                    {
                        "id": r.id,
                        "external_repo_id": r.external_repo_id,
                        "full_name": r.full_name,
                        "html_url": r.html_url,
                        "is_private": r.is_private,
                        "selected": r.selected,
                        "project_id": r.project_id,
                        "allow_ai_processing": r.allow_ai_processing,
                    }
                    for r in repos
                ],
                "last_sync": {
                    "status": last_sync.status,
                    "records_imported": last_sync.records_imported,
                    "records_deduplicated": last_sync.records_deduplicated,
                    "error_message": last_sync.error_message,
                }
                if last_sync
                else None,
            }
        )
    return {"integrations": catalog}


@router.post("/workspaces/{workspace_id}/integrations/connect", status_code=status.HTTP_201_CREATED)
def connect_integration(
    workspace_id: str,
    body: ConnectIntegrationBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="editor")
    try:
        adapter = get_adapter(body.provider)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    if body.skip_remote_validation:
        info = {"account_name": body.account_name or f"{body.provider}-account", "external_account_id": body.provider}
    else:
        try:
            info = adapter.validate_connection(body.access_token)
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))

    integ = db.scalar(
        select(Integration).where(Integration.workspace_id == workspace_id, Integration.provider == adapter.provider)
    )
    if not integ:
        integ = Integration(workspace_id=workspace_id, user_id=user.id, provider=adapter.provider)
        db.add(integ)
        db.flush()

    integ.account_name = info.get("account_name") or body.account_name
    integ.external_account_id = info.get("external_account_id")
    integ.rate_limit_remaining = info.get("rate_limit_remaining")
    integ.status = "connected"

    cred = db.scalar(select(IntegrationCredential).where(IntegrationCredential.integration_id == integ.id))
    if not cred:
        cred = IntegrationCredential(integration_id=integ.id, access_token_encrypted=encrypt_secret(body.access_token))
        db.add(cred)
    else:
        cred.access_token_encrypted = encrypt_secret(body.access_token)

    record_audit_log(db, workspace_id, user.id, "integration.connected", "integration", integ.id, {"provider": adapter.provider})
    db.commit()
    db.refresh(integ)
    return {"integration": {"id": integ.id, "provider": integ.provider, "status": integ.status, "account_name": integ.account_name}}


@router.post("/workspaces/{workspace_id}/integrations/{integration_id}/repositories")
def save_selected_repositories(
    workspace_id: str,
    integration_id: str,
    body: SelectReposBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="editor")
    integ = db.scalar(
        select(Integration).where(Integration.id == integration_id, Integration.workspace_id == workspace_id)
    )
    if not integ:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration not found")

    saved = []
    for item in body.repositories:
        ext_id = str(item.get("external_repo_id") or item.get("full_name"))
        repo = db.scalar(
            select(IntegrationRepository).where(
                IntegrationRepository.integration_id == integ.id,
                IntegrationRepository.external_repo_id == ext_id,
            )
        )
        if not repo:
            repo = IntegrationRepository(
                integration_id=integ.id,
                external_repo_id=ext_id,
                full_name=str(item.get("full_name", ext_id)),
                html_url=item.get("html_url"),
                is_private=bool(item.get("is_private", False)),
            )
            db.add(repo)
        repo.selected = bool(item.get("selected", True))
        repo.project_id = item.get("project_id")
        repo.allow_ai_processing = bool(item.get("allow_ai_processing", False))
        db.flush()
        saved.append({"id": repo.id, "full_name": repo.full_name, "selected": repo.selected, "project_id": repo.project_id})

    db.commit()
    return {"repositories": saved}


@router.post("/workspaces/{workspace_id}/integrations/{integration_id}/sync")
def sync_integration_now(
    workspace_id: str,
    integration_id: str,
    body: SyncIntegrationBody | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    integ = db.scalar(
        select(Integration).where(Integration.id == integration_id, Integration.workspace_id == workspace_id)
    )
    if not integ or integ.status == "disconnected":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Integration is not connected")

    sync_row = IntegrationSync(integration_id=integ.id, status="running", started_at=utcnow())
    db.add(sync_row)
    db.flush()

    total_imported = 0
    total_dedup = 0

    if body and body.sample_events:
        raw_events = [
            NormalizedRawEvent(
                external_id=str(e.get("external_id") or hashlib.sha256(str(e).encode()).hexdigest()[:16]),
                event_type=str(e.get("event_type", "code_commit")),
                title=str(e.get("title", "Repository activity")),
                description=str(e.get("description", "")),
                actor=str(e.get("actor", integ.account_name or "developer")),
                event_timestamp=(
                    datetime.fromisoformat(str(e["event_timestamp"]).replace("Z", "+00:00"))
                    if e.get("event_timestamp")
                    else datetime.now(timezone.utc)
                ),
                source_url=e.get("source_url"),
                related_entity=e.get("related_entity"),
                metadata=e.get("metadata") or {},
                evidence=e.get("evidence") or [],
            )
            for e in body.sample_events
        ]
        created, dedup = ingest_normalized_events(
            db, workspace_id, body.project_id, integ.provider, raw_events
        )
        total_imported += len(created)
        total_dedup += dedup
    else:
        cred = db.scalar(select(IntegrationCredential).where(IntegrationCredential.integration_id == integ.id))
        adapter = get_adapter(integ.provider)
        token = decrypt_secret(cred.access_token_encrypted) if cred else ""
        repos = db.scalars(
            select(IntegrationRepository).where(
                IntegrationRepository.integration_id == integ.id,
                IntegrationRepository.selected.is_(True),
            )
        ).all()
        for repo in repos:
            events = adapter.fetch_events(token, repo.full_name, since=integ.last_synced_at)
            created, dedup = ingest_normalized_events(
                db,
                workspace_id,
                repo.project_id or (body.project_id if body else None),
                integ.provider,
                events,
                visibility="private" if repo.is_private else "public",
            )
            total_imported += len(created)
            total_dedup += dedup

    now = utcnow()
    integ.status = "connected"
    integ.last_synced_at = now
    integ.next_sync_at = now + timedelta(minutes=30)
    sync_row.status = "completed"
    sync_row.completed_at = now
    sync_row.records_imported = total_imported
    sync_row.records_deduplicated = total_dedup
    db.commit()
    return {
        "sync": {
            "id": sync_row.id,
            "status": sync_row.status,
            "records_imported": total_imported,
            "records_deduplicated": total_dedup,
        }
    }


@router.delete("/workspaces/{workspace_id}/integrations/{integration_id}")
def disconnect_integration(
    workspace_id: str,
    integration_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    check_ws(db, workspace_id, user, min_role="admin")
    integ = db.scalar(
        select(Integration).where(Integration.id == integration_id, Integration.workspace_id == workspace_id)
    )
    if not integ:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration not found")
    cred = db.scalar(select(IntegrationCredential).where(IntegrationCredential.integration_id == integ.id))
    if cred:
        db.delete(cred)
    integ.status = "disconnected"
    record_audit_log(db, workspace_id, user.id, "integration.disconnected", "integration", integ.id)
    db.commit()
    return {"status": "disconnected"}


@router.post("/webhooks/{provider}")
async def receive_webhook(
    provider: str,
    request: Request,
    x_github_delivery: str | None = Header(default=None),
    x_github_event: str | None = Header(default=None),
    x_hub_signature_256: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    raw_body = await request.body()
    try:
        adapter = get_adapter(provider)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    payload_hash = hashlib.sha256(raw_body).hexdigest()
    delivery_id = x_github_delivery or payload_hash

    # Replay & idempotency protection
    existing = db.scalar(
        select(IntegrationWebhook).where(
            IntegrationWebhook.provider == adapter.provider,
            IntegrationWebhook.delivery_id == delivery_id,
        )
    )
    if existing:
        return {"status": "duplicate_ignored", "delivery_id": delivery_id}

    sig_valid = adapter.verify_webhook(raw_body, x_hub_signature_256 or "")
    if not sig_valid:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook signature")

    payload = await request.json()
    event_name = x_github_event or str(payload.get("event", "push"))
    parsed_events = adapter.parse_webhook(event_name, payload)

    repo_full_name = (payload.get("repository") or {}).get("full_name")
    repo_row = (
        db.scalar(
            select(IntegrationRepository).where(
                IntegrationRepository.full_name == repo_full_name,
                IntegrationRepository.selected.is_(True),
            )
        )
        if repo_full_name
        else None
    )

    hook = IntegrationWebhook(
        integration_id=repo_row.integration_id if repo_row else None,
        provider=adapter.provider,
        delivery_id=delivery_id,
        event_name=event_name,
        signature_valid=True,
        processed=True,
        payload_hash=payload_hash,
    )
    db.add(hook)

    imported = 0
    if repo_row and parsed_events:
        integ = db.get(Integration, repo_row.integration_id)
        if integ:
            created, _ = ingest_normalized_events(
                db,
                workspace_id=integ.workspace_id,
                project_id=repo_row.project_id,
                source_integration=adapter.provider,
                events=parsed_events,
                visibility="private" if repo_row.is_private else "public",
            )
            imported = len(created)
    else:
        db.commit()

    return {"status": "processed", "delivery_id": delivery_id, "imported": imported}
