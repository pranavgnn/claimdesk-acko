const API_BASE = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000"

export type ClaimType = "accident" | "fire" | "theft" | "flood" | "glass"

export interface EstimateLine {
  item: string
  part_type: string
  amount_inr: number
}

export interface Policy {
  policy_no: string
  holder_first_name: string
  city: string
  vehicle: {
    make_model: string
    reg_no: string
    first_registration_date: string
  }
  idv_inr: number
  start_date: string
  end_date: string
  zero_dep_addon: boolean
  ncb_percent: number
  base_od_premium_inr: number
}

export interface Garage {
  garage_id: string
  name: string
  city: string
  network: boolean
}

export interface Claim {
  claim_id: string
  policy_no: string
  claim_type: ClaimType
  incident_date: string
  reported_at: string
  garage_id: string | null
  description: string
  declarations: Record<string, unknown>
  documents_submitted: string[]
  status: string
  status_updated_at: string
  reminders_sent: number
  last_reminder_at: string | null
  approved_amount_inr: number | null
  estimated_payable_inr: number
  customer_pays_inr: number
  missing_documents: string[]
  flags: string[]
  notifications: string[]
  ncb_stake_inr: number
  ncb_confirmed: boolean
  priority: "NORMAL" | "ESCALATED"
  escalation_reason: string | null
  escalated_at: string | null
  escalated_by: string | null
  closure_reason: string | null
  created_at: string
}

export interface QueueClaim extends Claim {
  holder_first_name: string
  city: string
  make_model: string
  reg_no: string
  garage_name: string | null
  garage_network: boolean | null
}

export interface ClaimEvent {
  id: number
  claim_id: string
  event_type: string
  actor_role: string
  actor_name: string | null
  summary: string
  customer_summary: string | null
  changes: Record<string, unknown>
  customer_visible: boolean
  created_at: string
}

export interface TrackingSummary {
  claim_id: string
  status: string
  next_step: { title: string; detail: string; action: string }
  timeline: { at: string; title: string; detail: string }[]
  settlement_mode: string
}

export interface ClaimDetail {
  claim: Claim
  policy: Policy
  garage: Garage | null
  customer_estimate: EstimateLine[]
  ops_estimate: EstimateLine[]
  effective_estimate: EstimateLine[]
  customer_estimate_total: number
  ops_estimate_total: number
  events: ClaimEvent[]
  tracking: TrackingSummary
}

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown
): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(
      0,
      "The ClaimDesk API is not reachable. Start it with `uv run uvicorn backend.main:app --port 8000`."
    )
  }
  const text = await response.text()
  const data = text ? (JSON.parse(text) as unknown) : null
  if (!response.ok) {
    const detail =
      data && typeof data === "object" && "detail" in data
        ? typeof (data as { detail: unknown }).detail === "string"
          ? String((data as { detail: unknown }).detail)
          : JSON.stringify((data as { detail: unknown }).detail)
        : `Request failed (${response.status}).`
    throw new ApiError(response.status, detail)
  }
  return data as T
}

export interface QueueFilters {
  search?: string
  status?: string
  claim_type?: string
  priority?: string
}

export const api = {
  listClaims: (filters: QueueFilters) => {
    const params = new URLSearchParams()
    if (filters.search?.trim()) params.set("search", filters.search.trim())
    if (filters.status && filters.status !== "ALL") params.set("status", filters.status)
    if (filters.claim_type && filters.claim_type !== "ALL")
      params.set("claim_type", filters.claim_type)
    if (filters.priority && filters.priority !== "ALL")
      params.set("priority", filters.priority)
    const query = params.toString()
    return request<QueueClaim[]>("GET", `/api/ops/claims${query ? `?${query}` : ""}`)
  },

  getClaim: (claimId: string) =>
    request<ClaimDetail>("GET", `/api/ops/claims/${encodeURIComponent(claimId)}`),

  updateStatus: (
    claimId: string,
    body: { status: string; message?: string | null; approved_amount_inr?: number | null }
  ) =>
    request<ClaimDetail>(
      "PATCH",
      `/api/ops/claims/${encodeURIComponent(claimId)}/status`,
      body
    ),

  addNote: (
    claimId: string,
    body: { note: string; customer_visible: boolean }
  ) =>
    request<ClaimDetail>(
      "POST",
      `/api/ops/claims/${encodeURIComponent(claimId)}/notes`,
      body
    ),

  updateEstimate: (claimId: string, lines: EstimateLine[]) =>
    request<ClaimDetail>(
      "PUT",
      `/api/ops/claims/${encodeURIComponent(claimId)}/estimate`,
      { lines }
    ),

  setPriority: (
    claimId: string,
    body: { priority: "NORMAL" | "ESCALATED"; reason?: string | null }
  ) =>
    request<ClaimDetail>(
      "POST",
      `/api/ops/claims/${encodeURIComponent(claimId)}/priority`,
      body
    ),

  resetDemo: () => request<Record<string, never>>("POST", "/api/admin/reset"),
}
