"""存量藏品标识迁移演练的固定剧情数据。

剧情骨架（验收脚本与界面都围绕这组数据）：

1. 两座旧库各自独立编号，恰好重用了同一个旧藏品号「铜-007」：
   - SRC-JB 江北市博物馆旧登记库：铜-007 = 青铜夔纹鼎（西周，青铜鼎）
   - SRC-JN 江南市博物馆旧登记库：铜-007 = 青铜凤纹尊（春秋，青铜尊）
   编号跨收藏单位重用，迁移时两个来源必须各自保留，不能互相覆盖。

2. 三条旧病害引用（旧报告）原样保留报告当时填写的藏品编号/旧称：
   - D-OLD-001 来自江北旧库，旧号「铜-007」+ 旧称「青铜夔纹鼎」→ 可确认到现档 WWDB-2026-0007；
   - D-OLD-002 来自江南旧库，旧号「铜-007」+ 旧称「青铜凤纹尊」→ 可确认到现档 WWDB-2026-0008；
   - D-OLD-003 来源单位残缺失，只写了同号「铜-007」与泛称「青铜鼎」，
     无法在两件实物间锁定 → 待馆方消歧，不得直接归给任一馆。

3. 管理员合并引用期间，馆员/评估人在旧版病害页为江北那件实物
   （铜-007 青铜夔纹鼎）同期提交一条新病害（由运行脚本/界面产生，不在此固定）。
"""
from __future__ import annotations

from typing import Any

# ── 两座同号旧库（只读来源快照）─────────────────────────────────────
LEGACY_SOURCES: list[dict[str, Any]] = [
    {
        "source_id": "SRC-JB",
        "unit_name": "江北市博物馆",
        "db_name": "江北市博物馆旧藏品登记库（2016版）",
        "db_code": "LEGACY_DB_JB_2016",
        "ledger_name": "江博旧账·青铜器分册",
        "record_count": 1,
        "records": [
            {
                "legacy_artifact_id": "JB-OLD-007",
                "raw_code": "铜-007",
                "raw_name": "青铜夔纹鼎",
                "old_alias": "夔纹铜鼎",
                "era": "西周",
                "material": "青铜",
                "size": "高38.5cm，口径28.0cm，腹深22cm",
                "level": "二级文物",
                "storage": "江北市博物馆青铜器库房A架",
                "registered_at": "2016-05-12",
                "source_note": "旧号在本馆旧库内唯一；两馆旧编号体系互不连通，同号不等于同一件。",
            }
        ],
    },
    {
        "source_id": "SRC-JN",
        "unit_name": "江南市博物馆",
        "db_name": "江南市博物馆旧藏品登记库（2014版）",
        "db_code": "LEGACY_DB_JN_2014",
        "ledger_name": "南博旧账·铜器卷",
        "record_count": 1,
        "records": [
            {
                "legacy_artifact_id": "JN-OLD-007",
                "raw_code": "铜-007",
                "raw_name": "青铜凤纹尊",
                "old_alias": "凤纹铜尊",
                "era": "春秋",
                "material": "青铜",
                "size": "高29.0cm，口径21.0cm，足高12cm",
                "level": "三级文物",
                "storage": "江南市博物馆青铜杂项库B架",
                "registered_at": "2014-09-03",
                "source_note": "该馆旧账同样使用「铜-007」，但登记实物为凤纹尊，与江北铜-007不是同一件。",
            }
        ],
    },
]

# ── 迁入统一文物登记后的两件现档（artifact_register 中的目标档案）────
CANONICAL_ARTIFACTS: list[dict[str, Any]] = [
    {
        "migration_key": "MIG-CANON-SRC-JB-COPPER-007",
        "藏品编号": "WWDB-2026-0007",
        "藏品名称": "青铜夔纹鼎",
        "年代": "西周",
        "质地": "青铜",
        "尺寸": "高38.5cm，口径28.0cm，腹深22cm",
        "级别": "二级文物",
        "收藏单位": "江北市博物馆",
        "备注说明": "存量标识迁移现档：由江北市博物馆旧库 SRC-JB 旧号「铜-007」迁入；旧称「青铜夔纹鼎」（旧账又名夔纹铜鼎）。",
        "status": "已登记",
        "pending": False,
        "abnormal": False,
        "migration_managed": True,
        "migration": {
            "mapping_id": "MAP-SRC-JB-铜-007",
            "source_id": "SRC-JB",
            "unit_name": "江北市博物馆",
            "legacy_db": "江北市博物馆旧藏品登记库（2016版）",
            "legacy_artifact_id": "JB-OLD-007",
            "legacy_code": "铜-007",
            "legacy_name": "青铜夔纹鼎",
            "old_alias": "夔纹铜鼎",
        },
    },
    {
        "migration_key": "MIG-CANON-SRC-JN-COPPER-007",
        "藏品编号": "WWDB-2026-0008",
        "藏品名称": "青铜凤纹尊",
        "年代": "春秋",
        "质地": "青铜",
        "尺寸": "高29.0cm，口径21.0cm，足高12cm",
        "级别": "三级文物",
        "收藏单位": "江南市博物馆",
        "备注说明": "存量标识迁移现档：由江南市博物馆旧库 SRC-JN 旧号「铜-007」迁入；旧称「青铜凤纹尊」（旧账又名凤纹铜尊）。",
        "status": "已登记",
        "pending": False,
        "abnormal": False,
        "migration_managed": True,
        "migration": {
            "mapping_id": "MAP-SRC-JN-铜-007",
            "source_id": "SRC-JN",
            "unit_name": "江南市博物馆",
            "legacy_db": "江南市博物馆旧藏品登记库（2014版）",
            "legacy_artifact_id": "JN-OLD-007",
            "legacy_code": "铜-007",
            "legacy_name": "青铜凤纹尊",
            "old_alias": "凤纹铜尊",
        },
    },
]

