"""病害评估领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。

「开始评估」额外读取存量标识迁移回执：带迁移引用的记录若回执结论为
待馆方消歧或尚未归档，直接阻断，避免把实物未定的病害归给任一收藏单位。
"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.store import store


class DamageAssessService(BaseModuleService):
    MODULE = "damage_assess"
    ENTITY = "评估记录"
    OPERATION_TERM = "开始评估"
    ACTION_HOLD = None
    LIST_FIELDS = ["关联藏品", "病害类型", "病害程度", "病害部位", "成因分析", "评估人", "评估日期", "备注说明"]
    REQUIRED_FIELDS = ["关联藏品", "病害类型", "病害程度"]
    STATUS_ORDER = ["待评估", "评估中", "已评估", "需复查"]
    ACTION_RULES = {"开始评估": "评估中", "完成评估": "已评估", "申请复查": "需复查", "复查完成": "待评估"}
    NEGATIVE_ACTIONS = []

    def run_action(self, entry_id: int, action: str):
        # 闸门检查在基类事务之外做只读判断，避免跨连接写审计造成锁等待。
        if action == "开始评估":
            entry = store.find(self.MODULE, entry_id)
            if entry is not None and entry.get("migration_ref_id"):
                from app.services.migration import migration_service

                blocked = migration_service.gate_message_for_damage_entry(entry)
                if blocked:
                    return None, blocked
        return super().run_action(entry_id, action)
