<template>
  <section class="page migration-page" data-module="migration">
    <header class="page-head">
      <div>
        <h2>存量藏品标识迁移台</h2>
        <p class="page-desc">
          迁移文物登记的存量藏品标识，兼容旧称与不同单位重用的编号；
          合并三条旧病害引用并出具《病害引用迁移回执》，供病害评估办理页读取。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn" data-testid="reset-scenario" type="button" :disabled="busy !== null" @click="doReset">
          重置演练场景
        </button>
        <button class="btn warn-btn" data-testid="rollback-db" type="button" :disabled="busy !== null" @click="openRollback">
          模拟回滚
        </button>
        <button class="btn primary" data-testid="switch-db" type="button" :disabled="busy !== null" @click="doSwitch">
          {{ busy === 'switch' ? '切换中…' : '切换数据库（生成回执）' }}
        </button>
      </div>
    </header>

    <p v-if="notice" :class="['notice', notice.ok ? 'notice-ok' : 'notice-err']" role="status" data-testid="migration-notice">
      {{ notice.text }}
      <button class="link" type="button" @click="notice = null">知道了</button>
    </p>

    <!-- 切换状态横幅 -->
    <div class="phase-strip" :data-phase="state?.phase ?? 'ready'" data-testid="migration-phase-banner">
      <div class="phase-main">
        <span class="phase-label" data-testid="migration-phase">{{ phaseLabel(state?.phase ?? 'ready') }}</span>
        <span class="phase-mode">标识路由：{{ state?.identifier_mode === 'unified' ? '统一新号' : '旧标识（旧号/旧称兼容）' }}</span>
      </div>
      <p class="phase-event" data-testid="migration-last-event">{{ state?.last_event }}</p>
      <div v-if="receipt" class="phase-receipt">
        <button class="link" type="button" data-testid="view-receipt" @click="receiptModal = true">
          查看回执 {{ receipt.receipt_id }}（{{ receipt.phase === 'rolled_back' ? '已回滚' : '生效中' }}）
        </button>
      </div>
    </div>

    <!-- 回执摘要卡 -->
    <div v-if="receipt" class="receipt-card" data-testid="migration-receipt">
      <div class="rc-head">
        <h3>病害引用迁移回执</h3>
        <span :class="['badge', receipt.phase === 'switched' ? 'badge-ok' : 'badge-warn']" data-testid="receipt-phase">
          {{ receipt.phase === 'switched' ? '已切换' : '已回滚' }}
        </span>
      </div>
      <dl class="rc-meta">
        <dt>回执号</dt><dd><code data-testid="receipt-id">{{ receipt.receipt_id }}</code></dd>
        <dt>批次</dt><dd>{{ receipt.batch_no }}</dd>
        <dt>出具时间</dt><dd>{{ receipt.created_at }}</dd>
        <dt>经办人</dt><dd>{{ receipt.operator }}</dd>
      </dl>
      <div class="rc-counts" data-testid="receipt-counts">
        <article><strong>{{ receipt.summary.legacy_references }}</strong><span>旧引用</span></article>
        <article><strong class="ok-text">{{ receipt.summary.archived }}</strong><span>已归档</span></article>
        <article><strong class="warn-text">{{ receipt.summary.disambiguation }}</strong><span>待馆方消歧</span></article>
        <article><strong>{{ receipt.summary.concurrent_intakes }}</strong><span>窗口新增受理</span></article>
      </div>
      <p class="rc-note">{{ receipt.note }}</p>
      <div v-if="receipt.rollback" class="rollback-box" data-testid="receipt-rollback-info">
        <strong>回滚记录：</strong>{{ receipt.rollback.rolled_back_at }} 由 {{ receipt.rollback.operator }} 回滚；
        原因：{{ receipt.rollback.reason }}。快照 {{ receipt.rollback.snapshot_id }} 已留存。
        <br />保留引用：{{ receipt.rollback.preserved_ref_ids.join('、') }}；
        保留迁移病害记录：#{{ receipt.rollback.preserved_damage_entry_ids.join('、#') }}。
      </div>
    </div>

    <!-- 两个同号旧库 -->
    <section class="block" data-testid="legacy-sources">
      <div class="block-head">
        <h3>两座同号旧库</h3>
        <p class="block-hint">
          同一旧藏品号 <code>铜-007</code> 在两座收藏单位旧库重复使用，对应两件不同实物；
          迁移保留各自来源，不互相覆盖。
        </p>
      </div>
      <div class="source-grid">
        <article v-for="src in sources" :key="src.source_id" class="source-card" :data-testid="`source-card-${src.source_id}`">
          <header>
            <span class="src-unit">{{ src.unit_name }}</span>
            <span class="tag">{{ src.source_id }}</span>
          </header>
          <h4>{{ src.db_name }}</h4>
          <p class="muted small">库代码 {{ src.db_code }} ｜ {{ src.ledger_name }}</p>
          <table class="inner-table" :data-testid="`source-records-${src.source_id}`">
            <thead><tr><th>旧藏品号</th><th>当时名称</th><th>年代/质地</th><th>级别</th></tr></thead>
            <tbody>
              <tr v-for="rec in src.records" :key="rec.legacy_artifact_id" :data-testid="`source-record-${src.source_id}-${rec.raw_code}`">
                <td><code class="legacy-code">{{ rec.raw_code }}</code></td>
                <td>
                  <strong>{{ rec.raw_name }}</strong>
                  <div class="muted small">旧称/别名：{{ rec.old_alias }}</div>
                </td>
                <td>{{ rec.era }}<br /><span class="muted small">{{ rec.material }}</span></td>
                <td>{{ rec.level }}</td>
              </tr>
            </tbody>
          </table>
          <p class="src-note">{{ src.records[0]?.source_note }}</p>
        </article>
      </div>
    </section>

    <!-- 统一现档 -->
    <section class="block" data-testid="current-archives-section">
      <div class="block-head">
        <h3>迁入文物登记的统一现档</h3>
        <p class="block-hint">管理员确认「旧引用 → 现档」为同一件后，病害报告即可点开此处档案。</p>
      </div>
      <div class="table-scroll">
        <table class="data-table" data-testid="current-archives">
          <thead><tr><th>现档编号</th><th>现档名称</th><th>收藏单位</th><th>来源旧号</th><th>来源旧称</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="art in currentArtifacts" :key="String(art.id)" :data-testid="`current-archive-row-${art.id}`">
              <td><code>{{ art['藏品编号'] }}</code></td>
              <td>{{ art['藏品名称'] }}</td>
              <td>{{ art['收藏单位'] }}</td>
              <td><code>{{ migMeta(art).legacy_code ?? '—' }}</code></td>
              <td>{{ migMeta(art).legacy_name ?? '—' }}</td>
              <td>
                <button class="link" type="button" :data-testid="`open-archive-${art.id}`" @click="openArchive(Number(art.id))">
                  打开文物登记档案
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- 三条旧引用 + 合并操作 -->
    <section class="block" data-testid="ref-list-section">
      <div class="block-head">
        <h3>三条旧病害引用（保留不同来源旧称）</h3>
        <p class="block-hint">
          合并引用期间，馆员可在
          <RouterLink class="link" to="/legacy-damage">旧版病害登记页</RouterLink>
          为其中一个实物同期提交新病害，受理记录同样进入本台账与回执。
        </p>
      </div>
      <div class="table-scroll">
        <table class="data-table" data-testid="ref-list">
          <thead>
            <tr>
              <th>旧报告号</th><th>来源单位</th><th>当时填写编号</th><th>当时填写名称</th>
              <th>病害</th><th>合并状态</th><th>挂接现档</th><th>合并操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in refs" :key="row.ref_id" :data-testid="`ref-row-${row.ref_id}`" :data-resolution="row.resolution">
              <td>
                <strong>{{ row.report_no }}</strong>
                <div class="muted small">{{ row.ref_kind === 'switch_intake' ? '切换窗口新增受理' : '历史旧报告' }}｜{{ row.assessor }}｜{{ row.reported_at }}</div>
              </td>
              <td>
                <span v-if="row.unit_name">{{ row.unit_name }}</span>
                <span v-else class="warn-text">来源缺失/残损</span>
                <div class="muted small">{{ row.source_name }}</div>
              </td>
              <td><code class="legacy-code" :data-testid="`ref-code-${row.ref_id}`">{{ row.code_as_written }}</code></td>
              <td><span :data-testid="`ref-name-${row.ref_id}`">{{ row.name_as_written }}</span></td>
              <td>{{ row.disease_type }} / {{ row.disease_level }}</td>
              <td>
                <span :class="['badge', refBadgeClass(row)]" :data-testid="`ref-status-${row.ref_id}`">{{ refStatusLabel(row) }}</span>
                <div v-if="row.resolution === 'disambiguation' && row.disambiguation" class="candidate-line" data-testid="ref-candidates">
                  候选来源：{{ row.disambiguation.candidates.map((c) => c.unit_name).join('、') }}
                </div>
              </td>
              <td>
                <span v-if="row.canonical_code">{{ row.canonical_code }}<br /><span class="muted small">{{ row.canonical_name }}</span></span>
                <span v-else>—</span>
              </td>
              <td class="row-actions">
                <button class="link" type="button" :data-testid="`report-btn-${row.ref_id}`" @click="openReport(row)">回查旧报告</button>
                <button
                  v-if="row.resolution === 'pending' && row.source_id"
                  class="link primary-link"
                  type="button"
                  :data-testid="`resolve-btn-${row.ref_id}`"
                  @click="openResolve(row)"
                >确认同一现档</button>
                <button
                  v-if="row.resolution === 'pending' && !row.source_id"
                  class="link warn-link"
                  type="button"
                  :data-testid="`disambiguate-btn-${row.ref_id}`"
                  @click="openDisambiguate(row)"
                >标记待馆方消歧</button>
                <button
                  v-if="row.resolution === 'disambiguation'"
                  class="link warn-link"
                  type="button"
                  :data-testid="`disambiguate-view-${row.ref_id}`"
                  @click="openReport(row)"
                >查看消歧候选</button>
                <button
                  v-if="row.canonical_artifact_id"
                  class="link"
                  type="button"
                  :data-testid="`open-current-btn-${row.ref_id}`"
                  @click="openArchive(Number(row.canonical_artifact_id))"
                >打开现档</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- 审计流水 -->
    <section class="block">
      <div class="block-head"><h3>迁移操作流水</h3></div>
      <ol class="audit-list" data-testid="migration-audit">
        <li v-for="(log, idx) in audit" :key="idx">
          <time>{{ log.at }}</time><span class="audit-actor">{{ log.actor }}</span>
          <span class="audit-action">{{ actionLabel(log.action) }}</span>
          <span class="audit-detail">{{ log.detail }}</span>
        </li>
      </ol>
    </section>

    <!-- 合并确认弹窗 -->
    <div v-if="mergeTarget" class="modal-backdrop" data-testid="merge-modal" @click.self="mergeTarget = null">
      <form class="modal" @submit.prevent="confirmResolve">
        <h3>确认旧引用与现档为同一件</h3>
        <p class="modal-context">
          {{ mergeTarget.ref_id }} ｜ 报告填写 <code>{{ mergeTarget.code_as_written }}</code>
          「{{ mergeTarget.name_as_written }}」｜ 来源：{{ mergeTarget.unit_name ?? '来源缺失' }}
        </p>
        <label class="create-field">
          <span>对应文物登记现档</span>
          <select v-model.number="mergeCanonicalId" data-testid="merge-canonical-select" required>
            <option v-for="art in currentArtifacts" :key="String(art.id)" :value="Number(art.id)">
              {{ art['藏品编号'] }} ｜ {{ art['藏品名称'] }} ｜ {{ art['收藏单位'] }}
            </option>
          </select>
        </label>
        <label class="create-field">
          <span>合并核对说明</span>
          <input v-model="mergeNote" data-testid="merge-note" placeholder="核对实物、旧账、照片后确认同一" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="mergeTarget = null">取消</button>
          <button class="btn primary" type="submit" data-testid="resolve-confirm" :disabled="busy === 'resolve'">
            {{ busy === 'resolve' ? '提交中…' : '确认合并并归档' }}
          </button>
        </div>
      </form>
    </div>

    <!-- 消歧弹窗 -->
    <div v-if="disTarget" class="modal-backdrop" data-testid="disambiguate-modal" @click.self="disTarget = null">
      <form class="modal" @submit.prevent="confirmDisambiguate">
        <h3>标记待馆方消歧</h3>
        <p class="modal-context">
          {{ disTarget.ref_id }} 只填写了同号 <code>{{ disTarget.code_as_written }}</code> 与泛称「{{ disTarget.name_as_written }}」，
          两座旧库各有一件实物。标记后<strong>不会归入任一馆</strong>，病害评估将被回执闸门阻断。
        </p>
        <label class="create-field">
          <span>消歧说明 / 发往馆方的核对请求</span>
          <textarea v-model="disReason" rows="4" data-testid="disambiguate-reason"></textarea>
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="disTarget = null">取消</button>
          <button class="btn primary" type="submit" data-testid="disambiguate-confirm" :disabled="busy === 'dis'">
            {{ busy === 'dis' ? '提交中…' : '提交馆方消歧' }}
          </button>
        </div>
      </form>
    </div>

    <!-- 回滚弹窗 -->
    <div v-if="rollbackOpen" class="modal-backdrop" data-testid="rollback-modal" @click.self="rollbackOpen = false">
      <form class="modal" @submit.prevent="confirmRollback">
        <h3>模拟本次切换回滚</h3>
        <p class="modal-context">
          回滚把标识路由切回旧标识并给回执加盖「已回滚」，同时留存完整快照；
          <strong>已受理的新病害与原有三条旧报告仍可在病害评估待核列表查询，不要求现场重报。</strong>
        </p>
        <label class="create-field">
          <span>回滚原因</span>
          <textarea v-model="rollbackReason" rows="3" data-testid="rollback-reason"></textarea>
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="rollbackOpen = false">取消</button>
          <button class="btn warn-btn" type="submit" data-testid="rollback-confirm" :disabled="busy === 'rollback'">
            {{ busy === 'rollback' ? '回滚中…' : '确认回滚' }}
          </button>
        </div>
      </form>
    </div>

    <!-- 回执明细弹窗 -->
    <div v-if="receiptModal && receipt" class="modal-backdrop" data-testid="receipt-modal" @click.self="receiptModal = false">
      <div class="modal wide-modal" role="dialog" aria-label="迁移回执明细">
        <h3>回执明细 · {{ receipt.receipt_id }}</h3>
        <p class="muted small">{{ receipt.title }} ｜ {{ receipt.created_at }} ｜ {{ receipt.operator }} ｜ 状态：{{ receipt.phase }}</p>
        <div class="table-scroll">
          <table class="data-table" data-testid="receipt-items">
            <thead><tr><th>回执项</th><th>引用</th><th>来源</th><th>当时编号/名称</th><th>结论</th><th>现档</th></tr></thead>
            <tbody>
              <tr v-for="item in receipt.items" :key="item.item_id" :data-testid="`receipt-item-${item.ref_id}`">
                <td><code class="small">{{ item.item_id }}</code></td>
                <td>{{ item.ref_id }}<div class="muted small">{{ item.report_no }}</div></td>
                <td>{{ item.unit_name ?? '来源缺失' }}</td>
                <td><code>{{ item.code_as_written }}</code> ｜ {{ item.name_as_written }}</td>
                <td><span :class="['badge', item.resolution === 'archived' ? 'badge-ok' : 'badge-warn']">
                  {{ item.resolution === 'archived' ? '已归档（可评估）' : '待馆方消歧（阻断）' }}
                </span></td>
                <td>{{ item.canonical_code ? `${item.canonical_code} ${item.canonical_name}` : '—' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="page-actions">
          <button class="btn primary" type="button" data-testid="receipt-goto-damage" @click="goDamage">前往病害评估待核列表</button>
          <button class="btn" type="button" data-testid="receipt-close" @click="receiptModal = false">关闭</button>
        </div>
      </div>
    </div>

    <!-- 旧报告回查弹窗 -->
    <div v-if="reportDetail" class="modal-backdrop" data-testid="migration-report-modal" @click.self="reportDetail = null">
      <div class="modal" role="dialog" aria-label="旧报告回查">
        <h3>旧报告回查 · {{ reportDetail.ref.report_no }}</h3>
        <div class="raw-block">
          <p class="raw-title">病害当时填写的藏品名称或编号（原样回查）</p>
          <dl class="raw-grid">
            <dt>藏品编号</dt><dd><code data-testid="mrp-raw-code">{{ reportDetail.ref.code_as_written }}</code></dd>
            <dt>藏品名称</dt><dd data-testid="mrp-raw-name">{{ reportDetail.ref.name_as_written }}</dd>
            <dt>来源单位</dt><dd>{{ reportDetail.ref.unit_name ?? '来源单位缺失' }}（{{ reportDetail.ref.source_name }}）</dd>
            <dt>病害</dt><dd>{{ reportDetail.ref.disease_type }}（{{ reportDetail.ref.disease_level }}）</dd>
            <dt>填写人/日期</dt><dd>{{ reportDetail.ref.assessor }} ｜ {{ reportDetail.ref.reported_at }}</dd>
            <dt>备注原文</dt><dd>{{ reportDetail.ref.report_note }}</dd>
          </dl>
        </div>
        <div v-if="reportDetail.ref.disambiguation" class="dis-block">
          <strong class="warn-text">待馆方消歧：</strong>{{ reportDetail.ref.disambiguation.reason }}
          <ul>
            <li v-for="c in reportDetail.ref.disambiguation.candidates" :key="c.source_id">
              {{ c.unit_name }}（{{ c.source_id }}）：{{ c.legacy_code }} ＝ {{ c.legacy_name }}
            </li>
          </ul>
        </div>
        <div v-if="reportDetail.current_artifact" class="cur-block">
          <strong>确认为同一件的现档：</strong>
          {{ reportDetail.current_artifact['藏品编号'] }} ｜ {{ reportDetail.current_artifact['藏品名称'] }} ｜ {{ reportDetail.current_artifact['收藏单位'] }}
          <div class="page-actions">
            <button class="btn primary" type="button" data-testid="mrp-open-current" @click="openArchive(Number(reportDetail.current_artifact?.id))">
              点开现档
            </button>
          </div>
        </div>
        <div class="page-actions">
          <button class="btn" type="button" @click="reportDetail = null">关闭</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  migrationApi,
  type LegacySource,
  type MigrationReceipt,
  type MigrationRef,
  type MigrationState,
  type ReportDetail,
} from '@/api/migration'
import type { EntryRow } from '@/data/types'

const router = useRouter()

const sources = ref<LegacySource[]>([])
const refs = ref<MigrationRef[]>([])
const currentArtifacts = ref<EntryRow[]>([])
const receipt = ref<MigrationReceipt | null>(null)
const state = ref<MigrationState | null>(null)
const audit = ref<{ at: string; actor: string; action: string; detail: string }[]>([])
const notice = ref<{ ok: boolean; text: string } | null>(null)
const busy = ref<string | null>(null)

const receiptModal = ref(false)
const mergeTarget = ref<MigrationRef | null>(null)
const mergeCanonicalId = ref<number>(0)
const mergeNote = ref('')
const disTarget = ref<MigrationRef | null>(null)
const disReason = ref('')
const rollbackOpen = ref(false)
const rollbackReason = ref('演练回滚：切换后回退旧标识路由，核验在途病害与旧报告仍可查。')
const reportDetail = ref<ReportDetail | null>(null)

function phaseLabel(phase: string): string {
  if (phase === 'switched') return '已切换 · 统一标识生效'
  if (phase === 'rolled_back') return '已模拟回滚 · 旧标识路由恢复'
  return '未切换 · 合并准备中'
}
function refStatusLabel(row: MigrationRef): string {
  if (row.resolution === 'archived') return '已归档（已挂现档）'
  if (row.resolution === 'disambiguation') return '待馆方消歧'
  if (row.ref_kind === 'switch_intake') return '新增受理 · 待合并'
  return '待管理员合并'
}
function refBadgeClass(row: MigrationRef): string {
  if (row.resolution === 'archived') return 'badge-ok'
  if (row.resolution === 'disambiguation') return 'badge-warn'
  return 'badge-muted'
}
function actionLabel(action: string): string {
  const map: Record<string, string> = {
    bootstrap: '数据装载',
    reset: '场景重置',
    merge_resolve: '确认合并',
    merge_disambiguate: '消歧标记',
    legacy_intake: '旧版受理',
    switch: '切换数据库',
    rollback: '模拟回滚',
    start_assessment: '开始评估',
    start_assessment_blocked: '评估阻断',
  }
  return map[action] ?? action
}

function migMeta(art: EntryRow): Record<string, unknown> {
  return (art.migration as unknown as Record<string, unknown>) ?? {}
}

async function reloadAll() {
  const [worklist, sourceData, artData, auditData] = await Promise.all([
    migrationApi.worklist(),
    migrationApi.sources(),
    migrationApi.currentArtifacts(),
    migrationApi.audit(),
  ])
  refs.value = worklist.items
  receipt.value = worklist.receipt
  state.value = worklist.state
  sources.value = sourceData.sources
  currentArtifacts.value = artData.items
  audit.value = [...auditData.items].reverse()
}

function showNotice(ok: boolean, text: string) {
  notice.value = { ok, text }
}

function openArchive(id: number) {
  reportDetail.value = null
  receiptModal.value = false
  void router.push({ path: '/artifact_register', query: { focus: String(id) } })
}
function goDamage() {
  receiptModal.value = false
  void router.push('/damage_assess')
}

function openResolve(row: MigrationRef) {
  mergeTarget.value = row
  mergeNote.value = ''
  const suggested = currentArtifacts.value.find((a) => migMeta(a).source_id === row.source_id)
  mergeCanonicalId.value = Number(suggested?.id ?? currentArtifacts.value[0]?.id ?? 0)
}

async function confirmResolve() {
  if (!mergeTarget.value || !mergeCanonicalId.value) return
  busy.value = 'resolve'
  try {
    const result = await migrationApi.resolve({
      ref_id: mergeTarget.value.ref_id,
      canonical_artifact_id: mergeCanonicalId.value,
      note: mergeNote.value || undefined,
    })
    showNotice(result.ok, result.message)
    if (result.ok) mergeTarget.value = null
    await reloadAll()
  } catch (error) {
    showNotice(false, error instanceof Error ? error.message : '合并确认失败')
  } finally {
    busy.value = null
  }
}

function openDisambiguate(row: MigrationRef) {
  disTarget.value = row
  disReason.value = `旧号「${row.raw_code}」在江北市博物馆、江南市博物馆旧库重复使用，报告填写「${row.raw_name}」无法锁定实物，请两馆核对实物与旧账后确认归属；消歧前该病害不归入任一馆。`
}

async function confirmDisambiguate() {
  if (!disTarget.value) return
  busy.value = 'dis'
  try {
    const result = await migrationApi.disambiguate({
      ref_id: disTarget.value.ref_id,
      reason: disReason.value,
    })
    showNotice(result.ok, result.message)
    if (result.ok) disTarget.value = null
    await reloadAll()
  } catch (error) {
    showNotice(false, error instanceof Error ? error.message : '消歧提交失败')
  } finally {
    busy.value = null
  }
}

async function doSwitch() {
  busy.value = 'switch'
  try {
    const result = await migrationApi.switch()
    showNotice(result.ok, result.message)
    await reloadAll()
    if (result.ok) receiptModal.value = true
  } catch (error) {
    showNotice(false, error instanceof Error ? error.message : '切换失败')
  } finally {
    busy.value = null
  }
}

function openRollback() {
  rollbackOpen.value = true
}

async function confirmRollback() {
  busy.value = 'rollback'
  try {
    const result = await migrationApi.rollback({ reason: rollbackReason.value })
    showNotice(result.ok, result.message)
    rollbackOpen.value = false
    await reloadAll()
  } catch (error) {
    showNotice(false, error instanceof Error ? error.message : '回滚失败')
  } finally {
    busy.value = null
  }
}

async function doReset() {
  busy.value = 'reset'
  try {
    await migrationApi.reset()
    showNotice(true, '演练场景已重置为初始状态：两个同号旧库、三条旧引用。')
    receiptModal.value = false
    await reloadAll()
  } catch (error) {
    showNotice(false, error instanceof Error ? error.message : '重置失败')
  } finally {
    busy.value = null
  }
}

async function openReport(row: MigrationRef) {
  try {
    reportDetail.value = await migrationApi.report(row.ref_id)
  } catch (error) {
    showNotice(false, error instanceof Error ? error.message : '旧报告读取失败')
  }
}

onMounted(reloadAll)
</script>

<style scoped>
.migration-page .page-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.warn-btn { border-color: #d97706; color: #b45309; }
.notice { margin: 10px 0; padding: 10px 14px; border-radius: 8px; font-size: 13px; display: flex; justify-content: space-between; gap: 12px; align-items: center; }
.notice-ok { background: #ecfdf3; border: 1px solid #a7f3d0; color: #166534; }
.notice-err { background: #fef2f2; border: 1px solid #fecaca; color: #991b1b; }
.phase-strip { background: #173c32; color: #e7f2ea; border-radius: 12px; padding: 16px 20px; margin: 14px 0 18px; }
.phase-main { display: flex; gap: 14px; align-items: center; flex-wrap: wrap; }
.phase-label { font-size: 18px; font-weight: 800; }
.phase-mode { font-size: 13px; background: rgba(255,255,255,.12); padding: 3px 10px; border-radius: 999px; }
.phase-event { margin: 8px 0 0; font-size: 13px; color: #cfe3d6; line-height: 1.7; }
.phase-receipt { margin-top: 8px; }
.phase-receipt .link { color: #f3d9a4; }
.receipt-card { background: #fff; border: 1px solid var(--border); border-top: 4px solid #b08a3e; border-radius: 12px; padding: 16px 20px; margin-bottom: 22px; }
.rc-head { display: flex; justify-content: space-between; align-items: center; }
.rc-head h3 { margin: 0; font-size: 17px; color: #193e32; }
.rc-meta { display: grid; grid-template-columns: 90px 1fr 90px 1fr; gap: 6px 12px; margin: 12px 0; font-size: 13px; }
.rc-meta dt { color: var(--muted); }
.rc-meta dd { margin: 0; }
.rc-counts { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 10px 0; }
.rc-counts article { background: #f6f8f5; border-radius: 8px; padding: 10px; text-align: center; }
.rc-counts strong { display: block; font-size: 24px; font-family: 'IBM Plex Mono', monospace; }
.rc-counts span { font-size: 12px; color: var(--muted); }
.rc-note { font-size: 13px; color: #335044; line-height: 1.7; margin: 8px 0 0; }
.rollback-box { margin-top: 12px; background: #fff7ed; border: 1px solid #fed7aa; border-radius: 8px; padding: 10px 12px; font-size: 13px; color: #7c2d12; line-height: 1.8; }
.block { margin-bottom: 26px; }
.block-head h3 { margin: 0 0 4px; font-size: 18px; color: #193e32; }
.block-hint { margin: 0 0 12px; font-size: 13px; color: var(--muted); line-height: 1.7; }
.source-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(380px, 1fr)); gap: 16px; }
.source-card { background: #fff; border: 1px solid var(--border); border-radius: 12px; padding: 16px; }
.source-card header { display: flex; justify-content: space-between; align-items: center; }
.src-unit { font-size: 16px; font-weight: 800; color: #173c32; }
.source-card h4 { margin: 8px 0 4px; font-size: 14px; }
.inner-table { width: 100%; border-collapse: collapse; margin: 10px 0; font-size: 13px; }
.inner-table th, .inner-table td { border: 1px solid var(--border); padding: 7px 9px; text-align: left; vertical-align: top; }
.inner-table th { background: #e6ede7; color: #344e40; }
.legacy-code { background: #f1f5f9; border: 1px solid #dbe3ec; border-radius: 4px; padding: 1px 6px; font-family: 'IBM Plex Mono', monospace; font-size: 12px; white-space: nowrap; }
.src-note { font-size: 12px; color: var(--muted); line-height: 1.7; margin: 6px 0 0; }
.badge { display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 12px; white-space: nowrap; }
.badge-ok { background: #dcfce7; color: #166534; }
.badge-warn { background: #fef3c7; color: #92400e; }
.badge-muted { background: #e5e7eb; color: #4b5563; }
.candidate-line { font-size: 12px; color: #92400e; margin-top: 4px; line-height: 1.5; }
.primary-link { color: #175849; font-weight: 700; }
.warn-link { color: #b45309; font-weight: 700; }
.ok-text { color: #15803d; }
.warn-text { color: #b45309; }
.muted { color: var(--muted); }
.small { font-size: 12px; }
.audit-list { list-style: none; margin: 0; padding: 0; background: #fff; border: 1px solid var(--border); border-radius: 10px; max-height: 300px; overflow-y: auto; }
.audit-list li { display: grid; grid-template-columns: 150px 110px 110px 1fr; gap: 8px; padding: 8px 14px; border-bottom: 1px solid #eef2ef; font-size: 12.5px; line-height: 1.6; }
.audit-list time { color: var(--muted); font-family: 'IBM Plex Mono', monospace; }
.audit-actor { color: #344e40; font-weight: 700; }
.audit-action { color: #8a5a1e; }
.audit-detail { color: #334155; }
.modal-context { font-size: 13px; line-height: 1.8; background: #f6f8f5; padding: 10px 12px; border-radius: 8px; }
.create-field textarea, .create-field select { width: 100%; border: 1px solid #9eafa4; border-radius: 6px; padding: 8px; font: inherit; }
.wide-modal { width: min(980px, 100%); }
.raw-block { background: #f8faf7; border: 1px dashed #9eafa4; border-radius: 8px; padding: 12px 14px; margin: 10px 0; }
.raw-title { margin: 0 0 8px; font-weight: 700; color: #175849; font-size: 13px; }
.raw-grid { display: grid; grid-template-columns: 96px 1fr; gap: 6px 12px; margin: 0; font-size: 13px; }
.raw-grid dt { color: var(--muted); }
.raw-grid dd { margin: 0; }
.raw-grid code { font-family: 'IBM Plex Mono', monospace; background: #eef2f0; padding: 1px 6px; border-radius: 4px; }
.dis-block { background: #fffbeb; border: 1px solid #fde68a; border-radius: 8px; padding: 10px 12px; margin: 10px 0; font-size: 13px; line-height: 1.7; }
.dis-block ul { margin: 6px 0 0; padding-left: 18px; }
.cur-block { background: #ecfdf3; border: 1px solid #a7f3d0; border-radius: 8px; padding: 10px 12px; margin: 10px 0; font-size: 13px; line-height: 1.7; }
@media (max-width: 760px) {
  .rc-meta { grid-template-columns: 80px 1fr; }
  .rc-counts { grid-template-columns: repeat(2, 1fr); }
  .audit-list li { grid-template-columns: 1fr; gap: 2px; }
}
</style>
