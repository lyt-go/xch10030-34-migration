"""标识迁移接口：两个同号旧库、三条旧引用、迁移回执、合并消歧、
旧版页同期受理、数据库切换与模拟回滚、病害评估回执闸门。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.migration import migration_service

router = APIRouter(prefix="/api/migration", tags=["存量标识迁移"])


class ResolvePayload(BaseModel):
    ref_id: str
    canonical_artifact_id: int
    operator: str = "管理员 沈知衡"
    note: str | None = None


class DisambiguatePayload(BaseModel):
    ref_id: str
    reason: str = ""
    operator: str = "管理员 沈知衡"


class LegacyIntakePayload(BaseModel):
    source_id: str | None = None
    raw_code: str
    raw_name: str
    disease_type: str
    disease_level: str = "中度"
    disease_part: str | None = None
    cause: str | None = None
    assessor: str
    reported_at: str | None = None
    note: str | None = None
    submitter: str | None = None


class SwitchPayload(BaseModel):
    operator: str = "管理员 沈知衡"
    note: str | None = None


class RollbackPayload(BaseModel):
    operator: str = "管理员 沈知衡"
    reason: str = "演练回滚：切换后回退旧标识路由，核验在途病害与旧报告不丢失"


class StartPayload(BaseModel):
    operator: str | None = None


@router.get("/state")
def get_state() -> dict[str, Any]:
    return migration_service.state()


@router.get("/sources")
def get_sources() -> dict[str, Any]:
    return {"sources": migration_service.sources()}


@router.get("/refs")
def list_refs() -> dict[str, Any]:
    refs = migration_service.refs()
    return {"items": refs, "total": len(refs)}


@router.get("/mappings")
def list_mappings() -> dict[str, Any]:
    return {"items": migration_service.mappings(), "total": len(migration_service.mappings())}


@router.get("/receipt")
def get_receipt(id: str | None = None) -> dict[str, Any]:
    receipts = migration_service.receipts()
    receipt = next((r for r in receipts if r["receipt_id"] == id), None) if id else (receipts[-1] if receipts else None)
    if id and receipt is None:
        raise HTTPException(status_code=404, detail=f"迁移回执 {id} 不存在")
    return {"receipt": receipt, "receipts": receipts}


@router.get("/worklist")
def damage_worklist() -> dict[str, Any]:
    """病害评估办理页「待核列表」：每条引用带最新回执结论与可否开始评估。"""
    return migration_service.worklist()


@router.get("/reports/{ref_id}")
def report_detail(ref_id: str) -> dict[str, Any]:
    detail = migration_service.report_detail(ref_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"旧病害引用 {ref_id} 不存在")
    return detail


@router.get("/current-artifacts")
def current_artifacts() -> dict[str, Any]:
    items = migration_service.canonical_artifacts()
    return {"items": items, "total": len(items)}


@router.get("/audit")
def audit_log() -> dict[str, Any]:
    return {"items": migration_service.audit_log()}


@router.get("/snapshots")
def snapshots() -> dict[str, Any]:
    return {"items": migration_service.snapshots()}


@router.post("/merge/resolve")
def merge_resolve(payload: ResolvePayload) -> dict[str, Any]:
    result = migration_service.resolve_merge(
        ref_id=payload.ref_id,
        canonical_artifact_id=payload.canonical_artifact_id,
        operator=payload.operator,
        note=payload.note,
    )
    if not result.get("ok"):
        return result
    return result


@router.post("/merge/disambiguate")
def merge_disambiguate(payload: DisambiguatePayload) -> dict[str, Any]:
    result = migration_service.mark_disambiguation(
        ref_id=payload.ref_id, reason=payload.reason, operator=payload.operator
    )
    return result


@router.post("/legacy-intake")
def legacy_intake(payload: LegacyIntakePayload) -> dict[str, Any]:
    result = migration_service.legacy_intake(payload.model_dump())
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("message", "旧版病害请求受理失败"))
    return result


@router.post("/switch")
def switch_database(payload: SwitchPayload) -> dict[str, Any]:
    return migration_service.switch_database(operator=payload.operator, note=payload.note)


@router.post("/rollback")
def rollback_database(payload: RollbackPayload) -> dict[str, Any]:
    return migration_service.rollback(operator=payload.operator, reason=payload.reason)


@router.post("/refs/{ref_id}/start-assessment")
def start_ref_assessment(ref_id: str, payload: StartPayload | None = None) -> dict[str, Any]:
    operator = payload.operator if payload else None
    return migration_service.start_assessment(ref_id, operator)


@router.post("/reset")
def reset_scenario() -> dict[str, Any]:
    return migration_service.reset_scenario()
