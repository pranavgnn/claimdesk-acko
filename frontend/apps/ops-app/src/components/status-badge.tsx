import { Badge } from "@workspace/ui/components/badge"

import {
  FLAG_HINTS,
  FLAG_LABELS,
  STATUS_CLASSES,
  STATUS_LABELS,
} from "@/lib/format"

export function StatusBadge({ status }: { status: string }) {
  return (
    <Badge className={STATUS_CLASSES[status] ?? "bg-muted text-muted-foreground"}>
      {STATUS_LABELS[status] ?? status.replaceAll("_", " ").toLowerCase()}
    </Badge>
  )
}

export function PriorityBadge({ priority }: { priority: string }) {
  if (priority !== "ESCALATED") {
    return <Badge variant="outline">Normal</Badge>
  }
  return (
    <Badge className="bg-rose-600 text-white dark:bg-rose-500">
      Escalated
    </Badge>
  )
}

export function FlagChips({ flags }: { flags: string[] }) {
  if (flags.length === 0) {
    return <span className="text-xs text-muted-foreground">No triage flags</span>
  }
  return (
    <div className="flex flex-wrap gap-1.5">
      {flags.map((flag) => (
        <Badge
          className="cursor-help border-border"
          key={flag}
          title={FLAG_HINTS[flag] ?? flag}
          variant="outline"
        >
          {FLAG_LABELS[flag] ?? flag}
        </Badge>
      ))}
    </div>
  )
}
