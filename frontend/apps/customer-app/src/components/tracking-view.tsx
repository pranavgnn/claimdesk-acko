import { useCallback, useEffect, useMemo, useState } from "react"
import {
  ArrowLeftIcon,
  CheckCircle2Icon,
  ChevronRightIcon,
  ClockIcon,
  FileTextIcon,
  RefreshCwIcon,
} from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@workspace/ui/components/table"

import { CheckRow, SectionHeading } from "@/components/field"
import { StatusPill } from "@/components/status-pill"
import { api, ApiError, type Tracking } from "@/lib/api"
import {
  CLAIM_TYPE_LABEL,
  DOCUMENT_LABELS,
  REQUIRED_DOCUMENTS,
  formatDate,
  formatDateTime,
  formatInr,
  isTerminalStatus,
  statusStyle,
} from "@/lib/claims"

export function TrackingView({
  claimId,
  onBack,
}: {
  claimId: string
  onBack: () => void
}) {
  const [tracking, setTracking] = useState<Tracking | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [editingDocs, setEditingDocs] = useState(false)
  const [selectedDocs, setSelectedDocs] = useState<string[]>([])
  const [reloadVersion, setReloadVersion] = useState(0)

  const load = useCallback(() => {
    setReloadVersion((value) => value + 1)
  }, [])

  useEffect(() => {
    let cancelled = false
    api
      .getTracking(claimId)
      .then((result) => {
        if (cancelled) return
        setTracking(result)
        setSelectedDocs(result.documents_submitted)
        setError(null)
      })
      .catch((err) => {
        if (cancelled) return
        setError(err instanceof ApiError ? err.message : "Could not load the claim.")
      })
    return () => {
      cancelled = true
    }
  }, [claimId, reloadVersion])

  const requiredDocs = useMemo(() => {
    if (!tracking) return []
    const required = REQUIRED_DOCUMENTS[tracking.claim_type]
    if (tracking.documents_submitted.includes("KEY_MISPLACEMENT")) {
      return required.filter((code) => code !== "BOTH_KEYS")
    }
    return required
  }, [tracking])

  async function applyDocuments() {
    setBusy(true)
    setError(null)
    try {
      const next = selectedDocs.includes("KEY_MISPLACEMENT")
        ? [...selectedDocs.filter((code) => code !== "KEY_MISPLACEMENT"), "KEY_MISPLACEMENT"]
        : selectedDocs
      setTracking(await api.updateDocuments(claimId, next))
      setEditingDocs(false)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update documents.")
    } finally {
      setBusy(false)
    }
  }

  async function decide(decision: "proceed" | "withdraw") {
    setBusy(true)
    setError(null)
    try {
      setTracking(await api.ncbDecision(claimId, decision))
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save your decision.")
    } finally {
      setBusy(false)
    }
  }

  if (!tracking) {
    return (
      <Card className="mx-auto max-w-lg">
        <CardHeader>
          <CardTitle>{claimId}</CardTitle>
          <CardDescription>
            {error ?? "Loading your claim…"}
          </CardDescription>
        </CardHeader>
        <CardContent className="flex gap-2">
          <Button onClick={onBack} variant="outline">
            <ArrowLeftIcon /> Back
          </Button>
          {error ? (
            <Button onClick={() => void load()} variant="outline">
              <RefreshCwIcon /> Try again
            </Button>
          ) : null}
        </CardContent>
      </Card>
    )
  }

  const style = statusStyle(tracking.status)
  const amount =
    tracking.approved_amount_inr ?? tracking.estimated_payable_inr
  const timeline = [...tracking.timeline].reverse()
  const readOnly = isTerminalStatus(tracking.status)

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-1">
          <Button
            className="w-fit -ml-2"
            onClick={onBack}
            size="sm"
            type="button"
            variant="ghost"
          >
            <ArrowLeftIcon /> All claims
          </Button>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight">
              {tracking.claim_id}
            </h1>
            <StatusPill status={tracking.status} />
          </div>
          <p className="text-sm text-muted-foreground">
            {CLAIM_TYPE_LABEL[tracking.claim_type]} ·{" "}
            {tracking.vehicle.make_model} · {tracking.vehicle.reg_no}
          </p>
        </div>
        <div className="flex gap-2">
          <Button onClick={() => void load()} size="sm" variant="outline">
            <RefreshCwIcon /> Refresh
          </Button>
        </div>
      </div>

      {error ? (
        <p className="rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {error}
        </p>
      ) : null}

      <div className="grid gap-5 lg:grid-cols-[1.55fr_1fr] lg:items-start">
        <div className="flex flex-col gap-5">
          <Card className="border-primary/30 bg-primary/[0.03]">
            <CardHeader>
              <div className="flex items-start gap-3">
                <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-full bg-primary/10 text-primary">
                  <ChevronRightIcon />
                </span>
                <div className="flex flex-col gap-1">
                  <CardTitle>{tracking.next_step.title}</CardTitle>
                  <CardDescription>{tracking.next_step.detail}</CardDescription>
                </div>
              </div>
            </CardHeader>
            {!readOnly && tracking.next_step.action === "ADD_DOCUMENTS" ? (
              <CardContent className="flex flex-wrap items-center gap-2">
                <Button onClick={() => setEditingDocs(true)}>
                  <FileTextIcon /> Add documents
                </Button>
                <span className="text-xs text-muted-foreground">
                  You can add each item as it becomes available.
                </span>
              </CardContent>
            ) : null}
            {!readOnly && tracking.next_step.action === "NCB_DECISION" ? (
              <CardContent className="flex flex-wrap gap-2">
                <Button
                  disabled={busy}
                  onClick={() => void decide("proceed")}
                  type="button"
                >
                  Continue with the claim
                </Button>
                <Button
                  disabled={busy}
                  onClick={() => void decide("withdraw")}
                  type="button"
                  variant="outline"
                >
                  Withdraw the claim
                </Button>
              </CardContent>
            ) : null}
          </Card>

          <Card>
            <CardHeader>
              <SectionHeading
                action={
                  readOnly ? null : editingDocs ? (
                    <div className="flex gap-2">
                      <Button
                        onClick={() => {
                          setSelectedDocs(tracking.documents_submitted)
                          setEditingDocs(false)
                        }}
                        size="sm"
                        type="button"
                        variant="ghost"
                      >
                        Cancel
                      </Button>
                      <Button
                        disabled={busy}
                        onClick={() => void applyDocuments()}
                        size="sm"
                        type="button"
                      >
                        {busy ? "Saving…" : "Save documents"}
                      </Button>
                    </div>
                  ) : (
                    <Button
                      onClick={() => setEditingDocs(true)}
                      size="sm"
                      type="button"
                      variant="outline"
                    >
                      Edit checklist
                    </Button>
                  )
                }
                description={
                  readOnly
                    ? "This claim is closed, so the checklist is read-only."
                    : tracking.missing_documents.length > 0
                      ? `Still needed: ${tracking.missing_documents
                          .map((code) => DOCUMENT_LABELS[code] ?? code)
                          .join(", ")}`
                      : "All required documents are with us."
                }
                title="Documents"
              />
            </CardHeader>
            <CardContent className="grid gap-2 sm:grid-cols-2">
              {requiredDocs.map((code) => (
                <CheckRow
                  checked={selectedDocs.includes(code)}
                  disabled={!editingDocs}
                  hint={DOCUMENT_LABELS[code]}
                  key={code}
                  label={code.replaceAll("_", " ")}
                  onChange={(next) =>
                    setSelectedDocs((current) =>
                      next
                        ? [...new Set([...current, code])]
                        : current.filter((item) => item !== code)
                    )
                  }
                />
              ))}
              {selectedDocs.includes("KEY_MISPLACEMENT") ? (
                <CheckRow
                  checked
                  disabled={!editingDocs}
                  hint="Shared privately with the claims team."
                  label="Misplaced-key note"
                  onChange={() => undefined}
                />
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <SectionHeading
                description="Updates visible to you. Internal notes stay private."
                title="Claim history"
              />
            </CardHeader>
            <CardContent>
              {timeline.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No updates yet. We will add them here as the claim progresses.
                </p>
              ) : (
                <ol className="relative flex flex-col gap-4 border-l border-border pl-5">
                  {timeline.map((entry, index) => (
                    <li className="relative" key={`${entry.at}-${index}`}>
                      <span
                        className={`absolute top-1 -left-[26px] size-2.5 rounded-full ring-4 ring-background ${
                          index === 0 ? "bg-primary" : "bg-muted-foreground/40"
                        }`}
                      />
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-sm font-medium">{entry.title}</p>
                        <span className="text-xs text-muted-foreground">
                          {formatDateTime(entry.at)}
                        </span>
                      </div>
                      <p className="text-sm text-muted-foreground">
                        {entry.detail}
                      </p>
                    </li>
                  ))}
                </ol>
              )}
            </CardContent>
          </Card>
        </div>

        <div className="flex flex-col gap-5">
          <Card>
            <CardHeader>
              <CardTitle>Payout estimate</CardTitle>
              <CardDescription>{style.description}</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              <div className="flex items-baseline justify-between gap-2">
                <span className="text-sm text-muted-foreground">
                  {tracking.approved_amount_inr !== null
                    ? "Approved amount"
                    : "Estimated payable"}
                </span>
                <span className="text-2xl font-semibold tracking-tight">
                  {formatInr(amount)}
                </span>
              </div>
              <div className="grid gap-2 border-t border-border pt-3 text-sm">
                {tracking.claim_type !== "theft" ? (
                  <Row
                    label="Repair estimate"
                    value={formatInr(tracking.estimate_total_inr)}
                  />
                ) : null}
                <Row
                  label="Your share"
                  value={formatInr(tracking.customer_pays_inr)}
                />
                <Row
                  label="Settlement"
                  value={
                    tracking.settlement_mode === "CASHLESS"
                      ? "Cashless garage"
                      : tracking.settlement_mode === "IDV_SETTLEMENT"
                        ? "IDV settlement"
                        : "Reimbursement"
                  }
                />
                {tracking.garage ? (
                  <Row
                    label="Garage"
                    value={`${tracking.garage.name}${
                      tracking.garage.network ? " · network" : ""
                    }`}
                  />
                ) : null}
              </div>
              <p className="text-xs text-muted-foreground">
                {tracking.claim_type === "theft"
                  ? "The ₹1,000 policy excess is deducted from the IDV."
                  : "Depreciation and the ₹1,000 policy excess are deducted from the repair estimate."}
              </p>
              {tracking.ncb_confirmed ? (
                <p className="flex items-center gap-1.5 rounded-lg bg-muted px-2.5 py-2 text-xs text-muted-foreground">
                  <CheckCircle2Icon className="size-3.5" /> You confirmed the
                  no-claim-bonus impact.
                </p>
              ) : null}
              {tracking.customer_estimate.length > 0 ? (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Item</TableHead>
                      <TableHead className="text-right">Amount</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {tracking.customer_estimate.map((line, index) => (
                      <TableRow key={`${line.item}-${index}`}>
                        <TableCell className="py-1.5">
                          <span className="block text-sm">{line.item}</span>
                          <span className="text-xs text-muted-foreground">
                            {line.part_type}
                          </span>
                        </TableCell>
                        <TableCell className="py-1.5 text-right text-sm">
                          {formatInr(line.amount_inr)}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Incident & policy</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-2 text-sm">
              <Row label="Incident date" value={formatDate(tracking.incident_date)} />
              <Row label="Reported" value={formatDateTime(tracking.reported_at)} />
              <Row label="Policy" value={tracking.policy_no} />
              <Row
                label="Vehicle registered"
                value={formatDate(tracking.vehicle.first_registration_date)}
              />
              <Row label="Holder" value={tracking.holder_first_name} />
              <Row
                label="Last update"
                value={formatDateTime(tracking.status_updated_at)}
              />
            </CardContent>
          </Card>

          <p className="flex items-start gap-2 px-1 text-xs text-muted-foreground">
            <ClockIcon className="mt-0.5 size-3.5 shrink-0" />
            Payout estimates follow your policy&apos;s depreciation and excess.
            The final amount is confirmed after the garage assessment.
          </p>
        </div>
      </div>
    </div>
  )
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-start justify-between gap-4">
      <span className="text-muted-foreground">{label}</span>
      <span className="text-right font-medium">{value}</span>
    </div>
  )
}
