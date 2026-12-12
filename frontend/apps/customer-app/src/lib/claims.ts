import type { ClaimType } from "@/lib/api"

export const CLAIM_TYPES: { value: ClaimType; label: string; blurb: string }[] = [
  {
    value: "accident",
    label: "Accident",
    blurb: "Collision, damage to your car or a third party.",
  },
  {
    value: "fire",
    label: "Fire",
    blurb: "Fire, self-ignition or damage while extinguishing a fire.",
  },
  {
    value: "theft",
    label: "Theft",
    blurb: "Vehicle stolen or a total loss after theft.",
  },
  {
    value: "flood",
    label: "Flood / natural calamity",
    blurb: "Water damage, cyclone, storm, earthquake or other calamity.",
  },
  {
    value: "glass",
    label: "Broken glass",
    blurb: "Windshield or window damage only.",
  },
]

export const CLAIM_TYPE_LABEL: Record<ClaimType, string> = {
  accident: "Accident",
  fire: "Fire",
  theft: "Theft",
  flood: "Flood / calamity",
  glass: "Broken glass",
}

export const REQUIRED_DOCUMENTS: Record<ClaimType, string[]> = {
  accident: ["RC", "DRIVING_LICENCE", "REPAIR_ESTIMATE", "PHOTOS"],
  fire: ["RC", "PHOTOS", "REPAIR_ESTIMATE"],
  theft: ["RC", "DRIVING_LICENCE", "FIR", "BOTH_KEYS"],
  flood: ["RC", "PHOTOS", "REPAIR_ESTIMATE"],
  glass: ["RC", "PHOTOS", "REPAIR_ESTIMATE"],
}

export const ALL_DOCUMENTS = [
  "RC",
  "DRIVING_LICENCE",
  "PHOTOS",
  "REPAIR_ESTIMATE",
  "FIR",
  "BOTH_KEYS",
] as const

export const DOCUMENT_LABELS: Record<string, string> = {
  RC: "Registration certificate",
  DRIVING_LICENCE: "Driving licence",
  PHOTOS: "Photos of the damage",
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

export const CAUSES = [
  { value: "collision", label: "Collision with another vehicle" },
  { value: "self_accident", label: "Hit an object or road hazard" },
  { value: "fire", label: "Fire or self-ignition" },
  { value: "theft", label: "Theft" },
  { value: "flood", label: "Flood or water damage" },
  { value: "natural_calamity", label: "Cyclone, storm or other calamity" },
  { value: "glass_breakage", label: "Glass breakage" },
  { value: "mechanical_breakdown", label: "Mechanical breakdown" },
  { value: "electrical_breakdown", label: "Electrical breakdown" },
  { value: "wear_and_tear", label: "Wear and tear" },
]

/** Outcomes that end the claim: the customer can only view it afterwards. */
export const TERMINAL_STATUSES = ["SETTLED", "REJECTED", "AUTO_CLOSED", "WITHDRAWN"]

export function isTerminalStatus(status: string): boolean {
  return TERMINAL_STATUSES.includes(status)
}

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
  if (Number.isNaN(date.getTime())) return formatDate(value)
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

export interface StatusStyle {
  label: string
  className: string
  description: string
}

export const STATUS_STYLES: Record<string, StatusStyle> = {
  DOCS_PENDING: {
    label: "Documents needed",
    className: "bg-amber-100 text-amber-900 dark:bg-amber-500/20 dark:text-amber-200",
    description: "We need a few documents before we can move ahead.",
  },
  CUSTOMER_CONFIRMATION_PENDING: {
    label: "Your decision needed",
    className: "bg-orange-100 text-orange-900 dark:bg-orange-500/20 dark:text-orange-200",
    description: "Confirm whether you want to use this claim.",
  },
  FAST_TRACK_APPROVED: {
    label: "Approved",
    className: "bg-emerald-100 text-emerald-900 dark:bg-emerald-500/20 dark:text-emerald-200",
    description: "Your claim was approved on the fast track.",
  },
  APPROVED: {
    label: "Approved",
    className: "bg-emerald-100 text-emerald-900 dark:bg-emerald-500/20 dark:text-emerald-200",
    description: "Your claim has been approved.",
  },
  SETTLED: {
    label: "Settled",
    className: "bg-emerald-100 text-emerald-900 dark:bg-emerald-500/20 dark:text-emerald-200",
    description: "The payout has been settled.",
  },
  MANUAL_REVIEW: {
    label: "Under review",
    className: "bg-blue-100 text-blue-900 dark:bg-blue-500/20 dark:text-blue-200",
    description: "A claims specialist is reviewing your claim.",
  },
  SENIOR_REVIEW: {
    label: "Senior review",
    className: "bg-indigo-100 text-indigo-900 dark:bg-indigo-500/20 dark:text-indigo-200",
    description: "A senior specialist is reviewing your claim.",
  },
  REJECT_RECOMMENDED: {
    label: "Final review",
    className: "bg-rose-100 text-rose-900 dark:bg-rose-500/20 dark:text-rose-200",
    description: "Our team is checking whether this claim can be paid.",
  },
  REJECTED: {
    label: "Not payable",
    className: "bg-rose-100 text-rose-900 dark:bg-rose-500/20 dark:text-rose-200",
    description: "This claim could not be approved.",
  },
  AUTO_CLOSED: {
    label: "Closed",
    className: "bg-zinc-200 text-zinc-800 dark:bg-zinc-500/20 dark:text-zinc-200",
    description: "The claim was closed automatically.",
  },
  WITHDRAWN: {
    label: "Withdrawn",
    className: "bg-zinc-200 text-zinc-800 dark:bg-zinc-500/20 dark:text-zinc-200",
    description: "You chose not to continue with this claim.",
  },
}

export function statusStyle(status: string): StatusStyle {
  return (
    STATUS_STYLES[status] ?? {
      label: status.replaceAll("_", " ").toLowerCase(),
      className: "bg-muted text-muted-foreground",
      description: "",
    }
  )
}
