import { useState } from "react"
import { FlagIcon, LockIcon, MessageSquareIcon, StickyNoteIcon } from "lucide-react"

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

import type { ClaimDetail } from "@/lib/api"
import { STATUS_LABELS, STATUS_OPTIONS, formatInr } from "@/lib/format"

const TEXTAREA_CLASS =
  "min-h-20 w-full rounded-lg border border-input bg-transparent px-2.5 py-2 text-sm outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"

const APPROVAL_STATUSES = new Set(["FAST_TRACK_APPROVED", "APPROVED", "SETTLED"])

const STATUS_ITEMS = STATUS_OPTIONS.map((status) => ({
  value: status,
  label: STATUS_LABELS[status],
}))

export function ActionsPanel({
  detail,
  busy,
  readOnly,
  onNote,
  onPriority,
  onStatus,
}: {
  detail: ClaimDetail
  busy: boolean
  readOnly: boolean
  onNote: (note: string, customerVisible: boolean) => Promise<void>
  onPriority: (priority: "NORMAL" | "ESCALATED", reason: string | null) => Promise<void>
  onStatus: (payload: {
    status: string
    message: string | null
    approved_amount_inr: number | null
  }) => Promise<void>
}) {
  const claim = detail.claim
  const [status, setStatus] = useState(claim.status)
  const [message, setMessage] = useState("")
  const [amount, setAmount] = useState(
    String(claim.approved_amount_inr ?? claim.estimated_payable_inr)
  )
  const [note, setNote] = useState("")
  const [noteVisible, setNoteVisible] = useState(false)
  const [reason, setReason] = useState("")

  if (readOnly) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <LockIcon className="size-4" /> Read only
          </CardTitle>
          <CardDescription>
            This claim is {STATUS_LABELS[claim.status]?.toLowerCase() ?? "closed"}.
            Closed claims cannot be moved, noted, re-estimated or escalated. The
            audit trail stays available on the left.
          </CardDescription>
        </CardHeader>
      </Card>
    )
  }

  const showAmount = APPROVAL_STATUSES.has(status)
  const internalOnly = status === "REJECT_RECOMMENDED"
  const amountNumber = Number(amount)
  const amountInvalid =
    showAmount &&
    (!Number.isFinite(amountNumber) ||
      amountNumber < 0 ||
      amountNumber > detail.policy.idv_inr)

  return (
    <div className="flex flex-col gap-4">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <FlagIcon className="size-4" /> Move the claim
          </CardTitle>
          <CardDescription>
            Status changes are written to the audit trail. Customer-visible
            updates appear in tracking.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          <Select
            items={STATUS_ITEMS}
            onValueChange={(value) => setStatus(String(value))}
            value={status}
          >
            <SelectTrigger className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {STATUS_ITEMS.map((item) => (
                <SelectItem key={item.value} value={item.value}>
                  {item.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>

          {showAmount ? (
            <label className="flex flex-col gap-1.5">
              <span className="text-xs font-medium">
                Approved amount
                <span className="ml-1 font-normal text-muted-foreground">
                  (up to IDV {formatInr(detail.policy.idv_inr)})
                </span>
              </span>
              <Input
                min={0}
                onChange={(event) => setAmount(event.target.value)}
                type="number"
                value={amount}
              />
              {amountInvalid ? (
                <span className="text-xs text-destructive">
                  Enter an amount between ₹0 and the IDV.
                </span>
              ) : null}
            </label>
          ) : null}

          <label className="flex flex-col gap-1.5">
            <span className="text-xs font-medium">
              {internalOnly ? "Internal note" : "Message to the customer"}
            </span>
            <textarea
              className={TEXTAREA_CLASS}
              maxLength={2000}
              onChange={(event) => setMessage(event.target.value)}
              placeholder={
                internalOnly
                  ? "Reason for recommending rejection (internal only)."
                  : "Short update shown on the customer's tracking page."
              }
              value={message}
            />
            {internalOnly ? (
              <span className="text-xs text-muted-foreground">
                Rejection recommendations are never shown to the customer.
              </span>
            ) : null}
          </label>

          <Button
            disabled={busy || amountInvalid}
            onClick={async () => {
              await onStatus({
                status,
                message: internalOnly ? null : message.trim() || null,
                approved_amount_inr: showAmount ? Math.round(amountNumber) : null,
              })
              setMessage("")
            }}
            type="button"
          >
            Update status
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <StickyNoteIcon className="size-4" /> Add a note
          </CardTitle>
          <CardDescription>
            Private notes stay internal. Customer-visible notes become a message
            on the tracking timeline.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          <textarea
            className={TEXTAREA_CLASS}
            maxLength={4000}
            onChange={(event) => setNote(event.target.value)}
            placeholder="Called the customer about the estimate…"
            value={note}
          />
          <label className="flex cursor-pointer items-center gap-2 text-xs">
            <input
              checked={noteVisible}
              className="size-4 accent-neutral-600"
              onChange={(event) => setNoteVisible(event.target.checked)}
              type="checkbox"
            />
            Visible to the customer
          </label>
          <Button
            disabled={busy || !note.trim()}
            onClick={async () => {
              await onNote(note.trim(), noteVisible)
              setNote("")
              setNoteVisible(false)
            }}
            type="button"
            variant="outline"
          >
            <MessageSquareIcon /> Save note
          </Button>
        </CardContent>
      </Card>

      <Card className={claim.priority === "ESCALATED" ? "border-rose-300 dark:border-rose-500/40" : undefined}>
        <CardHeader>
          <CardTitle className="text-sm">Escalation</CardTitle>
          <CardDescription>
            Escalated claims jump to the top of the queue. The reason stays
            internal.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          {claim.priority === "ESCALATED" ? (
            <>
              <div className="rounded-lg bg-rose-500/10 px-3 py-2 text-xs text-rose-900 dark:text-rose-200">
                <p className="font-medium">Escalated</p>
                <p>{claim.escalation_reason}</p>
                <p className="mt-1 text-[11px] opacity-80">
                  by {claim.escalated_by || "ops"}
                </p>
              </div>
              <Button
                disabled={busy}
                onClick={() => onPriority("NORMAL", null)}
                type="button"
                variant="outline"
              >
                Remove escalation
              </Button>
            </>
          ) : (
            <>
              <Input
                maxLength={1000}
                onChange={(event) => setReason(event.target.value)}
                placeholder="Why does this need senior attention?"
                value={reason}
              />
              <Button
                disabled={busy || !reason.trim()}
                onClick={async () => {
                  await onPriority("ESCALATED", reason.trim())
                  setReason("")
                }}
                type="button"
                variant="destructive"
              >
                Escalate claim
              </Button>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
