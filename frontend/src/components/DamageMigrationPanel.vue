<template>
  <section class="migration-panel" data-testid="damage-migration-panel">
    <header class="mp-head">
      <div>
        <h3>病害引用迁移回执 · 待核列表</h3>
        <p class="mp-sub">
          开始评估前读取迁移回执：<strong class="ok-text">已归档</strong>引用可继续评估；
          <strong class="warn-text">待馆方消歧</strong>引用在收藏单位确认实物归属前不能开始，也不会归入任一馆。
        </p>
      </div>
      <button class="btn" data-testid="read-migration-receipt" type="button" :disabled="loading" @click="reload">
        {{ loading ? '读取中…' : '读取迁移回执' }}
      </button>
    </header>

    <div v-if="loadError" class="mp-error" role="alert">
      迁移回执读取失败：{{ loadError }}
      <button class="link" type="button" @click="reload">重试</button>
    </div>

    <div v-else class="receipt-banner" :data-phase="receipt?.phase ?? state?.phase ?? 'none'" data-testid="damage-receipt-banner">
      <template v-if="receipt">
        <span class="rb-id" data-testid="damage-receipt-id">回执号 {{ receipt.receipt_id }}</span>
        <span :class="['rb-phase', phaseClass(receipt.phase)]" data-testid="damage-receipt-phase">{{ phaseLabel(receipt.phase) }}</span>
        <span class="rb-counts" data-testid="damage-receipt-counts">
          共 {{ receipt.summary.total_refs }} 条引用：已归档 {{ receipt.summary.archived }} ｜
          待馆方消歧 {{ receipt.summary.disambiguation }} ｜ 待合并 {{ receipt.summary.pending }}
          （旧报告 {{ receipt.summary.legacy_references }}，切换窗口新增受理 {{ receipt.summary.concurrent_intakes }}）
        </span>
        <span v-if="receipt.rollback" class="rb-rollback" data-testid="damage-receipt-rollback">
          已于 {{ receipt.rollback.rolled_back_at }} 回滚：{{ receipt.rollback.reason }}
          ；旧报告与新受理均保留（{{ receipt.rollback.preserved_ref_ids.length }} 条）
        </span>
      </template>
      <template v-else>
        <span class="rb-id">尚未生成切换回执</span>
        <span class="rb-counts">管理员在「标识迁移」台完成合并并切换后，此处会显示回执结论。</span>
      </template>
    </div>

    <div class="table-scroll mp-table-wrap">
      <table class="data-table" data-testid="damage-worklist">
        <thead>
          <tr>
            <th>旧报告 / 受理号</th>
            <th>来源单位</th>
            <th>当时填写编号</th>
            <th>当时填写名称（旧称）</th>
            <th>病害</th>
            <th>回执结论</th>
            <th>评估状态</th>
            <th>办理操作</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="row in items"
            :key="row.ref_id"
            :data-testid="`worklist-row-${row.ref_id}`"
            :data-resolution="row.resolution"
          >
            <td>
              <strong>{{ row.report_no }}</strong>
              <div class="muted small">{{ row.ref_kind === 'switch_intake' ? '旧版页同期新增受理' : '历史旧报告' }}</div>
            </td>
            <td>
              <span v-if="row.unit_name">{{ row.unit_name }}</span>
              <span v-else class="warn-text">来源单位缺失</span>
              <div class="muted small">{{ row.source_name }}</div>
            </td>
            <td><code class="legacy-code" :data-testid="`worklist-code-${row.ref_id}`">{{ row.code_as_written }}</code></td>
            <td>
              <span :data-testid="`worklist-name-${row.ref_id}`">{{ row.name_as_written }}</span>
              <div v-if="row.canonical_name && row.resolution === 'archived'" class="muted small">
                现档：{{ row.canonical_code }} {{ row.canonical_name }}
              </div>
            </td>
            <td>{{ row.disease_type }}<span class="muted"> / {{ row.disease_level }}</span></td>
            <td>
              <span :class="['badge', verdictClass(row)]" :data-testid="`worklist-verdict-${row.ref_id}`">
                {{ verdictLabel(row) }}
              </span>
              <div v-if="row.resolution === 'disambiguation' && row.disambiguation" class="candidate-line" data-testid="worklist-candidates">
                候选：{{ row.disambiguation.candidates.map((c) => c.unit_name).join('、') }}
              </div>
            </td>
            <td>{{ row.damage_status ?? '未建评估记录' }}</td>
            <td class="row-actions">
              <button class="link" type="button" :data-testid="`worklist-report-${row.ref_id}`" @click="openReport(row.ref_id)">
                回查旧报告
              </button>
              <button
                v-if="row.canonical_artifact_id"
                class="link"
                type="button"
                :data-testid="`worklist-open-current-${row.ref_id}`"
                @click="openCurrent(row.canonical_artifact_id!)"
              >
                打开现档
              </button>
              <button
                class="link primary-link"
                type="button"
                :data-testid="`worklist-start-${row.ref_id}`"
                :disabled="startingId === row.ref_id"
                @click="start(row)"
              >
                {{ startingId === row.ref_id ? '读取回执中…' : '开始评估' }}
              </button>
              <div v-if="messages[row.ref_id]" :class="['row-msg', messages[row.ref_id].ok ? 'ok-text' : 'error-text']" :data-testid="`worklist-start-msg-${row.ref_id}`">
                {{ messages[row.ref_id].text }}
              </div>
            </td>
          </tr>
          <tr v-if="!items.length">
            <td colspan="8" class="empty-state">暂无迁移病害引用</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 旧报告回查弹窗：原样展示当时填写的编号/名称，并可点开确认同一的现档 -->
    <div v-if="report" class="modal-backdrop" data-testid="worklist-report-modal" @click.self="report = null">
      <div class="modal report-modal" role="dialog" aria-label="旧病害报告回查">
        <h3>旧报告回查 · {{ report.ref.report_no }}</h3>
        <div class="raw-block" data-testid="wr-raw-block">
          <p class="raw-title">报告当时填写（原样保留，不被新标识覆盖）</p>
          <dl class="raw-grid">
            <dt>藏品编号</dt>
            <dd><code data-testid="wr-raw-code">{{ report.ref.code_as_written }}</code></dd>
            <dt>藏品名称 / 旧称</dt>
            <dd data-testid="wr-raw-name">{{ report.ref.name_as_written }}</dd>
            <dt>病害</dt>
            <dd>{{ report.ref.disease_type }}（{{ report.ref.disease_level }}）{{ report.ref.disease_part ? `｜部位：${report.ref.disease_part}` : '' }}</dd>
            <dt>填写人 / 日期</dt>
            <dd>{{ report.ref.assessor }} ｜ {{ report.ref.reported_at }}</dd>
            <dt>报告原文备注</dt>
            <dd>{{ report.ref.report_note }}</dd>
          </dl>
        </div>

        <div v-if="report.source" class="src-block">
          <strong>来源旧库：</strong>{{ report.source.unit_name }} · {{ report.source.db_name }}
          <div class="muted small">
            旧库登记实物：{{ report.source.records[0]?.raw_code }} ＝ {{ report.source.records[0]?.raw_name }}
            <template v-if="report.source.records[0]?.old_alias">（旧称 {{ report.source.records[0].old_alias }}）</template>
          </div>
        </div>

        <div v-if="report.ref.disambiguation" class="dis-block" data-testid="wr-disambiguation">
          <strong class="warn-text">待馆方消歧：</strong>{{ report.ref.disambiguation.reason }}
          <ul>
            <li v-for="c in report.ref.disambiguation.candidates" :key="c.source_id">
              候选来源：{{ c.unit_name }}（{{ c.source_id }}）旧号 {{ c.legacy_code }} 对应「{{ c.legacy_name }}」
            </li>
          </ul>
          <p class="muted small">消歧状态：{{ report.ref.disambiguation.status }}；在馆方确认前，该病害不归入任一馆。</p>
        </div>

        <div v-if="report.current_artifact" class="cur-block" data-testid="wr-current-block">
          <strong>已确认为同一件的现档：</strong>
          {{ report.current_artifact['藏品编号'] }} ｜ {{ report.current_artifact['藏品名称'] }} ｜
          {{ report.current_artifact['收藏单位'] }} ｜ 状态：{{ report.current_artifact.status }}
          <div class="page-actions">
            <button class="btn primary" type="button" data-testid="wr-open-current" @click="openCurrent(Number(report.current_artifact?.id))">
              点开文物登记现档
            </button>
          </div>
        </div>
        <div v-else-if="report.ref.resolution === 'disambiguation'" class="cur-block blocked">
          尚未确认同一现档：需两个收藏单位完成消歧后再挂接。
        </div>

        <div class="page-actions">
          <button class="btn" type="button" data-testid="wr-close" @click="report = null">关闭</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { migrationApi, type MigrationRef, type MigrationReceipt, type MigrationState, type ReportDetail } from '@/api/migration'

