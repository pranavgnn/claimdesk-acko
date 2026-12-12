const API_BASE = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000"

export type ClaimType = "accident" | "fire" | "theft" | "flood" | "glass"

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

export interface EstimateLine {
  item: string
  part_type: string
  amount_inr: number
}

export interface TimelineEntry {
  at: string
  title: string
  detail: string
  event_type: string
}

export interface NextStep {
  title: string
  detail: string
  action: "ADD_DOCUMENTS" | "NCB_DECISION" | "NONE"
}

export interface Tracking {
  claim_id: string
  policy_no: string
  claim_type: ClaimType
  incident_date: string
  reported_at: string
  status: string
  status_updated_at: string
  holder_first_name: string
  vehicle: Policy["vehicle"]
  garage: Garage | null
  settlement_mode: "CASHLESS" | "REIMBURSEMENT" | "IDV_SETTLEMENT"
  estimated_payable_inr: number
  customer_pays_inr: number
  approved_amount_inr: number | null
  ncb_stake_inr: number
  ncb_confirmed: boolean
  documents_submitted: string[]
  missing_documents: string[]
  customer_estimate: EstimateLine[]
  customer_estimate_total: number
  estimate_total_inr: number
  timeline: TimelineEntry[]
  next_step: NextStep
}

export interface ClaimCreated {
  claim_id: string
  status: string
  flags: string[]
  estimated_payable_inr: number
  missing_documents: string[]
  notifications: string[]
  customer_pays_inr: number
}

export interface ClaimDraft {
  policy_no: string
  claim_type: ClaimType
  incident_date: string
  description: string
  garage_id: string | null
  declarations: {
    driver_had_valid_licence: boolean
    alcohol_involved: boolean
    commercial_use: boolean
    cause: string
    key_misplaced: boolean
    key_misplacement_note?: string | null
  }
  documents_submitted: string[]
  estimate: EstimateLine[]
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
        ? String((data as { detail: unknown }).detail)
        : `Request failed (${response.status}).`
    throw new ApiError(response.status, detail)
  }
  return data as T
}

export const api = {
  listPolicies: () => request<Policy[]>("GET", "/api/policies"),

  verifyPolicy: (policyNo: string, regNo: string) =>
    request<Policy>("POST", "/api/customer/verify", {
      policy_no: policyNo,
      reg_no: regNo,
    }),

  listGarages: (city?: string) =>
    request<Garage[]>(
      "GET",
      city
        ? `/api/customer/garages?city=${encodeURIComponent(city)}`
        : "/api/customer/garages"
    ),

  createClaim: (draft: ClaimDraft) =>
    request<ClaimCreated>("POST", "/api/claims", draft),

  getTracking: (claimId: string) =>
    request<Tracking>("GET", `/api/claims/${encodeURIComponent(claimId)}/tracking`),

  updateDocuments: (claimId: string, documents: string[]) =>
    request<Tracking>(
      "PATCH",
      `/api/claims/${encodeURIComponent(claimId)}/documents`,
      { documents }
    ),

  ncbDecision: (claimId: string, decision: "proceed" | "withdraw") =>
    request<Tracking>(
      "POST",
      `/api/claims/${encodeURIComponent(claimId)}/ncb-decision`,
      { decision }
    ),
}
