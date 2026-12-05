<template>
  <section class="legacy-page" data-module="legacy-damage">
    <div class="legacy-window-banner" data-testid="legacy-window-banner">
      <strong>旧版病害登记系统</strong>
      <span>文物标识切换窗口期仍可使用本页提交病害请求；受理记录直接写入病害引用迁移台账并出具受理号，
      本次切换若回滚，已受理病害与历史报告均保留可查，无需现场重报。</span>
    </div>

    <div class="legacy-layout">
      <form class="legacy-form" data-testid="legacy-intake-form" @submit.prevent="submit">
        <header class="legacy-form-head">
          <h2>病害请求登记表（旧版页面）</h2>
          <p>请按旧库账册填写藏品编号与名称；编号跨单位重用时，先选择来源旧库中的实物。</p>
        </header>

        <label class="lf-field">
          <span>来源旧库实物 <em>*</em></span>
          <select v-model="sourceKey" data-testid="legacy-source-select" @change="onSourceChange">
            <option value="" disabled>请选择旧库中的一件实物</option>
            <option v-for="opt in sourceOptions" :key="opt.key" :value="opt.key">
              {{ opt.unit_name }} ｜ {{ opt.source_id }} ｜ 旧号 {{ opt.raw_code }} ｜ {{ opt.raw_name }}
            </option>
          </select>
        </label>

        <div class="lf-row">
          <label class="lf-field">
            <span>藏品编号（报告当时填写）</span>
            <input v-model="form.raw_code" data-testid="legacy-raw-code" readonly class="readonly-input" />
          </label>
          <label class="lf-field">
            <span>藏品名称 / 旧称（报告当时填写）</span>
            <input v-model="form.raw_name" data-testid="legacy-raw-name" readonly class="readonly-input" />
          </label>
        </div>

        <div class="lf-row">
          <label class="lf-field">
            <span>病害类型 <em>*</em></span>
            <select v-model="form.disease_type" data-testid="legacy-disease-type" required>
              <option value="">请选择</option>
              <option>粉状锈蚀</option>
              <option>锈蚀</option>
              <option>裂纹</option>
              <option>霉变</option>
              <option>氧化</option>
              <option>残缺变形</option>
              <option>其他</option>
            </select>
          </label>
          <label class="lf-field">
            <span>病害程度</span>
            <select v-model="form.disease_level" data-testid="legacy-disease-level">
              <option>轻度</option>
              <option>中度</option>
              <option>重度</option>
            </select>
          </label>
        </div>

        <label class="lf-field">
          <span>病害部位</span>
          <input v-model="form.disease_part" data-testid="legacy-disease-part" placeholder="例如：鼎盖钮、口沿裂纹" />
        </label>

        <div class="lf-row">
          <label class="lf-field">
            <span>提交馆员 / 评估人 <em>*</em></span>
            <input v-model="form.assessor" data-testid="legacy-assessor" required />
          </label>
          <label class="lf-field">
            <span>发现日期</span>
            <input v-model="form.reported_at" type="date" data-testid="legacy-date" />
          </label>
        </div>

        <label class="lf-field">
          <span>病害描述 / 备注</span>
          <textarea v-model="form.note" rows="3" data-testid="legacy-note"
            placeholder="记录现场观察，将随受理单进入病害评估待核列表"></textarea>
        </label>

        <p v-if="errorMessage" class="legacy-error" role="alert" data-testid="legacy-submit-error">{{ errorMessage }}</p>

        <div class="lf-actions">
          <button class="legacy-submit" type="submit" data-testid="submit-legacy-intake" :disabled="submitting">
            {{ submitting ? '受理提交中…' : '提交病害请求（旧版受理）' }}
          </button>
          <RouterLink class="legacy-link" to="/damage_assess">到病害评估查看待核列表 →</RouterLink>
        </div>
      </form>

      <aside class="legacy-side">
        <div v-if="result" class="intake-ok" data-testid="intake-result">
          <h3>✔ 已受理</h3>
          <p class="accept-no" data-testid="intake-acceptance-no">{{ result.acceptance_no }}</p>
          <dl>
            <dt>引用编号</dt><dd data-testid="intake-ref-id">{{ result.ref?.ref_id }}</dd>
            <dt>受理时间</dt><dd>{{ result.ref?.accepted_at }}</dd>
            <dt>对应评估记录</dt><dd>#{{ result.damage_entry_id }}</dd>
            <dt>迁移挂接</dt>
            <dd>{{ result.ref?.resolution === 'archived' ? `已归档到现档 ${result.ref.canonical_code} ${result.ref.canonical_name}` : '合并映射确认后自动归档' }}</dd>
          </dl>
          <p class="intake-tip">该受理已进入「病害评估 → 待核列表」；即使本次切换回滚也可查询，不需现场重报。</p>
          <RouterLink class="legacy-link strong" to="/damage_assess">打开病害评估待核列表</RouterLink>
        </div>
        <div v-else class="intake-hint">
          <h3>本期场景提示</h3>
          <p>管理员正在「标识迁移台」合并两条同号旧引用：</p>
          <ul>
            <li>江北市博物馆旧库 <code>铜-007</code> ＝ 青铜夔纹鼎</li>
            <li>江南市博物馆旧库 <code>铜-007</code> ＝ 青铜凤纹尊</li>
          </ul>
          <p>请选择你现场查看的<strong>其中一个实物</strong>提交新病害；本页提交会带上来来源旧库与当时旧称。</p>
          <RouterLink class="legacy-link" to="/migration">前往标识迁移台</RouterLink>
        </div>

        <div class="history-box" data-testid="legacy-intake-history">
          <h3>本页已受理记录</h3>
          <p v-if="history.length === 0" class="muted">暂无受理记录</p>
          <ul v-else>
            <li v-for="item in history" :key="item.ref_id" :data-testid="`legacy-history-${item.ref_id}`">
              <strong>{{ item.acceptance_no }}</strong>
              <span>{{ item.raw_code }} {{ item.raw_name }} ｜ {{ item.disease_type }}</span>
              <span class="muted">{{ item.ledger_status }} · {{ item.accepted_by }}</span>
            </li>
          </ul>
        </div>
      </aside>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { migrationApi, type LegacySource, type MigrationRef, type IntakeResult } from '@/api/migration'

