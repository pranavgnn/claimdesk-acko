import { ChevronRightIcon, RefreshCwIcon, SearchIcon } from "lucide-react"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@workspace/ui/components/select"

import { PriorityBadge, StatusBadge } from "@/components/status-badge"
import type { QueueClaim, QueueFilters } from "@/lib/api"
import {
  CLAIM_TYPE_LABELS,
  CLAIM_TYPES,
  STATUS_LABELS,
  STATUS_OPTIONS,
  formatDate,
  relativeDays,
} from "@/lib/format"

const STATUS_ITEMS = [
  { value: "ALL", label: "All statuses" },
  ...STATUS_OPTIONS.map((status) => ({
    value: status,
    label: STATUS_LABELS[status],
  })),
]

const TYPE_ITEMS = [
  { value: "ALL", label: "All types" },
  ...CLAIM_TYPES.map((type) => ({
    value: type,
    label: CLAIM_TYPE_LABELS[type],
  })),
]

const PRIORITY_ITEMS = [
  { value: "ALL", label: "Any priority" },
  { value: "ESCALATED", label: "Escalated first" },
  { value: "NORMAL", label: "Normal only" },
]

export function QueuePanel({
  claims,
  filters,
  loading,
  selectedId,
  onFiltersChange,
  onRefresh,
  onSelect,
}: {
  claims: QueueClaim[]
  filters: QueueFilters
  loading: boolean
  selectedId: string | null
  onFiltersChange: (next: QueueFilters) => void
  onRefresh: () => void
  onSelect: (claimId: string) => void
}) {
  return (
    <div className="flex min-h-0 flex-col gap-3">
      <div className="grid gap-2">
        <div className="relative">
          <SearchIcon className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" />
          <Input
            className="pl-8"
            onChange={(event) =>
              onFiltersChange({ ...filters, search: event.target.value })
            }
            placeholder="Search claim, policy, name, reg…"
            value={filters.search ?? ""}
          />
        </div>
        <div className="grid grid-cols-3 gap-2">
          <Select
            items={STATUS_ITEMS}
            onValueChange={(value) =>
              onFiltersChange({ ...filters, status: String(value) })
            }
            value={filters.status ?? "ALL"}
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
          <Select
            items={TYPE_ITEMS}
            onValueChange={(value) =>
              onFiltersChange({ ...filters, claim_type: String(value) })
            }
            value={filters.claim_type ?? "ALL"}
          >
            <SelectTrigger className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {TYPE_ITEMS.map((item) => (
                <SelectItem key={item.value} value={item.value}>
                  {item.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Select
            items={PRIORITY_ITEMS}
            onValueChange={(value) =>
              onFiltersChange({ ...filters, priority: String(value) })
            }
            value={filters.priority ?? "ALL"}
          >
            <SelectTrigger className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {PRIORITY_ITEMS.map((item) => (
                <SelectItem key={item.value} value={item.value}>
                  {item.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      <div className="flex items-center justify-between px-0.5">
        <p className="text-xs text-muted-foreground">
          {loading ? "Loading…" : `${claims.length} claim${claims.length === 1 ? "" : "s"}`}
          <span className="hidden sm:inline"> · escalated first, oldest first</span>
        </p>
        <Button
          aria-label="Refresh queue"
          disabled={loading}
          onClick={onRefresh}
          size="icon-xs"
          variant="ghost"
        >
          <RefreshCwIcon className={loading ? "animate-spin" : undefined} />
        </Button>
      </div>

      <div className="flex max-h-[70svh] min-h-0 flex-col gap-1.5 overflow-y-auto pr-1 lg:max-h-[calc(100svh-13rem)]">
        {!loading && claims.length === 0 ? (
          <div className="rounded-xl border border-dashed border-border p-6 text-center text-sm text-muted-foreground">
            No claims match these filters.
          </div>
        ) : null}
        {claims.map((claim) => {
          const selected = claim.claim_id === selectedId
          return (
            <button
              className={`flex w-full items-start gap-2 rounded-xl border p-3 text-left transition-colors ${
                selected
                  ? "border-primary/50 bg-primary/5 ring-1 ring-primary/40"
                  : "border-border bg-card hover:bg-muted/60"
              }`}
              key={claim.claim_id}
              onClick={() => onSelect(claim.claim_id)}
              type="button"
            >
              <span className="flex min-w-0 flex-1 flex-col gap-1">
                <span className="flex flex-wrap items-center gap-1.5">
                  <span className="text-sm font-semibold">{claim.claim_id}</span>
                  <StatusBadge status={claim.status} />
                  {claim.priority === "ESCALATED" ? (
                    <PriorityBadge priority={claim.priority} />
                  ) : null}
                </span>
                <span className="truncate text-xs text-foreground">
                  {claim.holder_first_name} · {claim.make_model}
                </span>
                <span className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px] text-muted-foreground">
                  <span>{claim.reg_no}</span>
                  <span>·</span>
                  <span>{CLAIM_TYPE_LABELS[claim.claim_type]}</span>
                  <span>·</span>
                  <span title={formatDate(claim.reported_at.slice(0, 10))}>
                    {relativeDays(claim.reported_at)}
                  </span>
                  {claim.missing_documents.length > 0 ? (
                    <Badge className="h-4 px-1.5 text-[10px]" variant="secondary">
                      {claim.missing_documents.length} doc
                      {claim.missing_documents.length === 1 ? "" : "s"}
                    </Badge>
                  ) : null}
                </span>
              </span>
              <ChevronRightIcon className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
            </button>
          )
        })}
      </div>
    </div>
  )
}
