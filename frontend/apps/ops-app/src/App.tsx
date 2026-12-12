import { useCallback, useEffect, useState } from "react"
import { MoonIcon, RotateCcwIcon, ShieldCheckIcon, SunIcon } from "lucide-react"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"

import { ClaimDetailPanel } from "@/components/claim-detail"
import { QueuePanel } from "@/components/queue-panel"
import { useTheme } from "@/components/theme-provider"
import {
  api,
  ApiError,
  type ClaimDetail,
  type EstimateLine,
  type QueueClaim,
  type QueueFilters,
} from "@/lib/api"

const DEFAULT_FILTERS: QueueFilters = {
  search: "",
  status: "ALL",
  claim_type: "ALL",
  priority: "ALL",
}

export function App() {
  const { theme, setTheme } = useTheme()
  const [filters, setFilters] = useState<QueueFilters>(DEFAULT_FILTERS)
  const [debouncedSearch, setDebouncedSearch] = useState("")
  const [claims, setClaims] = useState<QueueClaim[]>([])
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [detail, setDetail] = useState<ClaimDetail | null>(null)
  const [loadingQueue, setLoadingQueue] = useState(true)
  const [loadingDetail, setLoadingDetail] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [refreshVersion, setRefreshVersion] = useState(0)
  const [resetOpen, setResetOpen] = useState(false)

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(filters.search ?? ""), 250)
    return () => clearTimeout(timer)
  }, [filters.search])

  useEffect(() => {
    let cancelled = false
    api
      .listClaims({
        search: debouncedSearch,
        status: filters.status,
        claim_type: filters.claim_type,
        priority: filters.priority,
      })
      .then((result) => {
        if (cancelled) return
        setClaims(result)
        setError(null)
      })
      .catch((err) => {
        if (cancelled) return
        setClaims([])
        setError(err instanceof ApiError ? err.message : "Could not load the queue.")
      })
      .finally(() => {
        if (!cancelled) setLoadingQueue(false)
      })
    return () => {
      cancelled = true
    }
  }, [
    debouncedSearch,
    filters.status,
    filters.claim_type,
    filters.priority,
    refreshVersion,
  ])

  const activeId =
    selectedId && claims.some((claim) => claim.claim_id === selectedId)
      ? selectedId
      : (claims[0]?.claim_id ?? null)
  const shownDetail =
    detail && activeId && detail.claim.claim_id === activeId ? detail : null

  useEffect(() => {
    if (!activeId) return
    let cancelled = false
    api
      .getClaim(activeId)
      .then((result) => {
        if (!cancelled) setDetail(result)
      })
      .catch((err) => {
        if (!cancelled)
          setError(err instanceof ApiError ? err.message : "Could not load the claim.")
      })
      .finally(() => {
        if (!cancelled) setLoadingDetail(false)
      })
    return () => {
      cancelled = true
    }
  }, [activeId, refreshVersion])

  useEffect(() => {
    const dark =
      theme === "dark" ||
      (theme === "system" &&
        window.matchMedia("(prefers-color-scheme: dark)").matches)
    document.documentElement.classList.toggle("dark", dark)
  }, [theme])

  const refresh = useCallback(() => {
    setLoadingQueue(true)
    setLoadingDetail(true)
    setRefreshVersion((value) => value + 1)
  }, [])

  async function run<T>(action: () => Promise<T>, success?: string) {
    setBusy(true)
    setError(null)
    try {
      const result = await action()
      if (success) setNotice(success)
      refresh()
      return result
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The action failed.")
      return null
    } finally {
      setBusy(false)
    }
  }

  const counts = {
    total: claims.length,
    escalated: claims.filter((claim) => claim.priority === "ESCALATED").length,
    docs: claims.filter((claim) => claim.status === "DOCS_PENDING").length,
  }

  return (
    <div className="flex min-h-svh flex-col bg-muted/30">
      <header className="sticky top-0 z-30 border-b border-border bg-background/90 backdrop-blur">
        <div className="mx-auto flex w-full max-w-[1500px] flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-2">
            <span className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <ShieldCheckIcon className="size-4.5" />
            </span>
            <span className="flex flex-col leading-tight">
              <span className="text-sm font-semibold tracking-tight">ClaimDesk</span>
              <span className="text-[11px] text-muted-foreground">Ops console</span>
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline">Queue {counts.total}</Badge>
            {counts.escalated > 0 ? (
              <Badge className="bg-rose-600 text-white dark:bg-rose-500">
                {counts.escalated} escalated
              </Badge>
            ) : null}
            {counts.docs > 0 ? (
              <Badge className="bg-amber-100 text-amber-900 dark:bg-amber-500/20 dark:text-amber-200">
                {counts.docs} awaiting docs
              </Badge>
            ) : null}
            <a
              className="hidden text-xs font-medium text-muted-foreground underline-offset-4 hover:underline md:inline"
              href="http://localhost:5173"
            >
              Customer portal →
            </a>
            <Button
              aria-label="Reset demo data"
              onClick={() => setResetOpen(true)}
              size="sm"
              variant="outline"
            >
              <RotateCcwIcon /> Reset demo
            </Button>
            <Button
              aria-label="Toggle theme"
              onClick={() =>
                setTheme(
                  theme === "dark"
                    ? "light"
                    : theme === "light"
                      ? "dark"
                      : window.matchMedia("(prefers-color-scheme: dark)").matches
                        ? "light"
                        : "dark"
                )
              }
              size="icon"
              variant="outline"
            >
              {theme === "dark" ? <SunIcon /> : <MoonIcon />}
            </Button>
          </div>
        </div>
      </header>

      {notice ? (
        <div className="border-b border-emerald-300/50 bg-emerald-50 px-4 py-2 text-center text-xs text-emerald-900 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-200">
          <div className="mx-auto flex max-w-[1500px] items-center justify-between gap-2">
            <span>{notice}</span>
            <button
              className="font-medium underline-offset-2 hover:underline"
              onClick={() => setNotice(null)}
              type="button"
            >
              Dismiss
            </button>
          </div>
        </div>
      ) : null}

      {error && !detail ? (
        <div className="border-b border-destructive/30 bg-destructive/10 px-4 py-2 text-center text-xs text-destructive">
          {error}
        </div>
      ) : null}

      <main className="mx-auto grid w-full max-w-[1500px] flex-1 gap-4 px-4 py-4 lg:grid-cols-[350px_minmax(0,1fr)]">
        <Card className="h-fit lg:sticky lg:top-[4.5rem]">
          <CardHeader className="pb-3">
            <CardTitle className="text-sm">Claims queue</CardTitle>
          </CardHeader>
          <CardContent>
            <QueuePanel
              claims={claims}
              filters={filters}
              loading={loadingQueue}
              onFiltersChange={setFilters}
              onRefresh={refresh}
              onSelect={(claimId) => {
                setLoadingDetail(true)
                setSelectedId(claimId)
              }}
              selectedId={activeId}
            />
          </CardContent>
        </Card>

        <div className="min-w-0">
          {loadingDetail && !shownDetail ? (
            <Card className="flex min-h-[40svh] items-center justify-center">
              <CardContent className="py-10 text-sm text-muted-foreground">
                Loading claim…
              </CardContent>
            </Card>
          ) : (
            <ClaimDetailPanel
              busy={busy}
              detail={shownDetail}
              error={error}
              onEstimateSave={async (lines: EstimateLine[]) => {
                if (!detail) return
                const result = await run(
                  () => api.updateEstimate(detail.claim.claim_id, lines),
                  "Garage estimate updated."
                )
                if (result) setDetail(result)
              }}
              onNote={async (note, customerVisible) => {
                if (!detail) return
                const result = await run(
                  () =>
                    api.addNote(detail.claim.claim_id, {
                      note,
                      customer_visible: customerVisible,
                    }),
                  customerVisible ? "Message sent to the customer." : "Private note saved."
                )
                if (result) setDetail(result)
              }}
              onPriority={async (priority, reason) => {
                if (!detail) return
                const result = await run(
                  () =>
                    api.setPriority(detail.claim.claim_id, {
                      priority,
                      reason,
                    }),
                  priority === "ESCALATED"
                    ? "Claim escalated to the top of the queue."
                    : "Escalation cleared."
                )
                if (result) setDetail(result)
              }}
              onRefresh={refresh}
              onStatus={async ({ status, message, approved_amount_inr }) => {
                if (!detail) return
                const result = await run(
                  () =>
                    api.updateStatus(detail.claim.claim_id, {
                      status,
                      message,
                      approved_amount_inr,
                    }),
                  "Status updated."
                )
                if (result) setDetail(result)
              }}
            />
          )}
        </div>
      </main>

      <Dialog onOpenChange={setResetOpen} open={resetOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Reset demo data?</DialogTitle>
            <DialogDescription>
              This removes every claim filed during the demo and restores the
              seeded policies, garages and 13 claims. The action cannot be undone.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button onClick={() => setResetOpen(false)} variant="outline">
              Cancel
            </Button>
            <Button
              disabled={busy}
              onClick={async () => {
                const ok = await run(() => api.resetDemo(), "Demo data restored to the seed.")
                if (ok) {
                  setFilters(DEFAULT_FILTERS)
                  setDebouncedSearch("")
                  setSelectedId(null)
                  setDetail(null)
                }
                setResetOpen(false)
              }}
              variant="destructive"
            >
              {busy ? "Resetting…" : "Reset data"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
