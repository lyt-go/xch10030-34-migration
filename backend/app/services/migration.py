"""存量藏品标识迁移领域服务。

设计要点（对应验收剧情）：

- 两个同号旧库是只读来源快照，旧号「铜-007」在 SRC-JB / SRC-JN 各有一件实物，
  来源始终各自保留，不做跨单位覆盖。
- 病害引用台账（migration_refs）是只追加的事实账本：三条旧引用与切换窗口期
  同期受理的新病害都在这里；合并、切换、回滚都不删除台账记录。
- 管理员「确认同一现档」产生 mapping，并把引用置为 archived；
  来源无法锁定的引用置为 disambiguation（待馆方消歧），绝不绑定任一馆现档。
- 切换数据库生成「病害引用迁移回执」；病害评估在「开始评估」时读取回执结论：
  archived 才放行，disambiguation/pending 阻断并说明原因。
- 回滚只把标识路由切回 legacy、给回执盖 rolled_back 并留快照，
  已受理新病害与原有病害全部仍可查，不需要现场重报。
"""
from __future__ import annotations

import copy
import json
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from app.migration_seed import (
    CANONICAL_ARTIFACTS,
    INITIAL_AUDIT,
    INITIAL_REFS,
    LEGACY_SOURCES,
    INITIAL_STATE,
)
from app.store import store

KEY_SOURCES = "migration_sources"
KEY_REFS = "migration_refs"
KEY_MAPPINGS = "migration_mappings"
KEY_RECEIPTS = "migration_receipts"
KEY_AUDIT = "migration_audit"
KEY_SNAPSHOTS = "migration_snapshots"
KEY_STATE = "migration_state"

MIGRATION_KEYS = (
    KEY_SOURCES,
    KEY_REFS,
    KEY_MAPPINGS,
    KEY_RECEIPTS,
    KEY_AUDIT,
    KEY_SNAPSHOTS,
    KEY_STATE,
)

VERDICT_ARCHIVED = "archived"
VERDICT_DISAMBIGUATION = "disambiguation"
VERDICT_PENDING = "pending"


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat(timespec="seconds")


def today_compact() -> str:
    return datetime.now().strftime("%Y%m%d")


