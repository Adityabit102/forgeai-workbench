export type FileEntry = { name: string; size: number }
export type Demo = { id: string; title: string; category: string; description: string; brief: string; files: FileEntry[] }
export type Provider = 'ollama' | 'groq'
export type Workspace = { provider: Provider; model: string; online: boolean; review_mode: boolean; evidence_viewer?: boolean; demos: Demo[] }
export type RunState = 'queued' | 'inspecting' | 'review' | 'running' | 'completed' | 'failed'
export type Quality = 'passed' | 'limited' | 'blocked' | 'budget' | 'failed'
export type Score = { iteration: number; split: string; passed: number; total: number; by_kind: Record<string, { passed: number; total: number }>; failures: Record<string, number> }
export type Run = { id: string; title: string; state: RunState; status: Quality | null; created_at: string | null; demo: string | null; category: string | null; error: string | null; score: Score | null; holdout: Score | null; ready: boolean; runnable?: boolean }
export type Event = { stage: string; message: string; completed?: number; total?: number; passed?: number }
export type Requirements = { scope: string; audience: string; tone: string; status: string; gaps: string[]; questions: string[]; must_answer: { name: string }[]; must_refuse: string[]; requested_tools: string[] }
export type Case = { id: string; kind: string; question: string; expected: string; split: string; generated_by: string; facts: { document: string; locator: string; quote: string }[] }
export type CaseRecord = { case: Case; result: { passed: boolean; grounded: boolean; correct: boolean; refusal_ok: boolean; reason: string; failure: string | null } | null }
export type Change = { iteration: number; changes: string[]; why: string; case_ids: string[]; before: number; after: number | null; total: number; accepted: boolean }
export type Detail = Run & {
  requirements: Requirements | null; definition: { name: string; model: string; provider?: Provider; system_prompt: string; tools: string[]; retrieval: { top_k: number; diversify: boolean; per_source_limit: number } } | null
  cases: CaseRecord[]; files: FileEntry[]; changes: Change[]; progress: Event | null; events: Event[]; scorecards: Score[]
  settings?: { iterations: number } | null
  artifacts: { label: string; file: string; size: number }[]
  report: { status: string; stop_reason: string; selected_iteration: number; remaining: { case_id: string; category: string; reason: string; question: string }[]; notes: string[]; budget: { calls: number; input_tokens: number; output_tokens: number; seconds: number; token_limit: number; second_limit: number } } | null
}
export type Reply = { status: 'answer' | 'refusal' | 'clarify'; answer: string; tool: string | null; citations: { source_id: string; document: string; locator: string; quote: string }[] }

export async function api<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch('/api' + url, init)
  if (!response.ok) {
    const raw = await response.text()
    let message = raw
    try {
      const body = JSON.parse(raw) as { detail?: string | { loc: string[]; msg: string }[] }
      message = typeof body.detail === 'string' ? body.detail : body.detail?.map(row => row.msg).join('. ') || raw
    } catch { /* Plain-text responses are already readable. */ }
    throw new Error(message || `Request failed (${response.status}).`)
  }
  return response.json() as Promise<T>
}

export const post = (body: object): RequestInit => ({
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
})

export const idPath = (id: string) => `/runs/${encodeURIComponent(id)}`
export const runUrl = (id: string, file: string) => `/api${idPath(id)}/${file}`
export const isActive = (state: RunState) => ['queued', 'inspecting', 'running'].includes(state)
export const words = (value: string) => value.replaceAll('_', ' ')
export const bytes = (value: number) => value > 1048576 ? `${(value / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(value / 1024))} KB`
