import { useState } from "react"
import {
  AlertTriangleIcon,
  CheckCircle2Icon,
  ChevronRightIcon,
  CircleDashedIcon,
  PlusIcon,
  RefreshCwIcon,
  TrashIcon,
} from "lucide-react"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Input } from "@workspace/ui/components/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@workspace/ui/components/select"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@workspace/ui/components/table"

import { ActionsPanel } from "@/components/actions-panel"
import { FlagChips, PriorityBadge, StatusBadge } from "@/components/status-badge"
import type { ClaimDetail, EstimateLine } from "@/lib/api"
import {
  CLAIM_TYPE_LABELS,
  DOCUMENT_LABELS,
  PART_TYPES,
  formatDate,
  formatDateTime,
  formatInr,
  isTerminalStatus,
  relativeDays,
} from "@/lib/format"

const EXCLUDED_CAUSES = new Set([
  "mechanical_breakdown",
  "electrical_breakdown",
  "wear_and_tear",
])

export function ClaimDetailPanel({
  detail,
  busy,
  error,
  onEstimateSave,
  onNote,
  onPriority,
  onRefresh,
  onStatus,
}: {
  detail: ClaimDetail | null
  busy: boolean
  error: string | null
  onEstimateSave: (lines: EstimateLine[]) => Promise<void>
  onNote: (note: string, customerVisible: boolean) => Promise<void>
  onPriority: (priority: "NORMAL" | "ESCALATED", reason: string | null) => Promise<void>
  onRefresh: () => void
  onStatus: (payload: {
    status: string
    message: string | null
    approved_amount_inr: number | null
  }) => Promise<void>
}) {
  if (!detail) {
    return (
      <Card className="flex min-h-[40svh] items-center justify-center border-dashed">
        <CardContent className="flex flex-col items-center gap-2 py-10 text-center">
          <CircleDashedIcon className="size-8 text-muted-foreground" />
          <p className="text-sm font-medium">Select a claim from the queue</p>
          <p className="max-w-sm text-xs text-muted-foreground">
            You will see the policy, vehicle, documents, estimates and the full
            audit trail.
          </p>
        </CardContent>
      </Card>
    )
  }

  const claim = detail.claim
  const declarations = claim.declarations
  const validLicence = declarations.driver_had_valid_licence !== false
  const alcohol = declarations.alcohol_involved === true
  const commercial = declarations.commercial_use === true
  const cause = String(declarations.cause ?? "")
  const excluded = !validLicence || alcohol || commercial || EXCLUDED_CAUSES.has(cause)
  const readOnly = isTerminalStatus(claim.status)

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-semibold tracking-tight">
              {claim.claim_id}
            </h1>
            <StatusBadge status={claim.status} />
            <PriorityBadge priority={claim.priority} />
            {readOnly ? <Badge variant="outline">Read only</Badge> : null}
          </div>
          <p className="text-sm text-muted-foreground">
            {detail.policy.holder_first_name} · {detail.policy.vehicle.make_model}{" "}
            · {detail.policy.vehicle.reg_no} ·{" "}
            {CLAIM_TYPE_LABELS[claim.claim_type]}
          </p>
          <FlagChips flags={claim.flags} />
        </div>
        <div className="flex flex-col items-end gap-1">
          <Button onClick={onRefresh} size="sm" variant="outline">
            <RefreshCwIcon /> Refresh
          </Button>
          <span className="text-[11px] text-muted-foreground">
            Reported {relativeDays(claim.reported_at)}
          </span>
        </div>
      </div>

      {error ? (
        <p className="rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {error}
        </p>
      ) : null}

      <div className="grid gap-4 xl:grid-cols-[1.65fr_1fr] xl:items-start">
        <div className="flex min-w-0 flex-col gap-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Policy & vehicle</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
              <Row label="Policy" value={detail.policy.policy_no} />
              <Row label="Holder" value={detail.policy.holder_first_name} />
              <Row
                label="Vehicle"
                value={`${detail.policy.vehicle.make_model} · ${detail.policy.vehicle.reg_no}`}
              />
              <Row label="City" value={detail.policy.city} />
              <Row
                label="First registered"
                value={formatDate(detail.policy.vehicle.first_registration_date)}
              />
              <Row label="IDV" value={formatInr(detail.policy.idv_inr)} />
              <Row
                label="Policy period"
                value={`${formatDate(detail.policy.start_date)} → ${formatDate(detail.policy.end_date)}`}
              />
              <Row
                label="Zero depreciation"
                value={detail.policy.zero_dep_addon ? "Included" : "Not included"}
              />
              <Row
                label="NCB"
                value={`${detail.policy.ncb_percent}% · ${formatInr(claim.ncb_stake_inr)} at stake`}
              />
              <Row
                label="Garage"
                value={
                  detail.garage
                    ? `${detail.garage.name}${detail.garage.network ? " · network" : " · non-network"}`
                    : "Not selected"
                }
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="flex flex-col gap-0.5">
                  <CardTitle className="text-sm">Incident</CardTitle>
                  <CardDescription>
                    {formatDate(claim.incident_date)} · reported{" "}
                    {formatDateTime(claim.reported_at)}
                  </CardDescription>
                </div>
                <Badge variant="outline">
                  {claim.claim_type === "theft"
                    ? "IDV settlement"
                    : detail.garage?.network
                      ? "Cashless"
                      : "Reimbursement"}
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              <p className="rounded-lg bg-muted/60 px-3 py-2 text-sm leading-relaxed">
                {claim.description}
              </p>
              <div className="flex flex-wrap gap-1.5">
                <Badge variant={validLicence ? "outline" : "destructive"}>
                  Licence {validLicence ? "valid" : "invalid"}
                </Badge>
                <Badge variant={alcohol ? "destructive" : "outline"}>
                  Alcohol {alcohol ? "involved" : "not involved"}
                </Badge>
                <Badge variant={commercial ? "destructive" : "outline"}>
                  {commercial ? "Commercial use" : "Personal use"}
                </Badge>
                <Badge variant="outline">Cause: {cause.replaceAll("_", " ")}</Badge>
              </div>
              {excluded ? (
                <p className="flex items-start gap-2 rounded-lg bg-rose-500/10 px-3 py-2 text-xs text-rose-900 dark:text-rose-200">
                  <AlertTriangleIcon className="mt-0.5 size-3.5 shrink-0" />
                  Triage marks this claim as excluded by policy terms.
                </p>
              ) : null}
              {declarations.key_misplaced === true ? (
                <p className="text-xs text-muted-foreground">
                  <span className="font-medium text-foreground">
                    Misplaced key:{" "}
                  </span>
                  {String(declarations.key_misplacement_note ?? "No note provided.")}
                </p>
              ) : null}
            </CardContent>
          </Card>

          <DocumentsCard detail={detail} />

          <EstimateCard
            busy={busy}
            detail={detail}
            onSave={onEstimateSave}
            readOnly={readOnly}
          />

          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Audit trail</CardTitle>
              <CardDescription>
                Every change is recorded. Internal notes and escalation reasons
                never reach the customer.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <ol className="relative flex flex-col gap-4 border-l border-border pl-5">
                {[...detail.events]
                  .reverse()
                  .map((event) => (
                    <li className="relative" key={event.id}>
                      <span
                        className={`absolute top-1 -left-[26px] size-2.5 rounded-full ring-4 ring-background ${
                          event.customer_visible ? "bg-primary" : "bg-muted-foreground/40"
                        }`}
                      />
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-sm font-medium">
                          {event.event_type.replaceAll("_", " ").toLowerCase()}
                        </p>
                        <Badge
                          className="h-4 px-1.5"
                          variant={event.customer_visible ? "default" : "outline"}
                        >
                          {event.customer_visible ? "Customer visible" : "Internal"}
                        </Badge>
                        <span className="text-xs text-muted-foreground">
                          {formatDateTime(event.created_at)} · {event.actor_role}
                          {event.actor_name ? ` (${event.actor_name})` : ""}
                        </span>
                      </div>
                      <p className="text-sm text-muted-foreground">{event.summary}</p>
                      {event.customer_summary ? (
                        <p className="mt-1 flex items-start gap-1.5 text-xs text-muted-foreground">
                          <ChevronRightIcon className="mt-0.5 size-3 shrink-0" />
                          {event.customer_summary}
                        </p>
                      ) : null}
                    </li>
                  ))}
                {detail.events.length === 0 ? (
                  <p className="text-sm text-muted-foreground">No events yet.</p>
                ) : null}
              </ol>
            </CardContent>
          </Card>
        </div>

        <div className="xl:sticky xl:top-20">
          <ActionsPanel
            busy={busy}
            detail={detail}
            key={`${claim.claim_id}:${claim.status}:${claim.estimated_payable_inr}:${claim.approved_amount_inr ?? "none"}`}
            onNote={onNote}
            onPriority={onPriority}
            onStatus={onStatus}
            readOnly={readOnly}
          />
        </div>
      </div>
    </div>
  )
}

