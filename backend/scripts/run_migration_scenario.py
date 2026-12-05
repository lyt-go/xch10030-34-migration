#!/usr/bin/env python3
"""存量藏品标识迁移·端到端剧情演练脚本（仅用标准库）。

剧情顺序（与任务描述一一对应）：
  1. 重置演练数据：两个同号旧库（江北/江南都用旧号「铜-007」）+ 三条旧引用；
  2. 管理员在迁移台合并引用：D-OLD-001→现档 WWDB-2026-0007，
     D-OLD-002→现档 WWDB-2026-0008，D-OLD-003 标记待馆方消歧；
  3. 合并期间，馆员林晚在旧版病害页为江北那件实物同期提交新病害（线程并发）；
  4. 用两个同号库和三条旧引用切换数据库，生成病害引用迁移回执；
  5. 病害评估「开始评估」读取回执：消歧引用被阻断，归档引用放行；
  6. 模拟回滚，并落盘回滚快照；
  7. 回滚后核对：文物登记档案中的原名称/来源、病害评估待核列表中的
     新增受理与三条旧报告、旧报告当时填写的编号/名称与现档跳转目标；
  8. 输出 JSON + Markdown 核验报告，任一断言失败则退出码非 0。

用法：
  .venv/bin/python scripts/run_migration_scenario.py [--base-url http://127.0.0.1:8000]
                     [--report-dir /workspace] [--keep]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

# ── 轻量 HTTP 客户端 ─────────────────────────────────────────────────


class Api:
    def __init__(self, base_url: str) -> None:
        self.base = base_url.rstrip("/")

    def call(self, method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
        url = f"{self.base}{path}"
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            url, data=data, method=method, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read().decode("utf-8")
                return resp.status, json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8")
            try:
                return exc.code, json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                return exc.code, {"detail": raw}
        except urllib.error.URLError as exc:
            raise SystemExit(f"无法连接后端 {self.base}：{exc.reason}（请先启动 backend）") from exc

    def get(self, path: str) -> Any:
        _, data = self.call("GET", path)
        return data

    def post(self, path: str, body: dict[str, Any] | None = None) -> Any:
        _, data = self.call("POST", path, body or {})
        return data


# ── 报告与断言 ────────────────────────────────────────────────────────


class ScenarioReport:
    def __init__(self) -> None:
        self.started_at = datetime.now().isoformat(timespec="seconds")
        self.steps: list[dict[str, Any]] = []
        self.checks: list[dict[str, Any]] = []
        self.timeline: list[dict[str, Any]] = []

    def step(self, title: str, detail: str = "") -> None:
        self.steps.append({"title": title, "detail": detail, "at": datetime.now().isoformat(timespec="seconds")})
        print(f"\n◆ {title}")
        if detail:
            print(f"  {detail}")

    def check(self, name: str, condition: bool, detail: str = "") -> bool:
        ok = bool(condition)
        self.checks.append({"name": name, "ok": ok, "detail": detail})
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail and not ok else ""))
        return ok

    def event(self, actor: str, action: str, at: str = "") -> None:
        self.timeline.append({"actor": actor, "action": action, "at": at or datetime.now().isoformat(timespec="seconds")})

    @property
    def passed(self) -> int:
        return sum(1 for c in self.checks if c["ok"])

    @property
    def failed(self) -> int:
        return sum(1 for c in self.checks if not c["ok"])

    def write(self, report_dir: Path) -> tuple[Path, Path]:
        report_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "started_at": self.started_at,
            "finished_at": datetime.now().isoformat(timespec="seconds"),
            "summary": {"total": len(self.checks), "passed": self.passed, "failed": self.failed},
            "steps": self.steps,
            "checks": self.checks,
            "timeline": self.timeline,
        }
        json_path = report_dir / "migration-scenario-report.json"
        md_path = report_dir / "migration-scenario-report.md"
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

        lines = [
            "# 存量藏品标识迁移 · 端到端演练核验报告",
            "",
            f"- 开始时间：{self.started_at}",
            f"- 结束时间：{payload['finished_at']}",
            f"- 断言：{self.passed} 通过 / {self.failed} 失败（共 {len(self.checks)} 项）",
            "",
            "## 演练时序",
            "",
            "| 时间 | 角色 | 动作 |",
            "| --- | --- | --- |",
        ]
        for t in self.timeline:
            lines.append(f"| {t['at']} | {t['actor']} | {t['action']} |")
        lines += ["", "## 步骤记录", ""]
        for s in self.steps:
            lines.append(f"### {s['title']}")
            if s["detail"]:
                lines.append(f"> {s['detail']}")
            lines.append("")
        lines += ["## 断言明细", "", "| 结果 | 断言 | 说明 |", "| --- | --- | --- |"]
        for c in self.checks:
            lines.append(f"| {'✅ PASS' if c['ok'] else '❌ FAIL'} | {c['name']} | {c.get('detail','')} |")
        md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return json_path, md_path


# ── 主流程 ──────────────────────────────────────────────────────────


def run(base_url: str, report_dir: Path, keep: bool) -> int:
    api = Api(base_url)
    report = ScenarioReport()
    admin = "管理员 沈知衡"
    clerk = "馆员 林晚"

    health = api.get("/api/health")
    report.check("后端健康检查通过", health.get("ok") is True and health.get("modules") == 18, str(health)[:200])

    # 1. 重置到固定剧情起点 ───────────────────────────────────────────
    report.step("步骤1 重置演练数据", "两个同号旧库 + 三条旧引用恢复初始状态")
    if not keep:
        reset = api.post("/api/migration/reset", {})
        report.check("场景重置成功", reset.get("ok") is True, str(reset)[:200])
        report.check("两件统一现档重新就位（id 7/8）", reset.get("added_canonical") == [7, 8], str(reset.get("added_canonical")))
    report.event("演练脚本", "重置场景，载入两个同号库与三条旧引用")

    # 2. 核对两个同号旧库 ────────────────────────────────────────────
    report.step("步骤2 核对两座同号旧库", "同一旧号「铜-007」在两个收藏单位对应不同实物，来源各自保留")
    sources = api.get("/api/migration/sources")["sources"]
    report.check("旧库来源恰为 2 个", len(sources) == 2, f"实际 {len(sources)}")
    src_jb = next((s for s in sources if s["source_id"] == "SRC-JB"), None)
    src_jn = next((s for s in sources if s["source_id"] == "SRC-JN"), None)
    report.check("江北旧库存在", src_jb is not None)
    report.check("江南旧库存在", src_jn is not None)
    if src_jb and src_jn:
        jb_rec = src_jb["records"][0]
        jn_rec = src_jn["records"][0]
        report.check("两库重用同一旧号「铜-007」", jb_rec["raw_code"] == "铜-007" == jn_rec["raw_code"],
                     f"{jb_rec['raw_code']} / {jn_rec['raw_code']}")
        report.check("江北铜-007 原名称为青铜夔纹鼎", jb_rec["raw_name"] == "青铜夔纹鼎", jb_rec["raw_name"])
        report.check("江南铜-007 原名称为青铜凤纹尊", jn_rec["raw_name"] == "青铜凤纹尊", jn_rec["raw_name"])
        report.check("两库实物名称不同（同号不等于同一件）", jb_rec["raw_name"] != jn_rec["raw_name"])
        report.event("档案核对", f"江北 {jb_rec['raw_code']}={jb_rec['raw_name']}；江南 {jn_rec['raw_code']}={jn_rec['raw_name']}")

    # 3. 三条旧引用初始状态 ───────────────────────────────────────────
    refs = api.get("/api/migration/refs")["items"]
    old_refs = [r for r in refs if r["ref_kind"] == "legacy_report"]
    report.check("旧引用恰为三条", len(old_refs) == 3, f"实际 {len(old_refs)}")
    ids = {r["ref_id"] for r in old_refs}
    report.check("三条引用编号 D-OLD-001/002/003 齐全", {"D-OLD-001", "D-OLD-002", "D-OLD-003"} <= ids, str(ids))
    r1 = next(r for r in old_refs if r["ref_id"] == "D-OLD-001")
    r2 = next(r for r in old_refs if r["ref_id"] == "D-OLD-002")
    r3 = next(r for r in old_refs if r["ref_id"] == "D-OLD-003")
    report.check("D-OLD-001 保留江北旧称", r1["code_as_written"] == "铜-007" and r1["name_as_written"] == "青铜夔纹鼎",
                 f"{r1['code_as_written']} {r1['name_as_written']}")
    report.check("D-OLD-002 保留江南旧称", r2["code_as_written"] == "铜-007" and r2["name_as_written"] == "青铜凤纹尊",
                 f"{r2['code_as_written']} {r2['name_as_written']}")
    report.check("D-OLD-003 只留同号泛称且来源缺失",
                 r3["code_as_written"] == "铜-007" and r3["name_as_written"] == "青铜鼎" and r3["source_id"] is None,
                 f"{r3['code_as_written']} {r3['name_as_written']} source={r3['source_id']}")

    # 现档 id 按来源动态取
    canon = api.get("/api/migration/current-artifacts")["items"]
    canon_jb = next(a for a in canon if (a.get("migration") or {}).get("source_id") == "SRC-JB")
    canon_jn = next(a for a in canon if (a.get("migration") or {}).get("source_id") == "SRC-JN")
    id_jb, id_jn = int(canon_jb["id"]), int(canon_jn["id"])
    report.check("江北现档 WWDB-2026-0007 就位", canon_jb["藏品编号"] == "WWDB-2026-0007" and canon_jb["藏品名称"] == "青铜夔纹鼎",
                 f"id={id_jb}")
    report.check("江南现档 WWDB-2026-0008 就位", canon_jn["藏品编号"] == "WWDB-2026-0008" and canon_jn["藏品名称"] == "青铜凤纹尊",
                 f"id={id_jn}")

    # 4. 并发：管理员合并期间，馆员在旧版页为江北实物提交新病害 ───────
    report.step("步骤4 合并引用 + 同期旧版页提交新病害", "线程并发：管理员确认 D-OLD-001 后放行馆员受理，随后继续合并 002/003")
    intake_box: dict[str, Any] = {}
    go_event = threading.Event()

    def clerk_submit() -> None:
        go_event.wait(timeout=20)
        t0 = time.time()
        intake_box["local_started"] = datetime.now().isoformat(timespec="seconds")
        intake_box["response"] = api.post(
            "/api/migration/legacy-intake",
            {
                "source_id": "SRC-JB",
                "raw_code": "铜-007",
                "raw_name": "青铜夔纹鼎",
                "disease_type": "粉状锈扩散",
                "disease_level": "轻度",
                "disease_part": "鼎盖钮与盖沿",
                "cause": "现场巡检发现新发粉状锈点",
                "assessor": "林晚",
                "submitter": clerk,
                "reported_at": datetime.now().strftime("%Y-%m-%d"),
                "note": "管理员合并引用期间，评估人在旧版页面为江北铜-007青铜夔纹鼎提交的新病害。",
            },
        )
        intake_box["local_elapsed_ms"] = int((time.time() - t0) * 1000)
        report.event(clerk, "旧版病害页提交新病害（江北 铜-007 青铜夔纹鼎）", intake_box["local_started"])

    clerk_thread = threading.Thread(target=clerk_submit, name="clerk-legacy-intake")
    clerk_thread.start()

    resolve1 = api.post(
        "/api/migration/merge/resolve",
        {"ref_id": "D-OLD-001", "canonical_artifact_id": id_jb, "operator": admin,
         "note": "核对旧账、实物照片与 WWDB-2026-0007 现档，确认为同一件青铜夔纹鼎。"},
    )
    report.check("管理员确认 D-OLD-001=江北现档", resolve1.get("ok") is True, resolve1.get("message", ""))
    report.event(admin, "合并确认 D-OLD-001 → WWDB-2026-0007")

    go_event.set()  # 此时馆员的旧版页请求进入——正处于合并窗口期
    clerk_thread.join(timeout=30)
    intake = intake_box.get("response", {})
    report.check("旧版页新病害受理成功", intake.get("ok") is True, intake.get("message", str(intake)[:200]))
    acceptance_no = intake.get("acceptance_no", "")
    new_ref = intake.get("ref", {})
    report.check("出具受理号 SL-日期-序号", bool(acceptance_no) and acceptance_no.startswith("SL-"), acceptance_no)
    report.check("新病害编号为 D-NEW-001 且状态已受理",
                 new_ref.get("ref_id") == "D-NEW-001" and new_ref.get("ledger_status") == "已受理",
                 f"{new_ref.get('ref_id')} {new_ref.get('ledger_status')}")
    report.check("新病害带江北来源并随映射归档到 0007 现档",
                 new_ref.get("source_id") == "SRC-JB" and new_ref.get("resolution") == "archived"
                 and new_ref.get("canonical_artifact_id") == id_jb,
                 f"source={new_ref.get('source_id')} resolution={new_ref.get('resolution')} canon={new_ref.get('canonical_artifact_id')}")
    report.check("新病害同步落入病害评估模块记录", bool(intake.get("damage_entry_id")), f"damage_entry_id={intake.get('damage_entry_id')}")
    report.event(clerk, f"受理完成 {acceptance_no}（台账 {new_ref.get('ref_id')}）")

    resolve2 = api.post(
        "/api/migration/merge/resolve",
        {"ref_id": "D-OLD-002", "canonical_artifact_id": id_jn, "operator": admin,
         "note": "南博旧账与凤纹尊实物、WWDB-2026-0008 现档核对一致。"},
    )
    report.check("管理员确认 D-OLD-002=江南现档", resolve2.get("ok") is True, resolve2.get("message", ""))
    report.event(admin, "合并确认 D-OLD-002 → WWDB-2026-0008")

    dis = api.post(
        "/api/migration/merge/disambiguate",
        {"ref_id": "D-OLD-003", "operator": admin,
         "reason": "旧号铜-007在江北、江南两馆各有一件实物，旧报告仅泛称青铜鼎且来源章残损，发两馆消歧。"},
    )
    d3 = dis.get("ref", {})
    report.check("D-OLD-003 标记待馆方消歧", dis.get("ok") is True and d3.get("resolution") == "disambiguation",
                 dis.get("message", ""))
    candidates = {c.get("source_id") for c in (d3.get("disambiguation") or {}).get("candidates", [])}
    report.check("消歧候选保留两个来源单位", candidates == {"SRC-JB", "SRC-JN"}, str(candidates))
    report.check("消歧引用未绑定任何现档", d3.get("canonical_artifact_id") is None, str(d3.get("canonical_artifact_id")))
    report.event(admin, "D-OLD-003 提交两馆消歧（不归任一馆）")

    # 5. 切换数据库，生成回执 ─────────────────────────────────────────
    report.step("步骤5 切换数据库并出具病害引用迁移回执", "两个同号库 + 三条旧引用（含同期受理）进入回执")
    switched = api.post("/api/migration/switch", {"operator": admin})
    receipt = switched.get("receipt") or {}
    rid = receipt.get("receipt_id", "")
    report.check("切换成功并生成回执号", switched.get("ok") is True and rid.startswith("MIG-RCP-"), switched.get("message", ""))
    summary = receipt.get("summary", {})
    report.check("回执覆盖 3 条旧引用", summary.get("legacy_references") == 3, str(summary))
    report.check("回执记录 1 条窗口新增受理", summary.get("concurrent_intakes") == 1, str(summary))
    report.check("回执结论：已归档 3（001/002/新）", summary.get("archived") == 3, str(summary))
    report.check("回执结论：待消歧 1（003）", summary.get("disambiguation") == 1, str(summary))
    verdict_map = {i["ref_id"]: i["resolution"] for i in receipt.get("items", [])}
    report.check("回执项 D-OLD-001=archived", verdict_map.get("D-OLD-001") == "archived", str(verdict_map))
    report.check("回执项 D-OLD-002=archived", verdict_map.get("D-OLD-002") == "archived", str(verdict_map))
    report.check("回执项 D-OLD-003=disambiguation", verdict_map.get("D-OLD-003") == "disambiguation", str(verdict_map))
    report.check("回执项 D-NEW-001=archived", verdict_map.get("D-NEW-001") == "archived", str(verdict_map))
    state_after_switch = api.get("/api/migration/state")
    report.check("状态为 switched 且路由 unified",
                 state_after_switch.get("phase") == "switched" and state_after_switch.get("identifier_mode") == "unified",
                 str(state_after_switch))
    report.event("系统", f"切换完成，回执 {rid} 下发病害评估办理页")

    # 6. 病害评估开始评估时读回执 ────────────────────────────────────
    report.step("步骤6 病害评估开始评估·读取回执闸门", "消歧引用阻断；归档引用放行并镜像评估记录")
    gate_block = api.post("/api/migration/refs/D-OLD-003/start-assessment", {"operator": "评估人"})
    report.check("待消歧引用开始评估被阻断", gate_block.get("ok") is False and gate_block.get("blocked") is True,
                 gate_block.get("message", "")[:160])
    msg3 = gate_block.get("message", "")
    report.check("阻断说明点名旧号/旧称与两个单位",
                 "铜-007" in msg3 and "青铜鼎" in msg3 and "江北" in msg3 and "江南" in msg3 and "消歧" in msg3,
                 msg3[:200])
    report.event("病害评估", "D-OLD-003 开始评估被回执闸门阻断（待馆方消歧）")

    gate1 = api.post("/api/migration/refs/D-OLD-001/start-assessment", {"operator": "评估人"})
    report.check("归档旧报告 D-OLD-001 可开始评估", gate1.get("ok") is True and gate1.get("receipt_id") == rid,
                 gate1.get("message", ""))
    report.check("D-OLD-001 镜像评估记录已建立", bool(gate1.get("damage_entry_id")), str(gate1.get("damage_entry_id")))
    report.event("病害评估", f"D-OLD-001 凭回执 {rid} 开始评估（记录 #{gate1.get('damage_entry_id')}）")

    gate2 = api.post("/api/migration/refs/D-OLD-002/start-assessment", {"operator": "评估人"})
    report.check("归档旧报告 D-OLD-002 可开始评估", gate2.get("ok") is True, gate2.get("message", ""))

    gate_new = api.post("/api/migration/refs/D-NEW-001/start-assessment", {"operator": "评估人"})
    report.check("同期新病害 D-NEW-001 可开始评估", gate_new.get("ok") is True, gate_new.get("message", ""))

    # 通用病害评估动作接口同样受回执闸门保护（对迁移关联记录）
    new_damage_id = intake.get("damage_entry_id")
    generic = api.post(f"/api/damage_assess/{new_damage_id}/actions", {"action": "开始评估"})
    report.check("通用病害评估动作接口对归档迁移记录放行", generic.get("ok") is True, generic.get("message", ""))

    # 7. 模拟回滚 ─────────────────────────────────────────────────────
    report.step("步骤7 模拟切换回滚", "切回旧标识路由、回执盖 rolled_back、落快照；台账不删数据")
    rollback = api.post(
        "/api/migration/rollback",
        {"operator": admin, "reason": "演练回滚：切换后回退旧标识路由，核验在途新病害与原有旧报告仍可查。"},
    )
    report.check("回滚接口成功", rollback.get("ok") is True, rollback.get("message", ""))
    snap_file = rollback.get("snapshot_file", "")
    report.check("回滚快照文件已落盘", bool(snap_file) and Path(snap_file).exists(), snap_file)
    preserved = rollback.get("preserved", {})
    report.check("回滚保留全部 4 条引用", preserved.get("ref_ids") == ["D-OLD-001", "D-OLD-002", "D-OLD-003", "D-NEW-001"],
                 str(preserved.get("ref_ids")))
    report.check("回滚保留 3 条原有旧报告", set(preserved.get("legacy_report_ids", [])) == {"D-OLD-001", "D-OLD-002", "D-OLD-003"})
    report.check("回滚保留 1 条新增受理", preserved.get("intake_ids") == ["D-NEW-001"], str(preserved.get("intake_ids")))
    report.event(admin, f"执行回滚，快照 {rollback.get('snapshot_id')}；病害数据全部保留")

    state_rb = api.get("/api/migration/state")
    report.check("回滚后 phase=rolled_back 且路由恢复 legacy",
                 state_rb.get("phase") == "rolled_back" and state_rb.get("identifier_mode") == "legacy",
                 str(state_rb))
    receipt_rb = api.get(f"/api/migration/receipt?id={rid}")["receipt"]
    report.check("回执状态变为 rolled_back 且含回滚说明",
                 receipt_rb.get("phase") == "rolled_back" and bool((receipt_rb.get("rollback") or {}).get("reason")),
                 receipt_rb.get("phase"))

    # 快照内容核对
    if snap_file and Path(snap_file).exists():
        snapshot_data = json.loads(Path(snap_file).read_text(encoding="utf-8"))
        report.check("快照内含 4 条引用台账", len(snapshot_data["kv"]["migration_refs"]) == 4)
        report.check("快照内含文物登记现档", any(a.get("migration_key") for a in snapshot_data["artifact_register"]))

    # 8. 回滚后：从文物登记档案核对原名称 ─────────────────────────────
    report.step("步骤8 从文物登记档案核对原名称", "现档保留来源旧号与旧称；两个旧库快照原样可读")
    register = api.get("/api/artifact_register?size=200")["items"]
    reg_jb = next((a for a in register if a.get("藏品编号") == "WWDB-2026-0007"), None)
    reg_jn = next((a for a in register if a.get("藏品编号") == "WWDB-2026-0008"), None)
    report.check("文物登记中江北现档仍在", reg_jb is not None and reg_jb["藏品名称"] == "青铜夔纹鼎" and reg_jb["收藏单位"] == "江北市博物馆")
    report.check("文物登记中江南现档仍在", reg_jn is not None and reg_jn["藏品名称"] == "青铜凤纹尊" and reg_jn["收藏单位"] == "江南市博物馆")
    if reg_jb:
        prov = reg_jb.get("migration") or {}
        report.check("江北现档可核对原旧号/旧称/来源库",
                      prov.get("legacy_code") == "铜-007" and prov.get("legacy_name") == "青铜夔纹鼎"
                      and prov.get("source_id") == "SRC-JB", str(prov))
        detail = api.get(f"/api/artifact_register/{reg_jb['id']}")
        report.check("现档详情接口可打开（前端「点开现档」目标）", detail.get("藏品编号") == "WWDB-2026-0007")
    sources_after = api.get("/api/migration/sources")["sources"]
    jb_after = next(s for s in sources_after if s["source_id"] == "SRC-JB")["records"][0]
    jn_after = next(s for s in sources_after if s["source_id"] == "SRC-JN")["records"][0]
    report.check("回滚后两旧库原名称原样可查",
                 jb_after["raw_code"] == "铜-007" and jb_after["raw_name"] == "青铜夔纹鼎"
                 and jn_after["raw_code"] == "铜-007" and jn_after["raw_name"] == "青铜凤纹尊")

    # 9. 回滚后：病害评估待核列表 ────────────────────────────────────
    report.step("步骤9 病害评估·待核列表（回滚后）", "查新增受理 D-NEW-001 与三条旧报告")
    worklist = api.get("/api/migration/worklist")
    wl_items = worklist["items"]
    wl_map = {i["ref_id"]: i for i in wl_items}
    report.check("待核列表共 4 条（3 旧 + 1 新）", len(wl_items) == 4, f"实际 {len(wl_items)}")
    new_wl = wl_map.get("D-NEW-001", {})
    report.check("待核列表可见新增受理 D-NEW-001（已受理）",
                 new_wl.get("ledger_status") == "已受理" and new_wl.get("ref_kind") == "switch_intake",
                 str({k: new_wl.get(k) for k in ("ledger_status", "ref_kind", "resolution")}))
    report.check("新增受理在回滚后仍为归档可评估且有评估状态",
                 new_wl.get("receipt_verdict") == "archived" and new_wl.get("damage_status") == "评估中",
                 f"verdict={new_wl.get('receipt_verdict')} damage={new_wl.get('damage_status')}")
    for rid_check, verdict in (("D-OLD-001", "archived"), ("D-OLD-002", "archived"), ("D-OLD-003", "disambiguation")):
        row = wl_map.get(rid_check, {})
        report.check(f"待核列表可见旧报告 {rid_check}（{verdict}）",
                     row.get("ref_kind") == "legacy_report" and row.get("receipt_verdict") == verdict,
                     str({k: row.get(k) for k in ("ref_kind", "receipt_verdict", "resolution")}))
    d3_wl = wl_map.get("D-OLD-003", {})
    report.check("待核列表中 D-OLD-003 仍不可开始（gate_allowed=false）", d3_wl.get("gate_allowed") is False)

    # 10. 旧报告回查：当时填写 + 现档跳转目标 ─────────────────────────
    report.step("步骤10 旧报告回查与现档跳转", "按旧报告回查当时名称/编号，并能打开确认为同一件的现档")
    detail3 = api.get("/api/migration/reports/D-OLD-003")
    r3d = detail3["ref"]
    report.check("D-OLD-003 回查原样保留当时编号/泛称",
                 r3d["code_as_written"] == "铜-007" and r3d["name_as_written"] == "青铜鼎",
                 f"{r3d['code_as_written']} {r3d['name_as_written']}")
    report.check("D-OLD-003 回查无现档（未确定实物不归任一馆）", detail3.get("current_artifact") is None)
    report.check("D-OLD-003 回查含两馆候选",
                 {c["source_id"] for c in (r3d.get("disambiguation") or {}).get("candidates", [])} == {"SRC-JB", "SRC-JN"})

    detail1 = api.get("/api/migration/reports/D-OLD-001")
    r1d = detail1["ref"]
    cur1 = detail1.get("current_artifact") or {}
    report.check("D-OLD-001 回查当时填写为 铜-007/青铜夔纹鼎",
                 r1d["code_as_written"] == "铜-007" and r1d["name_as_written"] == "青铜夔纹鼎")
    report.check("D-OLD-001 可点开确认为同一件的现档 WWDB-2026-0007",
                 cur1.get("藏品编号") == "WWDB-2026-0007" and cur1.get("藏品名称") == "青铜夔纹鼎"
                 and cur1.get("收藏单位") == "江北市博物馆",
                 str({k: cur1.get(k) for k in ("藏品编号", "藏品名称", "收藏单位")}))

    detail_new = api.get("/api/migration/reports/D-NEW-001")
    rnd = detail_new["ref"]
    cur_new = detail_new.get("current_artifact") or {}
    report.check("新增受理回查保留旧版填写与受理号",
                 rnd.get("acceptance_no", "").startswith("SL-") and rnd["code_as_written"] == "铜-007"
                 and rnd["name_as_written"] == "青铜夔纹鼎",
                 f"{rnd.get('acceptance_no')} {rnd['code_as_written']} {rnd['name_as_written']}")
    report.check("新增受理挂接江北现档", cur_new.get("藏品编号") == "WWDB-2026-0007")

    # 病害评估模块列表里确实能查到新增受理与镜像旧报告（不依赖迁移专用接口）
    damage_list = api.get("/api/damage_assess?size=200")["items"]
    mig_damage = [d for d in damage_list if d.get("migration_ref_id")]
    mig_ref_ids = {d.get("migration_ref_id") for d in mig_damage}
    report.check("病害评估通用列表可查新增受理记录", "D-NEW-001" in mig_ref_ids, str(sorted(mig_ref_ids)))
    report.check("病害评估通用列表可查归档旧报告镜像", {"D-OLD-001", "D-OLD-002"} <= mig_ref_ids, str(sorted(mig_ref_ids)))
    new_damage = next(d for d in damage_list if d.get("migration_ref_id") == "D-NEW-001")
    report.check("新增受理在病害评估列表中字段完整（关联藏品/病害/评估人）",
                 new_damage.get("关联藏品") == "青铜夔纹鼎" and new_damage.get("病害类型") == "粉状锈扩散"
                 and new_damage.get("评估人") == "林晚",
                 str({k: new_damage.get(k) for k in ("关联藏品", "病害类型", "评估人")}))

    # 回滚后消歧闸门依然有效（数据没有因回滚被放开或删除）
    gate_block_after = api.post("/api/migration/refs/D-OLD-003/start-assessment", {"operator": "评估人"})
    report.check("回滚后待消歧引用仍被闸门阻断", gate_block_after.get("ok") is False and gate_block_after.get("blocked") is True)

    # 台账总数最终核对
    final_refs = api.get("/api/migration/refs")["items"]
    report.check("回滚后台账仍是 4 条引用（3 旧 + 1 新，无丢失）", len(final_refs) == 4, f"实际 {len(final_refs)}")

    # 输出报告
    json_path, md_path = report.write(report_dir)
    print("\n" + "=" * 72)
    print(f"演练完成：{report.passed} 通过 / {report.failed} 失败（共 {len(report.checks)} 项断言）")
    print(f"JSON 报告：{json_path}")
    print(f"Markdown 报告：{md_path}")
    print("=" * 72)
    return 0 if report.failed == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="存量标识迁移端到端剧情演练")
    parser.add_argument("--base-url", default=os.environ.get("MIGRATION_BASE_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--report-dir", default="/workspace")
    parser.add_argument("--keep", action="store_true", help="不重置场景（沿用当前服务状态）")
    args = parser.parse_args()
    return run(args.base_url, Path(args.report_dir), args.keep)


if __name__ == "__main__":
    sys.exit(main())
