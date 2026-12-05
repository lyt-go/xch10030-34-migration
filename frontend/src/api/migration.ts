/** 存量藏品标识迁移与病害引用迁移回执的前端接口封装。 */
import { request } from './client'
import type { EntryRow } from '@/data/types'

export interface LegacySourceRecord {
  legacy_artifact_id: string
  raw_code: string
  raw_name: string
  old_alias?: string
  era: string
  material: string
  size: string
  level: string
  storage: string
  registered_at: string
  source_note: string
}

export interface LegacySource {
  source_id: string
  unit_name: string
  db_name: string
  db_code: string
  ledger_name: string
  record_count: number
  records: LegacySourceRecord[]
}

export interface DisambiguationCandidate {
  source_id: string
  unit_name: string
  db_name: string
  legacy_code: string
  legacy_name: string
  legacy_artifact_id: string
}

export interface MigrationRef {
  ref_id: string
  ref_kind: 'legacy_report' | 'switch_intake' | string
  report_no: string
  acceptance_no?: string | null
  source_id: string | null
  source_name: string
  unit_name: string | null
  raw_code: string
  raw_name: string
  code_as_written: string
  name_as_written: string
  disease_type: string
  disease_level: string
  disease_part?: string
  cause?: string
  assessor: string
  reported_at: string
  report_note: string
  ledger_status: string
  resolution: 'pending' | 'archived' | 'disambiguation' | string
  mapping_id?: string | null
  canonical_artifact_id?: number | null
  canonical_code?: string | null
  canonical_name?: string | null
  resolution_note?: string | null
  resolved_by?: string | null
  resolved_at?: string | null
  candidate_sources?: string[]
  disambiguation?: {
    requested_at?: string
    requested_by?: string
    reason: string
    candidates: DisambiguationCandidate[]
    status: string
    assigned_unit?: string | null
  } | null
  damage_entry_id?: number | null
  assessment_started_at?: string | null
  accepted_at?: string | null
  accepted_by?: string | null
  intake_channel?: string | null
  // worklist 聚合字段
  receipt_id?: string | null
  receipt_phase?: string | null
  receipt_verdict?: string | null
  receipt_item_id?: string | null
  damage_status?: string | null
  gate_allowed?: boolean
}

export interface ReceiptItem {
  item_id: string
  ref_id: string
  ref_kind: string
  report_no?: string
  acceptance_no?: string | null
  source_id: string | null
  unit_name: string | null
  raw_code: string
  raw_name: string
  code_as_written: string
  name_as_written: string
  disease_type: string
  disease_level: string
  assessor: string
  reported_at: string
  resolution: string
  gate: 'allow' | 'block' | string
  canonical_artifact_id?: number | null
  canonical_code?: string | null
  canonical_name?: string | null
  damage_entry_id?: number | null
  disambiguation?: MigrationRef['disambiguation']
}

export interface MigrationReceipt {
  receipt_id: string
  batch_no: string
  title: string
  created_at: string
  operator: string
  phase: 'switched' | 'rolled_back' | string
  note: string
  scope: {
    legacy_sources: number
    same_number: string
    legacy_references: number
    concurrent_intakes: number
  }
  summary: {
    total_refs: number
    archived: number
    disambiguation: number
    pending: number
    legacy_references: number
    concurrent_intakes: number
  }
  items: ReceiptItem[]
  rollback?: {
    rolled_back_at: string
    operator: string
    reason: string
    snapshot_id: string
    snapshot_file: string
    preserved_ref_ids: string[]
    preserved_legacy_report_ids: string[]
    preserved_intake_ids: string[]
    preserved_damage_entry_ids: number[]
    data_policy: string
  } | null
}

export interface MigrationState {
  phase: 'ready' | 'switched' | 'rolled_back' | string
  identifier_mode: 'legacy' | 'unified' | string
  active_receipt_id: string | null
  operator: string | null
  updated_at: string | null
  last_event: string
}

export interface WorklistResponse {
  state: MigrationState
  receipt: MigrationReceipt | null
  items: MigrationRef[]
}

export interface ReportDetail {
  ref: MigrationRef
  source: LegacySource | null
  current_artifact: EntryRow | null
  receipt: MigrationReceipt | null
  receipt_item: ReceiptItem | null
}

export interface MutationResult {
  ok: boolean
  message: string
  [key: string]: unknown
}

export interface IntakeResult extends MutationResult {
  acceptance_no: string
  ref: MigrationRef
  damage_entry_id: number
}

async function postJson<T>(path: string, body: Record<string, unknown> = {}): Promise<T> {
  const response = await request(path, { method: 'POST', body: JSON.stringify(body) })
  const data = (await response.json()) as T & { detail?: string }
  if (!response.ok && 'detail' in data && data.detail) {
    throw new Error(String(data.detail))
  }
  return data
}

async function getJson<T>(path: string): Promise<T> {
  const response = await request(path)
  if (!response.ok) throw new Error(`接口返回 ${response.status}`)
  return (await response.json()) as T
}

export const migrationApi = {
  state: () => getJson<MigrationState>('/api/migration/state'),
  sources: () => getJson<{ sources: LegacySource[] }>('/api/migration/sources'),
  refs: () => getJson<{ items: MigrationRef[]; total: number }>('/api/migration/refs'),
  receipt: (id?: string) =>
    getJson<{ receipt: MigrationReceipt | null; receipts: MigrationReceipt[] }>(
      `/api/migration/receipt${id ? `?id=${encodeURIComponent(id)}` : ''}`,
    ),
  worklist: () => getJson<WorklistResponse>('/api/migration/worklist'),
  report: (refId: string) => getJson<ReportDetail>(`/api/migration/reports/${encodeURIComponent(refId)}`),
  currentArtifacts: () => getJson<{ items: EntryRow[]; total: number }>('/api/migration/current-artifacts'),
  audit: () => getJson<{ items: { at: string; actor: string; action: string; detail: string }[] }>('/api/migration/audit'),
  resolve: (body: { ref_id: string; canonical_artifact_id: number; operator?: string; note?: string }) =>
    postJson<MutationResult>('/api/migration/merge/resolve', body),
  disambiguate: (body: { ref_id: string; reason?: string; operator?: string }) =>
    postJson<MutationResult>('/api/migration/merge/disambiguate', body),
  intake: (body: Record<string, unknown>) => postJson<IntakeResult>('/api/migration/legacy-intake', body),
  switch: (body: { operator?: string; note?: string } = {}) =>
    postJson<MutationResult & { receipt: MigrationReceipt }>('/api/migration/switch', body),
  rollback: (body: { operator?: string; reason?: string } = {}) =>
    postJson<MutationResult & { receipt?: MigrationReceipt }>('/api/migration/rollback', body),
  startAssessment: (refId: string, operator?: string) =>
    postJson<MutationResult & { blocked?: boolean; verdict?: string; damage_entry_id?: number }>(
      `/api/migration/refs/${encodeURIComponent(refId)}/start-assessment`,
      { operator },
    ),
  reset: () => postJson<MutationResult>('/api/migration/reset', {}),
}