interface SourceOption {
  key: string
  source_id: string
  unit_name: string
  raw_code: string
  raw_name: string
}

const sources = ref<LegacySource[]>([])
const sourceOptions = ref<SourceOption[]>([])
const sourceKey = ref('')
const submitting = ref(false)
const errorMessage = ref('')
const result = ref<IntakeResult | null>(null)
const history = ref<MigrationRef[]>([])

const today = new Date().toISOString().slice(0, 10)
const form = reactive({
  source_id: '' as string,
  raw_code: '',
  raw_name: '',
  disease_type: '粉状锈蚀',
  disease_level: '轻度',
  disease_part: '',
  assessor: '林晚',
  reported_at: today,
  note: '',
})

function onSourceChange() {
  const opt = sourceOptions.value.find((o) => o.key === sourceKey.value)
  if (!opt) return
  form.source_id = opt.source_id
  form.raw_code = opt.raw_code
  form.raw_name = opt.raw_name
}

async function loadHistory() {
  try {
    const data = await migrationApi.refs()
    history.value = data.items.filter((r) => r.ref_kind === 'switch_intake')
  } catch {
    history.value = []
  }
}

async function submit() {
  errorMessage.value = ''
  result.value = null
  if (!form.source_id || !form.raw_code) {
    errorMessage.value = '请先选择来源旧库中的一件实物（同一旧号在两座库对应不同文物）。'
    return
  }
  submitting.value = true
  try {
    const res = await migrationApi.intake({
      source_id: form.source_id,
      raw_code: form.raw_code,
      raw_name: form.raw_name,
      disease_type: form.disease_type,
      disease_level: form.disease_level,
      disease_part: form.disease_part,
      assessor: form.assessor,
      submitter: `馆员 ${form.assessor}`,
      reported_at: form.reported_at,
      note: form.note,
    })
    result.value = res
    await loadHistory()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '受理失败，请重试'
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  try {
    const data = await migrationApi.sources()
    sources.value = data.sources
    sourceOptions.value = data.sources.flatMap((s) =>
      s.records.map((rec) => ({
        key: `${s.source_id}::${rec.legacy_artifact_id}`,
        source_id: s.source_id,
        unit_name: s.unit_name,
        raw_code: rec.raw_code,
        raw_name: rec.raw_name,
      })),
    )
  } catch {
    errorMessage.value = '旧库来源读取失败，请确认后端服务已启动。'
  }
  await loadHistory()
})
</script>