const router = useRouter()
const items = ref<MigrationRef[]>([])
const receipt = ref<MigrationReceipt | null>(null)
const state = ref<MigrationState | null>(null)
const loading = ref(false)
const loadError = ref('')
const startingId = ref<string | null>(null)
const messages = ref<Record<string, { ok: boolean; text: string }>>({})
const report = ref<ReportDetail | null>(null)

function phaseLabel(phase: string): string {
  if (phase === 'switched') return '已切换 · 回执生效'
  if (phase === 'rolled_back') return '已回滚 · 台账保留'
  return '未切换'
}
function phaseClass(phase: string): string {
  if (phase === 'switched') return 'phase-on'
  if (phase === 'rolled_back') return 'phase-rollback'
  return 'phase-idle'
}
function verdictLabel(row: MigrationRef): string {
  const verdict = row.receipt_verdict ?? row.resolution
  if (verdict === 'archived') return '已归档 · 可评估'
  if (verdict === 'disambiguation') return '待馆方消歧'
  if (row.ref_kind === 'switch_intake' && row.ledger_status === '已受理') return '新增受理 · 待合并'
  return '待合并归档'
}
function verdictClass(row: MigrationRef): string {
  const verdict = row.receipt_verdict ?? row.resolution
  if (verdict === 'archived') return 'badge-ok'
  if (verdict === 'disambiguation') return 'badge-warn'
  return 'badge-muted'
}