function DocumentsCard({ detail }: { detail: ClaimDetail }) {
  const claim = detail.claim
  const submitted = claim.documents_submitted ?? []
  const missing = claim.missing_documents ?? []
  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="flex flex-col gap-0.5">
            <CardTitle className="text-sm">Documents</CardTitle>
            <CardDescription>
              {missing.length === 0
                ? "All required documents are on file."
                : `${missing.length} required item${missing.length === 1 ? "" : "s"} still missing.`}
            </CardDescription>
          </div>
          <span className="text-xs text-muted-foreground">
            {claim.reminders_sent} reminder{claim.reminders_sent === 1 ? "" : "s"} sent
          </span>
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <div className="flex flex-wrap gap-1.5">
          {submitted.map((code) => (
            <Badge
              className="gap-1 bg-emerald-100 text-emerald-900 dark:bg-emerald-500/20 dark:text-emerald-200"
              key={code}
              title={DOCUMENT_LABELS[code]}
            >
              <CheckCircle2Icon className="size-3" />
              {code.replaceAll("_", " ")}
            </Badge>
          ))}
          {submitted.length === 0 ? (
            <span className="text-xs text-muted-foreground">Nothing submitted yet.</span>
          ) : null}
        </div>
        {missing.length > 0 ? (
          <div className="flex flex-wrap gap-1.5">
            {missing.map((code) => (
              <Badge
                className="gap-1 bg-amber-100 text-amber-900 dark:bg-amber-500/20 dark:text-amber-200"
                key={code}
                title={DOCUMENT_LABELS[code]}
              >
                <AlertTriangleIcon className="size-3" />
                {code.replaceAll("_", " ")}
              </Badge>
            ))}
          </div>
        ) : null}
        {claim.last_reminder_at ? (
          <p className="text-xs text-muted-foreground">
            Last reminder {formatDateTime(claim.last_reminder_at)}
          </p>
        ) : null}
      </CardContent>
    </Card>
  )
}

