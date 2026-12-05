# 文物修复保护档案系统

文物修复师、检测分析师和保护规划师共同管理可移动文物的检测评估、修复方案和预防性保护记录，核验修复效果后按年度汇总保护成果报告。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/routers/migration.py 存量标识迁移与回执接口（/api/migration）
│   ├── app/migration_seed.py   两个同号旧库、三条旧引用、两件现档固定剧情
│   ├── app/services/<key>.py    每个模块独立领域逻辑（含 migration.py 迁移台账/回执/回滚闸门）
│   ├── app/services/base.py     共享服务骨架
│   ├── scripts/run_migration_scenario.py  端到端剧情演练（77 项断言，产出报告）
│   └── app/store.py          内存数据仓库与示例数据（SQLite 持久化）
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台（病害评估内嵌迁移待核面板）
│   ├── src/views/MigrationView.vue     标识迁移台（合并/消歧/切换/回滚/回执）
│   ├── src/views/LegacyIntakeView.vue   旧版病害登记页（窗口期同期受理）
│   ├── src/components/DamageMigrationPanel.vue  病害评估·迁移回执待核列表
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装（含 migration.ts）
│   └── vite.config.ts        dev server 配置（open: false）
├── ui-walkthrough/           真实浏览器走查结果与截图（25/25）
├── migration-scenario-report.md / .json  端到端演练核验报告（77/77）
├── .gitignore
├── Makefile
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 文物登记 | `artifact_register` | 藏品档案 | 藏品编号、藏品名称、年代 |
| 病害评估 | `damage_assess` | 评估记录 | 关联藏品、病害类型、病害程度 |
| 材料分析 | `material_analysis` | 分析报告 | 分析样品、分析方法、成分结果 |
| 修复方案 | `restore_plan` | 方案文档 | 关联藏品、修复目标、修复工艺 |
| 修复实施 | `restore_process` | 实施记录 | 关联方案、操作步骤、使用材料 |
| 修复验收 | `restore_accept` | 验收记录 | 关联方案、验收项目、验收标准 |
| 环境监控 | `env_monitor` | 环境记录 | 监测区域、温度、湿度 |
| 虫霉防治 | `pest_control` | 防治记录 | 监测区域、虫害种类、霉变程度 |
| 展览筹划 | `exhibit_plan` | 展览项目 | 展览名称、展览主题、借展文物 |
| 外借管理 | `loan_out` | 借展档案 | 藏品编号、借用单位、借展项目 |
| 运输记录 | `transport_record` | 运输档案 | 运输任务、文物清单、运输方式 |
| 保险管理 | `insurance_policy` | 保单档案 | 关联文物、保险公司、保险金额 |
| 数字化项目 | `digitize_project` | 采集任务 | 关联藏品、采集方式、分辨率 |
| 技艺培训 | `skill_training` | 培训记录 | 培训主题、培训对象、培训讲师 |
| 学术成果 | `research_pub` | 研究成果 | 成果标题、研究领域、作者 |
| 年度报告 | `annual_report` | 保护年报 | 报告年份、保护项目、完成数量 |
| 设备校准 | `equipment_calib` | 计量档案 | 设备名称、设备型号、校准参数 |
| 标准管理 | `standard_reg` | 标准文献 | 标准编号、标准名称、发布机构 |

## 存量藏品标识迁移演练（两个同号库 · 三条旧引用 · 迁移回执 · 回滚）

围绕「文物登记存量藏品标识迁移」提供了一套可点击、可接口回放的完整剧情，
覆盖旧称兼容、跨单位编号重用、引用合并消歧、切换回执、窗口期并发受理与切换回滚不丢数据。

### 固定剧情数据

两座互不相通的旧库重用了同一旧藏品号 `铜-007`，对应两件不同实物，来源各自保留：

| 来源旧库 | 收藏单位 | 旧号 | 报告当时旧称 | 迁入现档 |
| --- | --- | --- | --- | --- |
| `SRC-JB` 江北市博物馆旧藏品登记库（2016版） | 江北市博物馆 | `铜-007` | 青铜夔纹鼎（别名 夔纹铜鼎） | `WWDB-2026-0007` 青铜夔纹鼎（档案 id 7） |
| `SRC-JN` 江南市博物馆旧藏品登记库（2014版） | 江南市博物馆 | `铜-007` | 青铜凤纹尊（别名 凤纹铜尊） | `WWDB-2026-0008` 青铜凤纹尊（档案 id 8） |

