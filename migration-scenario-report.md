# 存量藏品标识迁移 · 端到端演练核验报告

- 开始时间：2026-12-05T04:43:25
- 结束时间：2026-12-05T04:43:25
- 断言：77 通过 / 0 失败（共 77 项）

## 演练时序

| 时间 | 角色 | 动作 |
| --- | --- | --- |
| 2026-12-05T04:43:25 | 演练脚本 | 重置场景，载入两个同号库与三条旧引用 |
| 2026-12-05T04:43:25 | 档案核对 | 江北 铜-007=青铜夔纹鼎；江南 铜-007=青铜凤纹尊 |
| 2026-12-05T04:43:25 | 管理员 沈知衡 | 合并确认 D-OLD-001 → WWDB-2026-0007 |
| 2026-12-05T04:43:25 | 馆员 林晚 | 旧版病害页提交新病害（江北 铜-007 青铜夔纹鼎） |
| 2026-12-05T04:43:25 | 馆员 林晚 | 受理完成 SL-20261205-001（台账 D-NEW-001） |
| 2026-12-05T04:43:25 | 管理员 沈知衡 | 合并确认 D-OLD-002 → WWDB-2026-0008 |
| 2026-12-05T04:43:25 | 管理员 沈知衡 | D-OLD-003 提交两馆消歧（不归任一馆） |
| 2026-12-05T04:43:25 | 系统 | 切换完成，回执 MIG-RCP-20261205-001 下发病害评估办理页 |
| 2026-12-05T04:43:25 | 病害评估 | D-OLD-003 开始评估被回执闸门阻断（待馆方消歧） |
| 2026-12-05T04:43:25 | 病害评估 | D-OLD-001 凭回执 MIG-RCP-20261205-001 开始评估（记录 #7） |
| 2026-12-05T04:43:25 | 管理员 沈知衡 | 执行回滚，快照 RB-SNAP-20261205-001；病害数据全部保留 |

## 步骤记录

### 步骤1 重置演练数据
> 两个同号旧库 + 三条旧引用恢复初始状态

### 步骤2 核对两座同号旧库
> 同一旧号「铜-007」在两个收藏单位对应不同实物，来源各自保留

### 步骤4 合并引用 + 同期旧版页提交新病害
> 线程并发：管理员确认 D-OLD-001 后放行馆员受理，随后继续合并 002/003

### 步骤5 切换数据库并出具病害引用迁移回执
> 两个同号库 + 三条旧引用（含同期受理）进入回执

### 步骤6 病害评估开始评估·读取回执闸门
> 消歧引用阻断；归档引用放行并镜像评估记录

### 步骤7 模拟切换回滚
> 切回旧标识路由、回执盖 rolled_back、落快照；台账不删数据

### 步骤8 从文物登记档案核对原名称
> 现档保留来源旧号与旧称；两个旧库快照原样可读

### 步骤9 病害评估·待核列表（回滚后）
> 查新增受理 D-NEW-001 与三条旧报告

### 步骤10 旧报告回查与现档跳转
> 按旧报告回查当时名称/编号，并能打开确认为同一件的现档

## 断言明细