function EstimateCard({
  detail,
  busy,
  readOnly,
  onSave,
}: {
  detail: ClaimDetail
  busy: boolean
  readOnly: boolean
  onSave: (lines: EstimateLine[]) => Promise<void>
}) {
  const claim = detail.claim
  const [editing, setEditing] = useState(false)
  const [lines, setLines] = useState<EstimateLine[]>([])

  function startEditing() {
    setLines(
      detail.ops_estimate.length > 0
        ? detail.ops_estimate.map((line) => ({ ...line }))
        : detail.customer_estimate.map((line) => ({ ...line }))
    )
    setEditing(true)
  }

  function updateLine(index: number, patch: Partial<EstimateLine>) {
    setLines((current) =>
      current.map((line, position) =>
        position === index ? { ...line, ...patch } : line
      )
    )
  }

  const estimateTotal = detail.ops_estimate.length
    ? detail.ops_estimate_total
    : detail.customer_estimate_total

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="flex flex-col gap-0.5">
            <CardTitle className="text-sm">Estimates</CardTitle>
            <CardDescription>
              The garage estimate overrides the customer estimate for payout.
              The repair-estimate checklist item is tracked separately.
            </CardDescription>
          </div>
          {readOnly ? (
            <span className="text-xs text-muted-foreground">
              Closed · read only
            </span>
          ) : editing ? (
            <div className="flex gap-2">
              <Button
                onClick={() => setEditing(false)}
                size="sm"
                type="button"
                variant="ghost"
              >
                Cancel
              </Button>
              <Button
                disabled={busy}
                onClick={async () => {
                  await onSave(
                    lines
                      .filter((line) => line.item.trim())
                      .map((line) => ({ ...line, item: line.item.trim() }))
                  )
                  setEditing(false)
                }}
                size="sm"
                type="button"
              >
                {busy ? "Saving…" : "Save estimate"}
              </Button>
            </div>
          ) : (
            <Button onClick={startEditing} size="sm" type="button" variant="outline">
              Edit garage estimate
            </Button>
          )}
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <p className="text-xs font-medium text-muted-foreground">
                CUSTOMER ESTIMATE
              </p>
              <span className="text-xs font-medium">
                {formatInr(detail.customer_estimate_total)}
              </span>
            </div>
            <EstimateTable lines={detail.customer_estimate} />
          </div>
          <div className="flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <p className="text-xs font-medium text-muted-foreground">
                GARAGE ESTIMATE
              </p>
              <span className="text-xs font-medium">
                {detail.ops_estimate.length
                  ? formatInr(detail.ops_estimate_total)
                  : "Using customer estimate"}
              </span>
            </div>
            {!readOnly && editing ? (
              <div className="flex flex-col gap-2">
                {lines.map((line, index) => (
                  <div className="grid grid-cols-[1fr_92px_84px_auto] gap-1.5" key={index}>
                    <Input
                      onChange={(event) =>
                        updateLine(index, { item: event.target.value })
                      }
                      placeholder="Item"
                      value={line.item}
                    />
                    <Select
                      items={PART_TYPES.map((part) => ({ value: part, label: part }))}
                      onValueChange={(value) =>
                        updateLine(index, { part_type: String(value) })
                      }
                      value={line.part_type}
                    >
                      <SelectTrigger className="w-full" size="sm">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {PART_TYPES.map((part) => (
                          <SelectItem key={part} value={part}>
                            {part}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                    <Input
                      min={0}
                      onChange={(event) =>
                        updateLine(index, {
                          amount_inr: Number(event.target.value || 0),
                        })
                      }
                      type="number"
                      value={line.amount_inr || ""}
                    />
                    <Button
                      onClick={() =>
                        setLines((current) =>
                          current.filter((_, position) => position !== index)
                        )
                      }
                      size="icon-sm"
                      type="button"
                      variant="ghost"
                    >
                      <TrashIcon />
                    </Button>
                  </div>
                ))}
                <Button
                  className="w-fit"
                  onClick={() =>
                    setLines((current) => [
                      ...current,
                      { item: "", part_type: "metal", amount_inr: 0 },
                    ])
                  }
                  size="sm"
                  type="button"
                  variant="outline"
                >
                  <PlusIcon /> Add line
                </Button>
                {lines.length === 0 ? (
                  <p className="rounded-lg border border-dashed border-border px-2 py-3 text-center text-xs text-muted-foreground">
                    Saving with no lines clears the garage estimate.
                  </p>
                ) : null}
              </div>
            ) : (
              <EstimateTable
                emptyLabel={
                  detail.ops_estimate.length === 0
                    ? "No garage estimate — payout uses the customer estimate."
                    : undefined
                }
                lines={detail.ops_estimate}
              />
            )}
          </div>
        </div>

        <div className="grid gap-2 rounded-lg bg-muted/60 p-3 text-sm sm:grid-cols-3">
          <Row label="Estimate basis" value={formatInr(estimateTotal)} />
          <Row
            label={claim.approved_amount_inr !== null ? "Approved" : "Triage payout"}
            value={formatInr(claim.approved_amount_inr ?? claim.estimated_payable_inr)}
          />
          <Row label="Customer share" value={formatInr(claim.customer_pays_inr)} />
        </div>
      </CardContent>
    </Card>
  )
}

function EstimateTable({
  lines,
  emptyLabel = "No lines.",
}: {
  lines: EstimateLine[]
  emptyLabel?: string
}) {
  if (lines.length === 0) {
    return (
      <p className="rounded-lg border border-dashed border-border px-2 py-3 text-center text-xs text-muted-foreground">
        {emptyLabel}
      </p>
    )
  }
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Item</TableHead>
          <TableHead className="text-right">Amount</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {lines.map((line, index) => (
          <TableRow key={`${line.item}-${index}`}>
            <TableCell className="py-1.5">
              <span className="block text-sm">{line.item}</span>
              <span className="text-xs text-muted-foreground">{line.part_type}</span>
            </TableCell>
            <TableCell className="py-1.5 text-right text-sm">
              {formatInr(line.amount_inr)}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-start justify-between gap-4">
      <span className="shrink-0 text-muted-foreground">{label}</span>
      <span className="text-right font-medium">{value}</span>
    </div>
  )
}