class MigrationService:
    """迁移台账与回执的读写入口；所有多键写入都在一个 BEGIN IMMEDIATE 事务里。"""

    def __init__(self) -> None:
        self._bootstrapped = False

    # ── 存储基础 ──────────────────────────────────────────────────────
    def _connect(self):
        return store.connect()

    @contextmanager
    def _tx(self) -> Iterator[Any]:
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def _kv_get(db: Any, key: str, default: Any) -> Any:
        row = db.execute("SELECT records FROM modules WHERE name=?", (key,)).fetchone()
        return json.loads(row[0]) if row else copy.deepcopy(default)

    @staticmethod
    def _kv_set(db: Any, key: str, value: Any) -> None:
        db.execute(
            "INSERT INTO modules(name, records) VALUES(?,?) "
            "ON CONFLICT(name) DO UPDATE SET records=excluded.records",
            (key, json.dumps(value, ensure_ascii=False)),
        )

    def _module_rows(self, db: Any, module: str) -> list[dict[str, Any]]:
        return self._kv_get(db, module, [])

    def _module_set(self, db: Any, module: str, rows: list[dict[str, Any]]) -> None:
        self._kv_set(db, module, rows)

    def bootstrap(self) -> None:
        """首次启动：写入迁移 KV 键并把两件统一现档幂等并入文物登记模块。"""
        if self._bootstrapped:
            return
        with self._tx() as db:
            for key, value in (
                (KEY_SOURCES, LEGACY_SOURCES),
                (KEY_REFS, INITIAL_REFS),
                (KEY_MAPPINGS, []),
                (KEY_RECEIPTS, []),
                (KEY_AUDIT, INITIAL_AUDIT),
                (KEY_SNAPSHOTS, []),
                (KEY_STATE, INITIAL_STATE),
            ):
                db.execute(
                    "INSERT OR IGNORE INTO modules(name, records) VALUES(?,?)",
                    (key, json.dumps(value, ensure_ascii=False)),
                )
            self._ensure_canonical_artifacts(db)
        self._bootstrapped = True

    def _ensure_canonical_artifacts(self, db: Any) -> list[dict[str, Any]]:
        rows = self._module_rows(db, "artifact_register")
        max_id = max((int(r.get("id", 0) or 0) for r in rows), default=0)
        added: list[dict[str, Any]] = []
        for canon in CANONICAL_ARTIFACTS:
            if any(r.get("migration_key") == canon["migration_key"] for r in rows):
                continue
            max_id += 1
            row = {"id": max_id, **copy.deepcopy(canon)}
            rows.append(row)
            added.append(row)
        if added:
            self._module_set(db, "artifact_register", rows)
        return added

    def _audit(self, db: Any, action: str, detail: str, actor: str = "系统") -> None:
        log = self._kv_get(db, KEY_AUDIT, [])
        log.append({"at": now_iso(), "actor": actor, "action": action, "detail": detail})
        self._kv_set(db, KEY_AUDIT, log[-300:])

    # ── 只读视图 ─────────────────────────────────────────────────────
    def state(self) -> dict[str, Any]:
        with closing(self._connect()) as db:
            return self._kv_get(db, KEY_STATE, INITIAL_STATE)

    def sources(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as db:
            return self._kv_get(db, KEY_SOURCES, LEGACY_SOURCES)

    def refs(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as db:
            return self._kv_get(db, KEY_REFS, INITIAL_REFS)

    def mappings(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as db:
            return self._kv_get(db, KEY_MAPPINGS, [])

    def receipts(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as db:
            return self._kv_get(db, KEY_RECEIPTS, [])

    def audit_log(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as db:
            return self._kv_get(db, KEY_AUDIT, INITIAL_AUDIT)

    def snapshots(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as db:
            return self._kv_get(db, KEY_SNAPSHOTS, [])

    def canonical_artifacts(self) -> list[dict[str, Any]]:
        rows = store.rows("artifact_register")
        return [r for r in rows if r.get("migration_managed") and r.get("migration_key")]

    def _latest_receipt(self, receipts: list[dict[str, Any]] | None = None) -> dict[str, Any] | None:
        receipts = receipts if receipts is not None else self.receipts()
        return receipts[-1] if receipts else None

    @staticmethod
    def _receipt_item_for(
        ref_id: str, receipts: list[dict[str, Any]]
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        """按最新回执优先，返回 (receipt, item)——评估页读取的是回执快照结论。"""
        for receipt in reversed(receipts):
            for item in receipt.get("items", []):
                if item.get("ref_id") == ref_id:
                    return receipt, item
        return None, None

    def worklist(self) -> dict[str, Any]:
        """病害评估办理页的「待核列表」：旧引用 + 切换窗口新增受理，附回执结论。"""
        state = self.state()
        refs = self.refs()
        receipts = self.receipts()
        receipt = self._latest_receipt(receipts)
        damage_rows = store.rows("damage_assess")
        damage_by_ref = {r.get("migration_ref_id"): r for r in damage_rows if r.get("migration_ref_id")}
        items: list[dict[str, Any]] = []
        for ref in refs:
            _, item = self._receipt_item_for(ref["ref_id"], receipts)
            damage = damage_by_ref.get(ref["ref_id"])
            items.append(
                {
                    **ref,
                    "receipt_id": (item or {}).get("receipt_id") or (receipt["receipt_id"] if receipt and item else None),
                    "receipt_phase": receipt["phase"] if receipt and item else None,
                    "receipt_verdict": item.get("resolution") if item else None,
                    "receipt_item_id": item.get("item_id") if item else None,
                    "damage_entry_id": ref.get("damage_entry_id") or (damage["id"] if damage else None),
                    "damage_status": damage.get("status") if damage else None,
                    "gate_allowed": (item.get("resolution") if item else ref.get("resolution")) == VERDICT_ARCHIVED,
                }
            )
        return {"state": state, "receipt": receipt, "items": items}

    def report_detail(self, ref_id: str) -> dict[str, Any] | None:
        ref = next((r for r in self.refs() if r["ref_id"] == ref_id), None)
        if ref is None:
            return None
        source = next((s for s in self.sources() if s["source_id"] == ref.get("source_id")), None)
        current_artifact = None
        if ref.get("canonical_artifact_id") is not None:
            current_artifact = store.find("artifact_register", int(ref["canonical_artifact_id"]))
        receipt, item = self._receipt_item_for(ref_id, self.receipts())
        return {
            "ref": ref,
            "source": source,
            "current_artifact": current_artifact,
            "receipt": receipt,
            "receipt_item": item,
        }

    # ── 场景重置（供演练脚本反复执行）──────────────────────────────────
    def reset_scenario(self) -> dict[str, Any]:
        with self._tx() as db:
            self._kv_set(db, KEY_SOURCES, copy.deepcopy(LEGACY_SOURCES))
            self._kv_set(db, KEY_REFS, copy.deepcopy(INITIAL_REFS))
            self._kv_set(db, KEY_MAPPINGS, [])
            self._kv_set(db, KEY_RECEIPTS, [])
            self._kv_set(db, KEY_AUDIT, copy.deepcopy(INITIAL_AUDIT))
            self._kv_set(db, KEY_SNAPSHOTS, [])
            self._kv_set(db, KEY_STATE, copy.deepcopy(INITIAL_STATE))
            # 清掉迁移过程中并入业务模块的镜像行，再幂等放回两件现档
            self._module_set(
                db,
                "artifact_register",
                [r for r in self._module_rows(db, "artifact_register") if not r.get("migration_managed")],
            )
            self._module_set(
                db,
                "damage_assess",
                [r for r in self._module_rows(db, "damage_assess") if not r.get("migration_managed")],
            )
            added = self._ensure_canonical_artifacts(db)
            self._audit(db, "reset", "演练场景已重置：两个同号旧库、三条旧引用与两件现档恢复初始状态。", "演练脚本")
        return {"ok": True, "added_canonical": [r["id"] for r in added], "state": self.state()}

    # ── 管理员合并：确认同一现档 ───────────────────────────────────────
    @staticmethod
    def _match_source_record(
        sources: list[dict[str, Any]],
        source_id: str | None,
        raw_code: str,
        raw_name: str,
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        for src in sources:
            if source_id and src["source_id"] != source_id:
                continue
            for rec in src["records"]:
                aliases = {rec["raw_name"], rec.get("old_alias", "")}
                if rec["raw_code"] == raw_code and raw_name in aliases:
                    return src, rec
        # 退一步：编号 + 名称在任一来源精确命中（旧称别名也已包含）
        for src in sources:
            for rec in src["records"]:
                aliases = {rec["raw_name"], rec.get("old_alias", "")}
                if rec["raw_code"] == raw_code and raw_name in aliases:
                    return src, rec
        return None, None

    @staticmethod
    def _apply_archived(
        ref: dict[str, Any], mapping: dict[str, Any], operator: str, note: str
    ) -> None:
        ref["resolution"] = VERDICT_ARCHIVED
        ref["mapping_id"] = mapping["mapping_id"]
        ref["canonical_artifact_id"] = mapping["canonical_artifact_id"]
        ref["canonical_code"] = mapping["canonical_code"]
        ref["canonical_name"] = mapping["canonical_name"]
        ref["resolved_by"] = operator
        ref["resolved_at"] = now_iso()
        ref["resolution_note"] = note
        ref["disambiguation"] = None

    def resolve_merge(
        self, *, ref_id: str, canonical_artifact_id: int, operator: str, note: str | None
    ) -> dict[str, Any]:
        with self._tx() as db:
            refs = self._kv_get(db, KEY_REFS, INITIAL_REFS)
            ref = next((r for r in refs if r["ref_id"] == ref_id), None)
            if ref is None:
                return {"ok": False, "message": f"未找到病害引用 {ref_id}"}
            if not ref.get("source_id"):
                return {
                    "ok": False,
                    "message": "该引用缺少来源单位，旧号在两座库重复，不能直接确认到任一馆现档；请先发起馆方消歧。",
                }
            artifacts = self._module_rows(db, "artifact_register")
            canon = next(
                (a for a in artifacts if int(a.get("id", -1)) == int(canonical_artifact_id)), None
            )
            if canon is None:
                return {"ok": False, "message": f"现档 {canonical_artifact_id} 不存在于文物登记档案。"}
            sources = self._kv_get(db, KEY_SOURCES, LEGACY_SOURCES)
            src = next((s for s in sources if s["source_id"] == ref["source_id"]), None)
            if src is None:
                return {"ok": False, "message": f"来源库 {ref['source_id']} 快照缺失。"}
            srec = next((r for r in src["records"] if r["raw_code"] == ref["raw_code"]), None)
            if srec is None:
                return {"ok": False, "message": "来源旧库中找不到该旧号记录，无法建立同一映射。"}

            mapping_id = f"MAP-{src['source_id']}-{srec['raw_code']}"
            mappings = self._kv_get(db, KEY_MAPPINGS, [])
            mapping = {
                "mapping_id": mapping_id,
                "source_id": src["source_id"],
                "unit_name": src["unit_name"],
                "legacy_db": src["db_name"],
                "legacy_code": srec["raw_code"],
                "legacy_name": srec["raw_name"],
                "old_alias": srec.get("old_alias"),
                "canonical_artifact_id": canon["id"],
                "canonical_code": canon.get("藏品编号"),
                "canonical_name": canon.get("藏品名称"),
                "confirmed_by": operator,
                "confirmed_at": now_iso(),
                "note": note or "管理员核对实物、旧账与统一现档后，确认两条标识指向同一件实物。",
            }
            mappings = [m for m in mappings if m["mapping_id"] != mapping_id]
            mappings.append(mapping)
            self._kv_set(db, KEY_MAPPINGS, mappings)

            self._apply_archived(ref, mapping, operator, mapping["note"])

            # 同一来源身份（同库同号同旧称）的其它引用——例如合并期间旧版页
            # 同期受理的新病害——随映射自动归档，避免漏挂。
            linked: list[str] = []
            source_aliases = {srec["raw_name"], srec.get("old_alias", "")}
            for other in refs:
                if other["ref_id"] == ref_id:
                    continue
                if other.get("resolution") == VERDICT_DISAMBIGUATION:
                    continue
                if (
                    other.get("source_id") == src["source_id"]
                    and other.get("raw_code") == srec["raw_code"]
                    and other.get("raw_name") in source_aliases
                ):
                    self._apply_archived(
                        other, mapping, operator, "与已确认的来源同一映射自动关联（同期引用）。"
                    )
                    linked.append(other["ref_id"])

            self._kv_set(db, KEY_REFS, refs)
            self._audit(
                db,
                "merge_resolve",
                f"{operator} 确认 {ref_id}（{src['unit_name']}旧号{srec['raw_code']}·{srec['raw_name']}）"
                f" = 现档 {canon.get('藏品编号')} {canon.get('藏品名称')}"
                + (f"；联动归档 {', '.join(linked)}" if linked else ""),
                operator,
            )
            return {
                "ok": True,
                "message": f"合并确认完成：{ref_id} 已归档到现档 {canon.get('藏品编号')}（{canon.get('藏品名称')}）。",
                "ref": ref,
                "mapping": mapping,
                "linked_refs": linked,
            }

    # ── 管理员合并：标记待馆方消歧 ────────────────────────────────────
    def mark_disambiguation(
        self, *, ref_id: str, reason: str, operator: str
    ) -> dict[str, Any]:
        with self._tx() as db:
            refs = self._kv_get(db, KEY_REFS, INITIAL_REFS)
            ref = next((r for r in refs if r["ref_id"] == ref_id), None)
            if ref is None:
                return {"ok": False, "message": f"未找到病害引用 {ref_id}"}
            if ref.get("resolution") == VERDICT_ARCHIVED:
                return {"ok": False, "message": "该引用已确认归档到现档，不能再改判为消歧。"}
            sources = self._kv_get(db, KEY_SOURCES, LEGACY_SOURCES)
            candidates = [
                {
                    "source_id": s["source_id"],
                    "unit_name": s["unit_name"],
                    "db_name": s["db_name"],
                    "legacy_code": rec["raw_code"],
                    "legacy_name": rec["raw_name"],
                    "legacy_artifact_id": rec["legacy_artifact_id"],
                }
                for s in sources
                for rec in s["records"]
                if rec["raw_code"] == ref.get("raw_code")
            ]
            ref["resolution"] = VERDICT_DISAMBIGUATION
            ref["candidate_sources"] = [c["source_id"] for c in candidates]
            ref["disambiguation"] = {
                "requested_at": now_iso(),
                "requested_by": operator,
                "reason": reason or (
                    f"旧号「{ref.get('raw_code')}」在两个收藏单位旧库重复使用，"
                    f"报告填写名称「{ref.get('raw_name')}」无法锁定实物，须两馆核对后确认归属。"
                ),
                "candidates": candidates,
                "status": "待馆方回复",
                "assigned_unit": None,
            }
            self._kv_set(db, KEY_REFS, refs)
            self._audit(
                db,
                "merge_disambiguate",
                f"{operator} 将 {ref_id} 标记为待馆方消歧，候选来源："
                + "、".join(f"{c['unit_name']}({c['legacy_name']})" for c in candidates),
                operator,
            )
            return {
                "ok": True,
                "message": f"{ref_id} 已列入待馆方消歧，未归入任一收藏单位；回执将标注为 blocked。",
                "ref": ref,
                "candidates": candidates,
            }

    # ── 旧版页面同期提交病害（受理入账，不被切换/回滚影响）─────────────
    def legacy_intake(self, payload: dict[str, Any]) -> dict[str, Any]:
        required = ["raw_code", "raw_name", "disease_type", "assessor"]
        missing = [f for f in required if not str(payload.get(f) or "").strip()]
        if missing:
            return {"ok": False, "message": f"旧版病害请求缺少必填项：{'、'.join(missing)}"}

        raw_code = str(payload["raw_code"]).strip()
        raw_name = str(payload["raw_name"]).strip()
        today = datetime.now().strftime("%Y-%m-%d")

        with self._tx() as db:
            refs = self._kv_get(db, KEY_REFS, INITIAL_REFS)
            sources = self._kv_get(db, KEY_SOURCES, LEGACY_SOURCES)
            src, srec = self._match_source_record(
                sources,
                (str(payload["source_id"]).strip() if payload.get("source_id") else None),
                raw_code,
                raw_name,
            )
            mappings = self._kv_get(db, KEY_MAPPINGS, [])
            mapping = None
            if src is not None and srec is not None:
                mapping = next(
                    (
                        m
                        for m in mappings
                        if m["source_id"] == src["source_id"]
                        and m["legacy_code"] == srec["raw_code"]
                    ),
                    None,
                )

            intake_seq = sum(1 for r in refs if r.get("ref_kind") == "switch_intake") + 1
            ref_id = f"D-NEW-{intake_seq:03d}"
            acceptance_no = f"SL-{today_compact()}-{intake_seq:03d}"
            operator_name = str(payload.get("submitter") or payload["assessor"]).strip()

            ref: dict[str, Any] = {
                "ref_id": ref_id,
                "ref_kind": "switch_intake",
                "acceptance_no": acceptance_no,
                "report_no": acceptance_no,
                "source_id": src["source_id"] if src else None,
                "source_name": src["db_name"] if src else "旧版病害页直报（来源待补）",
                "unit_name": src["unit_name"] if src else None,
                "raw_code": raw_code,
                "raw_name": raw_name,
                "code_as_written": raw_code,
                "name_as_written": raw_name,
                "disease_type": str(payload["disease_type"]).strip(),
                "disease_level": str(payload.get("disease_level") or "中度").strip(),
                "disease_part": str(payload.get("disease_part") or "").strip(),
                "cause": str(payload.get("cause") or "").strip(),
                "assessor": str(payload["assessor"]).strip(),
                "reported_at": str(payload.get("reported_at") or today).strip(),
                "report_note": str(payload.get("note") or "").strip()
                or "评估人在管理员合并引用期间通过旧版病害登记页提交的新病害。",
                "ledger_status": "已受理",
                "accepted_at": now_iso(),
                "accepted_by": operator_name,
                "intake_channel": "legacy_page",
                "resolution": VERDICT_ARCHIVED if mapping else VERDICT_PENDING,
                "receipt_item_id": None,
                "mapping_id": mapping["mapping_id"] if mapping else None,
                "canonical_artifact_id": mapping["canonical_artifact_id"] if mapping else None,
                "canonical_code": mapping["canonical_code"] if mapping else None,
                "canonical_name": mapping["canonical_name"] if mapping else None,
                "resolution_note": "提交时来源实物已有确认映射，自动归档。" if mapping else "提交时合并映射尚未确认，随管理员确认来源映射后自动归档。",
                "resolved_by": mapping["confirmed_by"] if mapping else None,
                "resolved_at": mapping["confirmed_at"] if mapping else None,
                "candidate_sources": [],
                "disambiguation": None,
                "damage_entry_id": None,
                "assessment_started_at": None,
            }
            refs.append(ref)

            # 同步在病害评估模块落一条真实评估记录（同一事务），旧版页受理即可在办理页查到
            damages = self._module_rows(db, "damage_assess")
            damage_id = max((int(d.get("id", 0) or 0) for d in damages), default=0) + 1
            damage_row = {
                "id": damage_id,
                "status": "待评估",
                "pending": True,
                "abnormal": False,
                "关联藏品": raw_name,
                "病害类型": ref["disease_type"],
                "病害程度": ref["disease_level"],
                "病害部位": ref["disease_part"] or "待检查",
                "成因分析": ref["cause"] or "旧版页面受理，待评估时补充",
                "评估人": ref["assessor"],
                "评估日期": ref["reported_at"],
                "备注说明": f"{ref['report_note']} 受理号 {acceptance_no}；旧版填写：{raw_code} {raw_name}",
                "migration_managed": True,
                "migration_ref_id": ref_id,
                "migration_acceptance_no": acceptance_no,
                "migration_source_id": ref["source_id"],
                "migration_resolution": ref["resolution"],
                "legacy_raw_code": raw_code,
                "legacy_raw_name": raw_name,
                "canonical_artifact_id": ref["canonical_artifact_id"],
            }
            damages.append(damage_row)
            self._module_set(db, "damage_assess", damages)

            ref["damage_entry_id"] = damage_id
            self._kv_set(db, KEY_REFS, refs)
            self._audit(
                db,
                "legacy_intake",
                f"{operator_name} 经旧版病害页受理新病害 {acceptance_no}（{ref_id}）："
                f"{raw_code} {raw_name} / {ref['disease_type']}，已并入病害评估记录 #{damage_id}。",
                operator_name,
            )
            return {
                "ok": True,
                "message": f"旧版病害请求已受理，受理号 {acceptance_no}；记录已进入病害评估待核列表，切换或回滚均不会丢失。",
                "acceptance_no": acceptance_no,
                "ref": ref,
                "damage_entry_id": damage_id,
            }

    # ── 切换数据库：生成病害引用迁移回执 ──────────────────────────────
    def switch_database(self, *, operator: str, note: str | None) -> dict[str, Any]:
        with self._tx() as db:
            refs = self._kv_get(db, KEY_REFS, INITIAL_REFS)
            receipts = self._kv_get(db, KEY_RECEIPTS, [])
            state = self._kv_get(db, KEY_STATE, INITIAL_STATE)

            seq = len(receipts) + 1
            receipt_id = f"MIG-RCP-{today_compact()}-{seq:03d}"
            items: list[dict[str, Any]] = []
            for index, ref in enumerate(refs, start=1):
                verdict = ref.get("resolution", VERDICT_PENDING)
                item_id = f"{receipt_id}-I{index:02d}"
                ref["receipt_item_id"] = item_id
                items.append(
                    {
                        "item_id": item_id,
                        "ref_id": ref["ref_id"],
                        "ref_kind": ref.get("ref_kind", "legacy_report"),
                        "report_no": ref.get("report_no"),
                        "acceptance_no": ref.get("acceptance_no"),
                        "source_id": ref.get("source_id"),
                        "unit_name": ref.get("unit_name"),
                        "raw_code": ref.get("raw_code"),
                        "raw_name": ref.get("raw_name"),
                        "code_as_written": ref.get("code_as_written"),
                        "name_as_written": ref.get("name_as_written"),
                        "disease_type": ref.get("disease_type"),
                        "disease_level": ref.get("disease_level"),
                        "assessor": ref.get("assessor"),
                        "reported_at": ref.get("reported_at"),
                        "resolution": verdict,
                        "gate": "allow" if verdict == VERDICT_ARCHIVED else "block",
                        "canonical_artifact_id": ref.get("canonical_artifact_id"),
                        "canonical_code": ref.get("canonical_code"),
                        "canonical_name": ref.get("canonical_name"),
                        "damage_entry_id": ref.get("damage_entry_id"),
                        "disambiguation": ref.get("disambiguation"),
                    }
                )

            legacy_total = sum(1 for r in refs if r.get("ref_kind") == "legacy_report")
            intake_total = len(refs) - legacy_total
            archived = sum(1 for i in items if i["resolution"] == VERDICT_ARCHIVED)
            disamb = sum(1 for i in items if i["resolution"] == VERDICT_DISAMBIGUATION)
            pending = sum(1 for i in items if i["resolution"] == VERDICT_PENDING)
            receipt = {
                "receipt_id": receipt_id,
                "batch_no": f"MIG-BATCH-{today_compact()}-{seq:03d}",
                "title": "存量藏品标识迁移·病害引用迁移回执",
                "created_at": now_iso(),
                "operator": operator,
                "phase": "switched",
                "note": note
                or "本回执供病害评估办理页在「开始评估」时读取：archived 引用可继续评估；"
                "disambiguation 引用须待收藏单位馆方消歧后才能继续。",
                "scope": {
                    "legacy_sources": len(LEGACY_SOURCES),
                    "same_number": "铜-007",
                    "legacy_references": legacy_total,
                    "concurrent_intakes": intake_total,
                },
                "summary": {
                    "total_refs": len(items),
                    "archived": archived,
                    "disambiguation": disamb,
                    "pending": pending,
                    "legacy_references": legacy_total,
                    "concurrent_intakes": intake_total,
                },
                "items": items,
                "rollback": None,
            }
            receipts.append(receipt)
            self._kv_set(db, KEY_RECEIPTS, receipts)
            self._kv_set(db, KEY_REFS, refs)

            state.update(
                {
                    "phase": "switched",
                    "identifier_mode": "unified",
                    "active_receipt_id": receipt_id,
                    "operator": operator,
                    "updated_at": receipt["created_at"],
                    "last_event": f"数据库切换完成，回执 {receipt_id} 已下发病害评估：已归档 {archived}、"
                    f"待馆方消歧 {disamb}、待合并 {pending}。",
                }
            )
            self._kv_set(db, KEY_STATE, state)
            self._audit(
                db,
                "switch",
                f"{operator} 执行标识切换（两个同号旧库 + {legacy_total} 条旧引用"
                f" + {intake_total} 条窗口新增受理），生成回执 {receipt_id}。",
                operator,
            )
            return {"ok": True, "message": f"已切换数据库并生成病害引用迁移回执 {receipt_id}。", "receipt": receipt}

    # ── 模拟回滚：切回旧标识路由，台账与受理记录完整保留 ─────────────────
    def rollback(self, *, operator: str, reason: str) -> dict[str, Any]:
        with self._tx() as db:
            state = self._kv_get(db, KEY_STATE, INITIAL_STATE)
            receipts = self._kv_get(db, KEY_RECEIPTS, [])
            refs = self._kv_get(db, KEY_REFS, INITIAL_REFS)
            damages = self._module_rows(db, "damage_assess")
            artifacts = self._module_rows(db, "artifact_register")

            receipt_id = state.get("active_receipt_id")
            receipt = next((r for r in receipts if r["receipt_id"] == receipt_id), None)
            if receipt is None and receipts:
                receipt = receipts[-1]
                receipt_id = receipt["receipt_id"]

            snapshot_id = f"RB-SNAP-{today_compact()}-{len(self._kv_get(db, KEY_SNAPSHOTS, [])) + 1:03d}"
            snapshot = {
                "snapshot_id": snapshot_id,
                "created_at": now_iso(),
                "receipt_id": receipt_id,
                "operator": operator,
                "reason": reason,
                "preserved": {
                    "ref_ids": [r["ref_id"] for r in refs],
                    "legacy_report_ids": [r["ref_id"] for r in refs if r.get("ref_kind") == "legacy_report"],
                    "intake_ids": [r["ref_id"] for r in refs if r.get("ref_kind") == "switch_intake"],
                    "damage_entry_ids": [d["id"] for d in damages if d.get("migration_managed")],
                },
                "kv": {key: self._kv_get(db, key, None) for key in MIGRATION_KEYS},
                "artifact_register": artifacts,
                "damage_assess": damages,
            }
            snapshots = self._kv_get(db, KEY_SNAPSHOTS, [])
            snapshots.append(
                {
                    "snapshot_id": snapshot_id,
                    "created_at": snapshot["created_at"],
                    "receipt_id": receipt_id,
                    "reason": reason,
                    "preserved_ref_ids": snapshot["preserved"]["ref_ids"],
                    "file": None,
                }
            )
            self._kv_set(db, KEY_SNAPSHOTS, snapshots)

            snapshot_dir = store.path.resolve().parent / "rollback-snapshots"
            snapshot_dir.mkdir(parents=True, exist_ok=True)
            snapshot_file = snapshot_dir / f"{snapshot_id}.json"
            snapshot_file.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
            for item in snapshots:
                if item["snapshot_id"] == snapshot_id:
                    item["file"] = str(snapshot_file)
            self._kv_set(db, KEY_SNAPSHOTS, snapshots)

            rollback_info = {
                "rolled_back_at": now_iso(),
                "operator": operator,
                "reason": reason,
                "snapshot_id": snapshot_id,
                "snapshot_file": str(snapshot_file),
                "preserved_ref_ids": [r["ref_id"] for r in refs],
                "preserved_legacy_report_ids": snapshot["preserved"]["legacy_report_ids"],
                "preserved_intake_ids": snapshot["preserved"]["intake_ids"],
                "preserved_damage_entry_ids": snapshot["preserved"]["damage_entry_ids"],
                "data_policy": "回滚仅切换标识路由与回执状态；病害台账、旧报告与已受理新病害一律保留，无需现场重报。",
            }
            if receipt is not None:
                receipt["phase"] = "rolled_back"
                receipt["rollback"] = rollback_info
                self._kv_set(db, KEY_RECEIPTS, receipts)

            state.update(
                {
                    "phase": "rolled_back",
                    "identifier_mode": "legacy",
                    "active_receipt_id": receipt_id,
                    "operator": operator,
                    "updated_at": rollback_info["rolled_back_at"],
                    "last_event": f"已模拟回滚 {receipt_id}：{reason}；{len(refs)} 条病害引用"
                    f"（含 {len(snapshot['preserved']['intake_ids'])} 条同期新受理）全部可查。",
                }
            )
            self._kv_set(db, KEY_STATE, state)
            self._audit(
                db,
                "rollback",
                f"{operator} 执行回滚：{reason}；快照 {snapshot_id} 已落盘，"
                f"保留引用 {len(refs)} 条、迁移病害记录 {len(snapshot['preserved']['damage_entry_ids'])} 条。",
                operator,
            )
            return {
                "ok": True,
                "message": f"已模拟回滚（{receipt_id}）。原有病害与已受理新病害均保留可查，无需现场重报。",
                "receipt_id": receipt_id,
                "snapshot_id": snapshot_id,
                "snapshot_file": str(snapshot_file),
                "preserved": snapshot["preserved"],
                "receipt": receipt,
            }

    # ── 病害评估「开始评估」：读回执闸门 ──────────────────────────────
    def gate_verdict(self, ref_id: str) -> tuple[str, str | None, dict[str, Any] | None, dict[str, Any] | None]:
        """返回 (verdict, receipt_id, receipt, item)。verdict 取回执快照，无回执时回退台账状态。"""
        refs = self.refs()
        ref = next((r for r in refs if r["ref_id"] == ref_id), None)
        if ref is None:
            return "missing", None, None, None
        receipts = self.receipts()
        receipt, item = self._receipt_item_for(ref_id, receipts)
        verdict = item.get("resolution") if item else ref.get("resolution", VERDICT_PENDING)
        return verdict, (receipt["receipt_id"] if receipt else None), receipt, item

    def blocked_message(self, ref: dict[str, Any], verdict: str, receipt_id: str | None) -> str:
        if verdict == VERDICT_DISAMBIGUATION:
            dis = ref.get("disambiguation") or {}
            units = "、".join(
                f"{c.get('unit_name')}（{c.get('source_id')} 旧称{c.get('legacy_name')}）"
                for c in dis.get("candidates", [])
            ) or "两个收藏单位"
            return (
                f"病害引用迁移回执 {receipt_id or '（尚未生成）'} 判定 {ref['ref_id']} 为「待馆方消歧」："
                f"旧号「{ref.get('raw_code')}」在两个收藏单位重复使用，报告当时填写的名称「{ref.get('raw_name')}」"
                f"未能锁定实物（候选：{units}）。未确定实物的病害不可直接归给任一馆，"
                f"须待馆方消歧后才能开始评估。"
            )
        return (
            f"病害引用迁移回执 {receipt_id or '（尚未生成）'} 显示 {ref['ref_id']} 仍为「待合并」："
            f"请管理员先在标识迁移台确认旧引用与统一现档为同一件，再开始评估。"
        )

    def start_assessment(self, ref_id: str, operator: str | None = None) -> dict[str, Any]:
        operator = operator or "评估人"
        with self._tx() as db:
            refs = self._kv_get(db, KEY_REFS, INITIAL_REFS)
            ref = next((r for r in refs if r["ref_id"] == ref_id), None)
            if ref is None:
                return {"ok": False, "message": f"待核列表中没有引用 {ref_id}"}
            receipts = self._kv_get(db, KEY_RECEIPTS, [])
            receipt, item = self._receipt_item_for(ref_id, receipts)
            verdict = item.get("resolution") if item else ref.get("resolution", VERDICT_PENDING)
            receipt_id = receipt["receipt_id"] if receipt else None

            if verdict != VERDICT_ARCHIVED:
                message = self.blocked_message(ref, verdict, receipt_id)
                self._audit(
                    db,
                    "start_assessment_blocked",
                    f"{operator} 尝试对 {ref_id} 开始评估，回执结论 {verdict}，已阻断。",
                    operator,
                )
                return {
                    "ok": False,
                    "blocked": True,
                    "message": message,
                    "ref_id": ref_id,
                    "receipt_id": receipt_id,
                    "verdict": verdict,
                }

            damages = self._module_rows(db, "damage_assess")
            damage_row = next((d for d in damages if d.get("migration_ref_id") == ref_id), None)
            if damage_row is None:
                damage_id = max((int(d.get("id", 0) or 0) for d in damages), default=0) + 1
                damage_row = {
                    "id": damage_id,
                    "status": "评估中",
                    "pending": True,
                    "abnormal": False,
                    "关联藏品": ref.get("raw_name"),
                    "病害类型": ref.get("disease_type"),
                    "病害程度": ref.get("disease_level"),
                    "病害部位": ref.get("disease_part") or "待检查",
                    "成因分析": ref.get("cause") or "",
                    "评估人": ref.get("assessor"),
                    "评估日期": ref.get("reported_at"),
                    "备注说明": f"由旧报告 {ref.get('report_no')} 按迁移回执 {receipt_id} 归档镜像；"
                    f"报告当时填写：{ref.get('code_as_written')} {ref.get('name_as_written')}。",
                    "migration_managed": True,
                    "migration_ref_id": ref_id,
                    "migration_receipt_id": receipt_id,
                    "migration_source_id": ref.get("source_id"),
                    "migration_resolution": verdict,
                    "legacy_raw_code": ref.get("raw_code"),
                    "legacy_raw_name": ref.get("raw_name"),
                    "canonical_artifact_id": ref.get("canonical_artifact_id"),
                }
                damages.append(damage_row)
                created = True
            else:
                damage_row["status"] = "评估中"
                damage_row["pending"] = True
                damage_row["migration_receipt_id"] = receipt_id
                created = False
            damage_row["migration_gate"] = {
                "checked_at": now_iso(),
                "receipt_id": receipt_id,
                "receipt_item_id": item.get("item_id") if item else None,
                "verdict": verdict,
                "operator": operator,
            }
            self._module_set(db, "damage_assess", damages)

            ref["assessment_started_at"] = now_iso()
            ref["damage_entry_id"] = damage_row["id"]
            self._kv_set(db, KEY_REFS, refs)
            self._audit(
                db,
                "start_assessment",
                f"{operator} 读取回执 {receipt_id} 后对 {ref_id}（已归档→现档 "
                f"{ref.get('canonical_code')} {ref.get('canonical_name')}）开始评估，"
                f"病害记录 #{damage_row['id']}{'新建镜像' if created else '转为评估中'}。",
                operator,
            )
            return {
                "ok": True,
                "message": f"已读取迁移回执 {receipt_id}：{ref_id} 属已归档引用，"
                f"已按现档「{ref.get('canonical_code')} {ref.get('canonical_name')}」开始评估（评估记录 #{damage_row['id']}）。",
                "ref_id": ref_id,
                "receipt_id": receipt_id,
                "verdict": verdict,
                "damage_entry_id": damage_row["id"],
                "created_damage_row": created,
                "ref": ref,
            }

    def gate_message_for_damage_entry(self, entry: dict[str, Any]) -> str | None:
        """供通用病害评估动作「开始评估」调用：迁移关联记录受回执闸门约束。只读。"""
        ref_id = entry.get("migration_ref_id")
        if not ref_id:
            return None
        ref = next((r for r in self.refs() if r["ref_id"] == ref_id), None)
        if ref is None:
            return None
        verdict, receipt_id, _, _ = self.gate_verdict(ref_id)
        if verdict == VERDICT_ARCHIVED:
            return None
        return self.blocked_message(ref, verdict, receipt_id)


migration_service = MigrationService()
migration_service.bootstrap()