<style scoped>
.legacy-page { max-width: 1180px; margin: 0 auto; }
.legacy-window-banner {
  background: #fff8e6;
  border: 2px solid #c98a2b;
  border-radius: 8px;
  padding: 12px 16px;
  font-size: 13px;
  line-height: 1.8;
  color: #6b4413;
  margin-bottom: 18px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.legacy-window-banner strong { font-size: 15px; letter-spacing: 2px; }
.legacy-layout { display: grid; grid-template-columns: minmax(0, 1.6fr) minmax(280px, 1fr); gap: 18px; align-items: start; }
@media (max-width: 900px) { .legacy-layout { grid-template-columns: 1fr; } }
.legacy-form {
  background: #fbf7ee;
  border: 1px solid #c9b48a;
  border-radius: 6px;
  padding: 22px 24px;
  box-shadow: 0 2px 10px rgba(90, 70, 30, .08);
}
.legacy-form-head { border-bottom: 2px solid #b08a3e; margin-bottom: 16px; padding-bottom: 10px; }
.legacy-form-head h2 { margin: 0 0 4px; font-size: 22px; color: #4a3511; letter-spacing: 1px; }
.legacy-form-head p { margin: 0; font-size: 12.5px; color: #7a6540; }
.lf-field { display: flex; flex-direction: column; gap: 5px; margin-bottom: 14px; font-size: 13px; color: #4a3511; }
.lf-field em { color: #b42318; font-style: normal; }
.lf-field input, .lf-field select, .lf-field textarea {
  border: 1px solid #b7a377;
  border-radius: 4px;
  padding: 8px 10px;
  font: inherit;
  background: #fffdf7;
}
.readonly-input { background: #efe7d3 !important; color: #5c4a24; font-family: 'IBM Plex Mono', monospace; }
.lf-row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
@media (max-width: 560px) { .lf-row { grid-template-columns: 1fr; } }
.lf-actions { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; margin-top: 6px; }
.legacy-submit {
  background: #7a5418;
  color: #fff8e6;
  border: 1px solid #5f4112;
  border-radius: 4px;
  padding: 11px 22px;
  font-size: 15px;
  letter-spacing: 2px;
  cursor: pointer;
}
.legacy-submit:disabled { opacity: .6; cursor: wait; }
.legacy-link { color: #7a5418; font-size: 13px; text-decoration: underline; }
.legacy-link.strong { font-weight: 700; }
.legacy-error { color: #b42318; background: #fef2f2; border: 1px solid #fecaca; padding: 8px 12px; border-radius: 6px; font-size: 13px; }
.legacy-side { display: flex; flex-direction: column; gap: 16px; }
.intake-ok, .intake-hint, .history-box {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 16px;
  font-size: 13px;
  line-height: 1.7;
}
.intake-ok { border-top: 4px solid #16a34a; }
.intake-ok h3 { margin: 0 0 8px; color: #166534; }
.accept-no { font-size: 20px; font-weight: 800; font-family: 'IBM Plex Mono', monospace; color: #166534; margin: 4px 0 10px; }
.intake-ok dl { display: grid; grid-template-columns: 76px 1fr; gap: 4px 10px; margin: 0; }
.intake-ok dt { color: var(--muted); }
.intake-ok dd { margin: 0; }
.intake-tip { background: #ecfdf3; border-radius: 6px; padding: 8px 10px; color: #166534; }
.intake-hint h3, .history-box h3 { margin: 0 0 8px; font-size: 15px; color: #193e32; }
.intake-hint ul { padding-left: 18px; margin: 6px 0; }
.history-box ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.history-box li { border-bottom: 1px dashed var(--border); padding-bottom: 8px; display: flex; flex-direction: column; gap: 2px; }
.muted { color: var(--muted); }
code { font-family: 'IBM Plex Mono', monospace; font-size: 12px; }
</style>