三条旧病害引用原样保留报告当时填写的编号/名称（`migration_refs` 台账只追加、不被切换或回滚删除）：

| 引用 | 旧报告号 | 来源 | 当时填写 | 合并结论 |
| --- | --- | --- | --- | --- |
| `D-OLD-001` | JB-BG-2023-118 | 江北市博物馆 | `铜-007` 青铜夔纹鼎 | 管理员确认同一 → 已归档到 `WWDB-2026-0007` |
| `D-OLD-002` | JN-BG-2024-006 | 江南市博物馆 | `铜-007` 青铜凤纹尊 | 管理员确认同一 → 已归档到 `WWDB-2026-0008` |
| `D-OLD-003` | PQ-BG-2022-041 | 来源单位印章残损 | `铜-007` 青铜鼎（泛称） | 候选两馆 → **待馆方消歧，不归任一馆**，评估闸门阻断 |

管理员合并期间，馆员「林晚」在旧版页面为江北那件实物同期提交新病害
（受理号 `SL-YYYYMMDD-001`，台账 `D-NEW-001`，并镜像为 `damage_assess` 评估记录）。

### 页面与操作路径

- `/migration` **标识迁移台**：查看两个同号旧库与两件现档；对三条旧引用执行
  「确认同一现档」「标记待馆方消歧」「回查旧报告」；
  「切换数据库（生成回执）」生成《病害引用迁移回执》；「模拟回滚」切回旧标识路由并落快照；
  「重置演练场景」可反复回放。
- `/legacy-damage` **旧版病害登记页**：选择来源旧库实物（自动带出旧号/旧称）提交病害请求，
  即时出具受理号并显示迁移挂接状态。
- `/damage_assess` **病害评估**：顶部「病害引用迁移回执 · 待核列表」读取最新回执，
  逐行给出已归档/待馆方消歧结论；「开始评估」对消歧引用返回阻断说明，
  对归档引用放行并镜像/推进评估记录；「回查旧报告」弹窗原样展示当时填写字段，
  「打开现档」跳转 `/artifact_register?focus=<id>` 并弹出现档详情（含迁移来源旧号旧称）。
- `/artifact_register` **文物登记**：`WWDB-2026-0007/0008` 两条现档保留
  `migration` 来源信息（来源库、旧号、旧称、单位），行内「查看档案」或 `?focus=` 可核对原名称。

### 后端接口（前缀 `/api/migration`）

`GET /state` · `GET /sources` · `GET /refs` · `GET /receipt?id=` · `GET /worklist`
（病害评估待核列表，含回执结论与可否评估）· `GET /reports/{ref_id}`（旧报告回查+现档）
· `GET /current-artifacts` · `GET /audit` · `GET /snapshots`；

`POST /merge/resolve`（确认旧引用↔现档同一映射，并联动同期同来源受理）·
`POST /merge/disambiguate`（列两馆候选、不挂现档）·
`POST /legacy-intake`（旧版页受理，写台账+病害评估镜像）·
`POST /switch`（用两个同号库与三条旧引用生成回执）·
`POST /rollback`（状态回滚+JSON 快照，保留全部病害）·
`POST /refs/{ref_id}/start-assessment`（读回执的评估闸门）·
`POST /reset`（恢复固定剧情起点）。

通用动作接口 `POST /api/damage_assess/{id}/actions` 的「开始评估」也对带
`migration_ref_id` 的记录执行同一回执闸门。

### 一键回放验收

后端启动后（`make backend` 或 `cd backend && ./run.sh`），另开终端执行：

```bash
make scenario
# 或：python3 backend/scripts/run_migration_scenario.py --base-url http://127.0.0.1:8000 --report-dir .
```

脚本用标准库实现，内含线程并发（管理员合并与旧版页同期受理交错），
依次完成：重置 → 核对两个同号库原名称 → 三条旧引用合并/消歧 → 同期新病害受理 →
切换出回执 → 评估闸门（阻断 003、放行 001/002/新受理）→ 回滚+快照 →
回滚后从文物登记档案核对原名 → 病害评估待核列表核对新增受理与旧报告 →
旧报告回查与现档跳转。产物：

- `migration-scenario-report.md` / `migration-scenario-report.json`：77 项断言全部通过的核验报告；
- `backend/runtime/rollback-snapshots/RB-SNAP-*.json`：回滚前全量快照；
- `ui-walkthrough/`：真实浏览器（Playwright + Chromium）按页面 testid 走查的
  `result.json`（25/25 通过、无控制台错误）与各步骤截图。

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