# ── 三条旧病害引用（病害记录里保留的不同来源旧称）──────────────────
INITIAL_REFS: list[dict[str, Any]] = [
    {
        "ref_id": "D-OLD-001",
        "ref_kind": "legacy_report",
        "report_no": "JB-BG-2023-118",
        "source_id": "SRC-JB",
        "source_name": "江北市博物馆旧藏品登记库（2016版）",
        "unit_name": "江北市博物馆",
        # 报告当时填写的藏品编号与名称——回查必须原样可见，不得被新号覆盖
        "raw_code": "铜-007",
        "raw_name": "青铜夔纹鼎",
        "code_as_written": "铜-007",
        "name_as_written": "青铜夔纹鼎",
        "disease_type": "粉状锈蚀",
        "disease_level": "中度",
        "disease_part": "鼎腹部及三足",
        "cause": "长期埋藏土壤腐蚀，粉状锈活跃",
        "assessor": "周砚秋",
        "reported_at": "2023-11-08",
        "report_note": "旧报告藏品栏按江博旧账填写「铜-007 青铜夔纹鼎」；页边补注：旧账又名夔纹铜鼎。",
        "ledger_status": "原有",
        "resolution": "pending",  # pending / archived / disambiguation
        "receipt_item_id": None,
        "mapping_id": None,
        "canonical_artifact_id": None,
        "canonical_code": None,
        "canonical_name": None,
        "resolution_note": None,
        "resolved_by": None,
        "resolved_at": None,
        "candidate_sources": [],
        "disambiguation": None,
        "damage_entry_id": None,
        "assessment_started_at": None,
        "accepted_at": None,
        "accepted_by": None,
        "intake_channel": None,
        "acceptance_no": None,
    },
    {
        "ref_id": "D-OLD-002",
        "ref_kind": "legacy_report",
        "report_no": "JN-BG-2024-006",
        "source_id": "SRC-JN",
        "source_name": "江南市博物馆旧藏品登记库（2014版）",
        "unit_name": "江南市博物馆",
        "raw_code": "铜-007",
        "raw_name": "青铜凤纹尊",
        "code_as_written": "铜-007",
        "name_as_written": "青铜凤纹尊",
        "disease_type": "裂纹",
        "disease_level": "重度",
        "disease_part": "尊口沿至腹部一道贯通裂纹",
        "cause": "历年搬运碰撞，裂纹有延展",
        "assessor": "陆婉清",
        "reported_at": "2024-03-19",
        "report_note": "旧报告按南博旧账填写「铜-007 青铜凤纹尊」；配图为凤纹尊口沿，器形与江北铜-007鼎不同。",
        "ledger_status": "原有",
        "resolution": "pending",
        "receipt_item_id": None,
        "mapping_id": None,
        "canonical_artifact_id": None,
        "canonical_code": None,
        "canonical_name": None,
        "resolution_note": None,
        "resolved_by": None,
        "resolved_at": None,
        "candidate_sources": [],
        "disambiguation": None,
        "damage_entry_id": None,
        "assessment_started_at": None,
        "accepted_at": None,
        "accepted_by": None,
        "intake_channel": None,
        "acceptance_no": None,
    },
    {
        "ref_id": "D-OLD-003",
        "ref_kind": "legacy_report",
        "report_no": "PQ-BG-2022-041",
        "source_id": None,
        "source_name": "迁移批次附卷·来源单位印章残损",
        "unit_name": None,
        # 只留下同号与泛称，来源无法确定
        "raw_code": "铜-007",
        "raw_name": "青铜鼎",
        "code_as_written": "铜-007",
        "name_as_written": "青铜鼎",
        "disease_type": "残缺变形",
        "disease_level": "重度",
        "disease_part": "残片若干，报告未注明器形与部位",
        "cause": "旧普查队现场记录，成因待核",
        "assessor": "文物普查队（签字潦草）",
        "reported_at": "2022-06-15",
        "report_note": "旧报告仅填写旧号「铜-007」与泛称「青铜鼎」，未注明收藏单位；该号在江北、江南两座旧库各有一件不同实物，无法直接归属。",
        "ledger_status": "原有",
        "resolution": "pending",
        "receipt_item_id": None,
        "mapping_id": None,
        "canonical_artifact_id": None,
        "canonical_code": None,
        "canonical_name": None,
        "resolution_note": None,
        "resolved_by": None,
        "resolved_at": None,
        "candidate_sources": ["SRC-JB", "SRC-JN"],
        "disambiguation": None,
        "damage_entry_id": None,
        "assessment_started_at": None,
        "accepted_at": None,
        "accepted_by": None,
        "intake_channel": None,
        "acceptance_no": None,
    },
]

INITIAL_STATE: dict[str, Any] = {
    "phase": "ready",  # ready（未切换）/ switched（已切换）/ rolled_back（已回滚）
    "identifier_mode": "legacy",  # legacy（旧标识路由）/ unified（统一新号路由）
    "active_receipt_id": None,
    "operator": None,
    "updated_at": None,
    "last_event": "演练数据就绪：两座同号旧库（铜-007）与三条旧病害引用已载入迁移台账。",
}

INITIAL_AUDIT: list[dict[str, Any]] = [
    {
        "at": "2026-12-05T08:00:00",
        "actor": "系统",
        "action": "bootstrap",
        "detail": "载入两个同号旧库快照、三条旧病害引用与两件统一现档（WWDB-2026-0007/0008）。",
    }
]

SCENARIO_OPERATOR_ADMIN = "管理员 沈知衡"
SCENARIO_OPERATOR_CLERK = "馆员 林晚"
