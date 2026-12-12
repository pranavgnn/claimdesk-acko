import { useEffect, useState } from "react"
import { MoonIcon, ShieldCheckIcon, SunIcon } from "lucide-react"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"

import { useTheme } from "@/components/theme-provider"
import { ClaimForm } from "@/components/claim-form"
import { TrackingView } from "@/components/tracking-view"
import { VerifyPolicy } from "@/components/verify-policy"
import type { Policy } from "@/lib/api"

const LAST_CLAIM_KEY = "claimdesk.customer.lastClaim"

type View =
  | { kind: "home" }
  | { kind: "file"; policy: Policy }
  | { kind: "track"; claimId: string }

function readLastClaim(): string | null {
  try {
    return localStorage.getItem(LAST_CLAIM_KEY)
  } catch {
    return null
  }
}

export function App() {
  const { theme, setTheme } = useTheme()
  const [view, setView] = useState<View>({ kind: "home" })
  const [lastClaimId, setLastClaimId] = useState<string | null>(readLastClaim)

  useEffect(() => {
    const dark =
      theme === "dark" ||
      (theme === "system" &&
        window.matchMedia("(prefers-color-scheme: dark)").matches)
    document.title = "ClaimDesk — Customer"
    document.documentElement.classList.toggle("dark", dark)
  }, [theme])

  function rememberClaim(claimId: string) {
    setLastClaimId(claimId)
    try {
      localStorage.setItem(LAST_CLAIM_KEY, claimId)
    } catch {
      // Storage can be unavailable in private windows; tracking still works.
    }
  }

  return (
    <div className="flex min-h-svh flex-col bg-muted/30">
      <header className="sticky top-0 z-20 border-b border-border bg-background/90 backdrop-blur">
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-3 px-4 py-3">
          <button
            className="flex items-center gap-2 text-left"
            onClick={() => setView({ kind: "home" })}
            type="button"
          >
            <span className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <ShieldCheckIcon className="size-4.5" />
            </span>
            <span className="flex flex-col leading-tight">
              <span className="text-sm font-semibold tracking-tight">
                ClaimDesk
              </span>
              <span className="text-[11px] text-muted-foreground">
                Customer portal
              </span>
            </span>
          </button>
          <div className="flex items-center gap-2">
            {lastClaimId ? (
              <Button
                className="hidden sm:inline-flex"
                onClick={() => setView({ kind: "track", claimId: lastClaimId })}
                size="sm"
                variant="ghost"
              >
                {lastClaimId}
              </Button>
            ) : null}
            <Badge className="hidden md:inline-flex" variant="outline">
              Demo workspace
            </Badge>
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

      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-4 py-6 sm:py-8">
        {view.kind === "home" ? (
          <VerifyPolicy
            lastClaimId={lastClaimId}
            onTrack={(claimId) => {
              rememberClaim(claimId)
              setView({ kind: "track", claimId })
            }}
            onVerified={(policy) => setView({ kind: "file", policy })}
          />
        ) : null}

        {view.kind === "file" ? (
          <ClaimForm
            onBack={() => setView({ kind: "home" })}
            onFiled={(claimId) => {
              rememberClaim(claimId)
              setView({ kind: "track", claimId })
            }}
            policy={view.policy}
          />
        ) : null}

        {view.kind === "track" ? (
          <TrackingView
            claimId={view.claimId}
            key={view.claimId}
            onBack={() => setView({ kind: "home" })}
          />
        ) : null}
      </main>

      <footer className="border-t border-border bg-background">
        <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-4 text-xs text-muted-foreground">
          <span>
            ClaimDesk · Motor insurance claims demo. Payments are not connected.
          </span>
          <a
            className="font-medium text-foreground underline-offset-4 hover:underline"
            href="http://localhost:5174"
          >
            Open the ops console →
          </a>
        </div>
      </footer>
    </div>
  )
}