async function reload() {
  loading.value = true
  loadError.value = ''
  try {
    const data = await migrationApi.worklist()
    items.value = data.items
    receipt.value = data.receipt
    state.value = data.state
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '回执读取失败'
  } finally {
    loading.value = false
  }
}

async function openReport(refId: string) {
  try {
    report.value = await migrationApi.report(refId)
  } catch (error) {
    messages.value[refId] = { ok: false, text: error instanceof Error ? error.message : '旧报告读取失败' }
  }
}

function openCurrent(artifactId: number) {
  report.value = null
  void router.push({ path: '/artifact_register', query: { focus: String(artifactId) } })
}

async function start(row: MigrationRef) {
  startingId.value = row.ref_id
  messages.value[row.ref_id] = { ok: true, text: '正在读取迁移回执…' }
  try {
    const result = await migrationApi.startAssessment(row.ref_id, '评估人（病害评估办理页）')
    messages.value[row.ref_id] = { ok: Boolean(result.ok), text: result.message }
    await reload()
  } catch (error) {
    messages.value[row.ref_id] = { ok: false, text: error instanceof Error ? error.message : '开始评估失败' }
  } finally {
    startingId.value = null
  }
}

onMounted(reload)
</script>

<style scoped>
.migration-panel {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 16px 18px;
  margin: 18px 0 22px;
  border-left: 5px solid #b08a3e;
}
.mp-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; }
.mp-head h3 { margin: 0 0 6px; font-size: 18px; color: #193e32; }
.mp-sub { margin: 0; font-size: 13px; color: var(--muted); max-width: 760px; line-height: 1.7; }
.ok-text { color: #15803d; }
.warn-text { color: #b45309; }
.mp-error { color: #b42318; font-size: 13px; margin-top: 10px; }
.receipt-banner {
  margin: 12px 0;
  padding: 10px 14px;
  border-radius: 8px;
  background: #f3f7f2;
  border: 1px solid #cfdbd5;
  display: flex;
  flex-wrap: wrap;
  gap: 8px 14px;
  align-items: center;
  font-size: 13px;
}
.receipt-banner[data-phase='switched'] { background: #ecfdf3; border-color: #a7f3d0; }
.receipt-banner[data-phase='rolled_back'] { background: #fff7ed; border-color: #fed7aa; }
.rb-id { font-weight: 700; color: #193e32; font-family: 'IBM Plex Mono', monospace; }
.rb-phase { padding: 2px 10px; border-radius: 999px; font-size: 12px; font-weight: 700; }
.phase-on { background: #16a34a; color: #fff; }
.phase-rollback { background: #ea580c; color: #fff; }
.phase-idle { background: #e5e7eb; color: #4b5563; }
.rb-counts { color: #335044; }
.rb-rollback { flex-basis: 100%; color: #9a3412; }
.mp-table-wrap { max-height: 520px; }
.small { font-size: 12px; }
.muted { color: var(--muted); }
.legacy-code {
  background: #f1f5f9;
  border: 1px solid #dbe3ec;
  border-radius: 4px;
  padding: 1px 6px;
  font-family: 'IBM Plex Mono', monospace;
  font-size: 12px;
}
.badge { display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 12px; white-space: nowrap; }
.badge-ok { background: #dcfce7; color: #166534; }
.badge-warn { background: #fef3c7; color: #92400e; }
.badge-muted { background: #e5e7eb; color: #4b5563; }
.candidate-line { font-size: 12px; color: #92400e; margin-top: 4px; line-height: 1.5; }
.primary-link { color: #175849; font-weight: 700; }
.row-msg { font-size: 12px; margin-top: 4px; max-width: 260px; line-height: 1.5; }
.report-modal { width: min(720px, 100%); }
.raw-block { background: #f8faf7; border: 1px dashed #9eafa4; border-radius: 8px; padding: 12px 14px; margin: 10px 0; }
.raw-title { margin: 0 0 8px; font-weight: 700; color: #175849; font-size: 13px; }
.raw-grid { display: grid; grid-template-columns: 110px 1fr; gap: 6px 12px; margin: 0; font-size: 13px; }
.raw-grid dt { color: var(--muted); }
.raw-grid dd { margin: 0; }
.raw-grid code { font-family: 'IBM Plex Mono', monospace; background: #eef2f0; padding: 1px 6px; border-radius: 4px; }
.src-block, .cur-block, .dis-block { border-radius: 8px; padding: 10px 12px; margin: 10px 0; font-size: 13px; line-height: 1.7; }
.src-block { background: #f0f4f8; border: 1px solid #d8e2ec; }
.cur-block { background: #ecfdf3; border: 1px solid #a7f3d0; }
.cur-block.blocked { background: #fef2f2; border-color: #fecaca; color: #991b1b; }
.dis-block { background: #fffbeb; border: 1px solid #fde68a; }
.dis-block ul { margin: 6px 0 0; padding-left: 18px; }
</style>
