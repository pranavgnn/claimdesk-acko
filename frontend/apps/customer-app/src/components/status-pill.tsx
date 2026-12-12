import { Badge } from "@workspace/ui/components/badge"

import { statusStyle } from "@/lib/claims"

export function StatusPill({ status }: { status: string }) {
  const style = statusStyle(status)
  return (
    <Badge className={style.className} variant="secondary">
      {style.label}
    </Badge>
  )
}