| 结果 | 断言 | 说明 |
| --- | --- | --- |
| ✅ PASS | 后端健康检查通过 | {'ok': True, 'app': '文物修复保护档案系统', 'modules': 18} |
| ✅ PASS | 场景重置成功 | {'ok': True, 'added_canonical': [7, 8], 'state': {'phase': 'ready', 'identifier_mode': 'legacy', 'active_receipt_id': None, 'operator': None, 'updated_at': None, 'last_event': '演练数据就绪：两座同号旧库（铜-007）与三条 |
| ✅ PASS | 两件统一现档重新就位（id 7/8） | [7, 8] |
| ✅ PASS | 旧库来源恰为 2 个 | 实际 2 |
| ✅ PASS | 江北旧库存在 |  |
| ✅ PASS | 江南旧库存在 |  |
| ✅ PASS | 两库重用同一旧号「铜-007」 | 铜-007 / 铜-007 |
| ✅ PASS | 江北铜-007 原名称为青铜夔纹鼎 | 青铜夔纹鼎 |
| ✅ PASS | 江南铜-007 原名称为青铜凤纹尊 | 青铜凤纹尊 |
| ✅ PASS | 两库实物名称不同（同号不等于同一件） |  |
| ✅ PASS | 旧引用恰为三条 | 实际 3 |
| ✅ PASS | 三条引用编号 D-OLD-001/002/003 齐全 | {'D-OLD-003', 'D-OLD-002', 'D-OLD-001'} |
| ✅ PASS | D-OLD-001 保留江北旧称 | 铜-007 青铜夔纹鼎 |
| ✅ PASS | D-OLD-002 保留江南旧称 | 铜-007 青铜凤纹尊 |
| ✅ PASS | D-OLD-003 只留同号泛称且来源缺失 | 铜-007 青铜鼎 source=None |
| ✅ PASS | 江北现档 WWDB-2026-0007 就位 | id=7 |
| ✅ PASS | 江南现档 WWDB-2026-0008 就位 | id=8 |
| ✅ PASS | 管理员确认 D-OLD-001=江北现档 | 合并确认完成：D-OLD-001 已归档到现档 WWDB-2026-0007（青铜夔纹鼎）。 |
| ✅ PASS | 旧版页新病害受理成功 | 旧版病害请求已受理，受理号 SL-20261205-001；记录已进入病害评估待核列表，切换或回滚均不会丢失。 |
| ✅ PASS | 出具受理号 SL-日期-序号 | SL-20261205-001 |
| ✅ PASS | 新病害编号为 D-NEW-001 且状态已受理 | D-NEW-001 已受理 |
| ✅ PASS | 新病害带江北来源并随映射归档到 0007 现档 | source=SRC-JB resolution=archived canon=7 |
| ✅ PASS | 新病害同步落入病害评估模块记录 | damage_entry_id=6 |
| ✅ PASS | 管理员确认 D-OLD-002=江南现档 | 合并确认完成：D-OLD-002 已归档到现档 WWDB-2026-0008（青铜凤纹尊）。 |
| ✅ PASS | D-OLD-003 标记待馆方消歧 | D-OLD-003 已列入待馆方消歧，未归入任一收藏单位；回执将标注为 blocked。 |
| ✅ PASS | 消歧候选保留两个来源单位 | {'SRC-JB', 'SRC-JN'} |
| ✅ PASS | 消歧引用未绑定任何现档 | None |
| ✅ PASS | 切换成功并生成回执号 | 已切换数据库并生成病害引用迁移回执 MIG-RCP-20261205-001。 |
| ✅ PASS | 回执覆盖 3 条旧引用 | {'total_refs': 4, 'archived': 3, 'disambiguation': 1, 'pending': 0, 'legacy_references': 3, 'concurrent_intakes': 1} |
| ✅ PASS | 回执记录 1 条窗口新增受理 | {'total_refs': 4, 'archived': 3, 'disambiguation': 1, 'pending': 0, 'legacy_references': 3, 'concurrent_intakes': 1} |
| ✅ PASS | 回执结论：已归档 3（001/002/新） | {'total_refs': 4, 'archived': 3, 'disambiguation': 1, 'pending': 0, 'legacy_references': 3, 'concurrent_intakes': 1} |
| ✅ PASS | 回执结论：待消歧 1（003） | {'total_refs': 4, 'archived': 3, 'disambiguation': 1, 'pending': 0, 'legacy_references': 3, 'concurrent_intakes': 1} |
| ✅ PASS | 回执项 D-OLD-001=archived | {'D-OLD-001': 'archived', 'D-OLD-002': 'archived', 'D-OLD-003': 'disambiguation', 'D-NEW-001': 'archived'} |
| ✅ PASS | 回执项 D-OLD-002=archived | {'D-OLD-001': 'archived', 'D-OLD-002': 'archived', 'D-OLD-003': 'disambiguation', 'D-NEW-001': 'archived'} |
| ✅ PASS | 回执项 D-OLD-003=disambiguation | {'D-OLD-001': 'archived', 'D-OLD-002': 'archived', 'D-OLD-003': 'disambiguation', 'D-NEW-001': 'archived'} |
| ✅ PASS | 回执项 D-NEW-001=archived | {'D-OLD-001': 'archived', 'D-OLD-002': 'archived', 'D-OLD-003': 'disambiguation', 'D-NEW-001': 'archived'} |
| ✅ PASS | 状态为 switched 且路由 unified | {'phase': 'switched', 'identifier_mode': 'unified', 'active_receipt_id': 'MIG-RCP-20261205-001', 'operator': '管理员 沈知衡', 'updated_at': '2026-12-05T04:43:25', 'last_event': '数据库切换完成，回执 MIG-RCP-20261205-001 已下发病害评估：已归档 3、待馆方消歧 1、待合并 0。'} |
| ✅ PASS | 待消歧引用开始评估被阻断 | 病害引用迁移回执 MIG-RCP-20261205-001 判定 D-OLD-003 为「待馆方消歧」：旧号「铜-007」在两个收藏单位重复使用，报告当时填写的名称「青铜鼎」未能锁定实物（候选：江北市博物馆（SRC-JB 旧称青铜夔纹鼎）、江南市博物馆（SRC-JN 旧称青铜凤纹尊））。未确定实物的病害不可直接归给任一 |
| ✅ PASS | 阻断说明点名旧号/旧称与两个单位 | 病害引用迁移回执 MIG-RCP-20261205-001 判定 D-OLD-003 为「待馆方消歧」：旧号「铜-007」在两个收藏单位重复使用，报告当时填写的名称「青铜鼎」未能锁定实物（候选：江北市博物馆（SRC-JB 旧称青铜夔纹鼎）、江南市博物馆（SRC-JN 旧称青铜凤纹尊））。未确定实物的病害不可直接归给任一馆，须待馆方消歧后才能开始评估。 |
| ✅ PASS | 归档旧报告 D-OLD-001 可开始评估 | 已读取迁移回执 MIG-RCP-20261205-001：D-OLD-001 属已归档引用，已按现档「WWDB-2026-0007 青铜夔纹鼎」开始评估（评估记录 #7）。 |
| ✅ PASS | D-OLD-001 镜像评估记录已建立 | 7 |
| ✅ PASS | 归档旧报告 D-OLD-002 可开始评估 | 已读取迁移回执 MIG-RCP-20261205-001：D-OLD-002 属已归档引用，已按现档「WWDB-2026-0008 青铜凤纹尊」开始评估（评估记录 #8）。 |
| ✅ PASS | 同期新病害 D-NEW-001 可开始评估 | 已读取迁移回执 MIG-RCP-20261205-001：D-NEW-001 属已归档引用，已按现档「WWDB-2026-0007 青铜夔纹鼎」开始评估（评估记录 #6）。 |
| ✅ PASS | 通用病害评估动作接口对归档迁移记录放行 | 评估记录已开始评估 |
| ✅ PASS | 回滚接口成功 | 已模拟回滚（MIG-RCP-20261205-001）。原有病害与已受理新病害均保留可查，无需现场重报。 |
| ✅ PASS | 回滚快照文件已落盘 | /workspace/backend/runtime/rollback-snapshots/RB-SNAP-20261205-001.json |
| ✅ PASS | 回滚保留全部 4 条引用 | ['D-OLD-001', 'D-OLD-002', 'D-OLD-003', 'D-NEW-001'] |
| ✅ PASS | 回滚保留 3 条原有旧报告 |  |
| ✅ PASS | 回滚保留 1 条新增受理 | ['D-NEW-001'] |
| ✅ PASS | 回滚后 phase=rolled_back 且路由恢复 legacy | {'phase': 'rolled_back', 'identifier_mode': 'legacy', 'active_receipt_id': 'MIG-RCP-20261205-001', 'operator': '管理员 沈知衡', 'updated_at': '2026-12-05T04:43:25', 'last_event': '已模拟回滚 MIG-RCP-20261205-001：演练回滚：切换后回退旧标识路由，核验在途新病害与原有旧报告仍可查。；4 条病害引用（含 1 条同期新受理）全部可查。'} |
| ✅ PASS | 回执状态变为 rolled_back 且含回滚说明 | rolled_back |
| ✅ PASS | 快照内含 4 条引用台账 |  |
| ✅ PASS | 快照内含文物登记现档 |  |
| ✅ PASS | 文物登记中江北现档仍在 |  |
| ✅ PASS | 文物登记中江南现档仍在 |  |
| ✅ PASS | 江北现档可核对原旧号/旧称/来源库 | {'mapping_id': 'MAP-SRC-JB-铜-007', 'source_id': 'SRC-JB', 'unit_name': '江北市博物馆', 'legacy_db': '江北市博物馆旧藏品登记库（2016版）', 'legacy_artifact_id': 'JB-OLD-007', 'legacy_code': '铜-007', 'legacy_name': '青铜夔纹鼎', 'old_alias': '夔纹铜鼎'} |
| ✅ PASS | 现档详情接口可打开（前端「点开现档」目标） |  |
| ✅ PASS | 回滚后两旧库原名称原样可查 |  |
| ✅ PASS | 待核列表共 4 条（3 旧 + 1 新） | 实际 4 |
| ✅ PASS | 待核列表可见新增受理 D-NEW-001（已受理） | {'ledger_status': '已受理', 'ref_kind': 'switch_intake', 'resolution': 'archived'} |
| ✅ PASS | 新增受理在回滚后仍为归档可评估且有评估状态 | verdict=archived damage=评估中 |
| ✅ PASS | 待核列表可见旧报告 D-OLD-001（archived） | {'ref_kind': 'legacy_report', 'receipt_verdict': 'archived', 'resolution': 'archived'} |
| ✅ PASS | 待核列表可见旧报告 D-OLD-002（archived） | {'ref_kind': 'legacy_report', 'receipt_verdict': 'archived', 'resolution': 'archived'} |
| ✅ PASS | 待核列表可见旧报告 D-OLD-003（disambiguation） | {'ref_kind': 'legacy_report', 'receipt_verdict': 'disambiguation', 'resolution': 'disambiguation'} |
| ✅ PASS | 待核列表中 D-OLD-003 仍不可开始（gate_allowed=false） |  |
| ✅ PASS | D-OLD-003 回查原样保留当时编号/泛称 | 铜-007 青铜鼎 |
| ✅ PASS | D-OLD-003 回查无现档（未确定实物不归任一馆） |  |
| ✅ PASS | D-OLD-003 回查含两馆候选 |  |
| ✅ PASS | D-OLD-001 回查当时填写为 铜-007/青铜夔纹鼎 |  |
| ✅ PASS | D-OLD-001 可点开确认为同一件的现档 WWDB-2026-0007 | {'藏品编号': 'WWDB-2026-0007', '藏品名称': '青铜夔纹鼎', '收藏单位': '江北市博物馆'} |
| ✅ PASS | 新增受理回查保留旧版填写与受理号 | SL-20261205-001 铜-007 青铜夔纹鼎 |
| ✅ PASS | 新增受理挂接江北现档 |  |
| ✅ PASS | 病害评估通用列表可查新增受理记录 | ['D-NEW-001', 'D-OLD-001', 'D-OLD-002'] |
| ✅ PASS | 病害评估通用列表可查归档旧报告镜像 | ['D-NEW-001', 'D-OLD-001', 'D-OLD-002'] |
| ✅ PASS | 新增受理在病害评估列表中字段完整（关联藏品/病害/评估人） | {'关联藏品': '青铜夔纹鼎', '病害类型': '粉状锈扩散', '评估人': '林晚'} |
| ✅ PASS | 回滚后待消歧引用仍被闸门阻断 |  |
| ✅ PASS | 回滚后台账仍是 4 条引用（3 旧 + 1 新，无丢失） | 实际 4 |
