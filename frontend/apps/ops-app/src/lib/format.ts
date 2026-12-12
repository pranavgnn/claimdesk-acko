import type { ClaimType } from "@/lib/api"

export const STATUS_OPTIONS = [
  "DOCS_PENDING",
  "MANUAL_REVIEW",
  "SENIOR_REVIEW",
  "CUSTOMER_CONFIRMATION_PENDING",
  "FAST_TRACK_APPROVED",
  "APPROVED",
  "SETTLED",
  "REJECTED",
  "REJECT_RECOMMENDED",
  "AUTO_CLOSED",
  "WITHDRAWN",
] as const

export const STATUS_LABELS: Record<string, string> = {
  DOCS_PENDING: "Docs pending",
  MANUAL_REVIEW: "Manual review",
  SENIOR_REVIEW: "Senior review",
  CUSTOMER_CONFIRMATION_PENDING: "Awaiting customer",
  FAST_TRACK_APPROVED: "Fast-track approved",
  APPROVED: "Approved",
  SETTLED: "Settled",
  REJECT_RECOMMENDED: "Rejection recommended",
  REJECTED: "Rejected",
  AUTO_CLOSED: "Auto-closed",
  WITHDRAWN: "Withdrawn",
}

export const STATUS_CLASSES: Record<string, string> = {
  DOCS_PENDING: "bg-amber-100 text-amber-900 dark:bg-amber-500/20 dark:text-amber-200",
  MANUAL_REVIEW: "bg-blue-100 text-blue-900 dark:bg-blue-500/20 dark:text-blue-200",
  SENIOR_REVIEW: "bg-indigo-100 text-indigo-900 dark:bg-indigo-500/20 dark:text-indigo-200",
  CUSTOMER_CONFIRMATION_PENDING:
    "bg-orange-100 text-orange-900 dark:bg-orange-500/20 dark:text-orange-200",
  FAST_TRACK_APPROVED:
    "bg-emerald-100 text-emerald-900 dark:bg-emerald-500/20 dark:text-emerald-200",
  APPROVED:
    "bg-emerald-100 text-emerald-900 dark:bg-emerald-500/20 dark:text-emerald-200",
  SETTLED:
    "bg-emerald-100 text-emerald-900 dark:bg-emerald-500/20 dark:text-emerald-200",
  REJECT_RECOMMENDED:
    "bg-rose-100 text-rose-900 dark:bg-rose-500/20 dark:text-rose-200",
  REJECTED: "bg-rose-100 text-rose-900 dark:bg-rose-500/20 dark:text-rose-200",
  AUTO_CLOSED: "bg-zinc-200 text-zinc-800 dark:bg-zinc-500/20 dark:text-zinc-200",
  WITHDRAWN: "bg-zinc-200 text-zinc-800 dark:bg-zinc-500/20 dark:text-zinc-200",
}

export const CLAIM_TYPE_LABELS: Record<ClaimType, string> = {
  accident: "Accident",
  fire: "Fire",
  theft: "Theft",
  flood: "Flood / calamity",
  glass: "Broken glass",
}

export const CLAIM_TYPES: ClaimType[] = [
  "accident",
  "fire",
  "theft",
  "flood",
  "glass",
]

/** Outcomes that end the claim: ops can read it, but not change it. */
export const TERMINAL_STATUSES = ["SETTLED", "REJECTED", "AUTO_CLOSED", "WITHDRAWN"]

export function isTerminalStatus(status: string): boolean {
  return TERMINAL_STATUSES.includes(status)
}

export const FLAG_LABELS: Record<string, string> = {
  POLICY_INACTIVE: "Policy inactive",
  EXCLUSION: "Policy exclusion",
  EARLY_CLAIM: "Early claim",
  LATE_INTIMATION: "Late intimation",
  DUPLICATE_SUSPECTED: "Duplicate suspected",
  TOTAL_LOSS_CANDIDATE: "Total-loss candidate",
  HIGH_VALUE: "High value",
  ZERO_DEP_EXHAUSTED: "Zero-dep exhausted",
  KEY_MISPLACEMENT: "Key misplaced",
  NCB_ADVISORY: "NCB advisory",
}

export const FLAG_HINTS: Record<string, string> = {
  POLICY_INACTIVE: "The incident falls outside the policy period.",
  EXCLUSION: "A declaration makes the claim non-payable under the policy.",
  EARLY_CLAIM: "Reported within 15 days of the policy start.",
  LATE_INTIMATION: "Reported more than 7 days after the incident.",
  DUPLICATE_SUSPECTED: "Another live claim on this policy within 3 days.",
  TOTAL_LOSS_CANDIDATE: "Gross estimate is above 75% of IDV.",
  HIGH_VALUE: "Payout is above ₹1,00,000.",
  ZERO_DEP_EXHAUSTED: "The policy already used both zero-dep claims.",
  KEY_MISPLACEMENT: "A key was misplaced rather than stolen with the vehicle.",
  NCB_ADVISORY: "Payout is below the no-claim-bonus stake.",
}

export const DOCUMENT_LABELS: Record<string, string> = {
  RC: "Registration certificate",
  DRIVING_LICENCE: "Driving licence",
  PHOTOS: "Photos of damage",
  REPAIR_ESTIMATE: "Repair estimate",
  FIR: "Police FIR",
  BOTH_KEYS: "Both vehicle keys",
  KEY_MISPLACEMENT: "Misplaced-key note",
}

export const PART_TYPES = [
  "metal",
  "plastic",
  "rubber",
  "fibreglass",
  "glass",
  "paint",
  "labour",
]

export function formatInr(value: number | null | undefined): string {
  if (value === null || value === undefined) return "₹0"
  return `₹${Math.round(value).toLocaleString("en-IN")}`
}

export function formatDate(value: string): string {
  const [year, month, day] = value.slice(0, 10).split("-").map(Number)
  if (!year || !month || !day) return value
  return new Date(year, month - 1, day).toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  })
}

export function formatDateTime(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return `${date.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  })} · ${date.toLocaleTimeString("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  })}`
}

export function relativeDays(value: string): string {
  const then = new Date(value).getTime()
  if (Number.isNaN(then)) return ""
  const days = Math.floor((Date.now() - then) / 86_400_000)
  if (days <= 0) return "today"
  if (days === 1) return "1 day ago"
  return `${days} days ago`
}
