import { useEffect, useState } from "react"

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

import { Field } from "@/components/field"
import { api, ApiError, type Policy } from "@/lib/api"
import { formatInr } from "@/lib/claims"

interface VerifyPolicyProps {
  onVerified: (policy: Policy) => void
  onTrack: (claimId: string) => void
  lastClaimId: string | null
}

export function VerifyPolicy({
  onVerified,
  onTrack,
  lastClaimId,
}: VerifyPolicyProps) {
  const [policyNo, setPolicyNo] = useState("")
  const [regNo, setRegNo] = useState("")
  const [trackId, setTrackId] = useState(lastClaimId ?? "")
  const [policies, setPolicies] = useState<Policy[]>([])
  const [error, setError] = useState<string | null>(null)
  const [trackError, setTrackError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api
      .listPolicies()
      .then(setPolicies)
      .catch(() => setPolicies([]))
  }, [])

  async function handleVerify(event: React.FormEvent) {
    event.preventDefault()
    setError(null)
    setBusy(true)
    try {
      onVerified(await api.verifyPolicy(policyNo.trim(), regNo.trim()))
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not verify the policy.")
    } finally {
      setBusy(false)
    }
  }

  function applyDemoPolicy(policy: Policy) {
    setPolicyNo(policy.policy_no)
    setRegNo(policy.vehicle.reg_no)
    setError(null)
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[1.1fr_1fr] lg:items-start">
      <div className="flex flex-col gap-5 pt-2">
        <div className="flex flex-col gap-3">
          <Badge className="w-fit" variant="outline">
            Motor claims · India
          </Badge>
          <h1 className="text-3xl font-semibold tracking-tight text-balance sm:text-4xl">
            File a claim in minutes. Track every step.
          </h1>
          <p className="max-w-prose text-sm leading-relaxed text-muted-foreground sm:text-base">
            Verify your policy, tell us what happened, and upload the document
            checklist. ClaimDesk routes your claim to the right team and keeps
            the status timeline updated here.
          </p>
        </div>

        <div className="grid gap-3 sm:grid-cols-3">
          {[
            ["Verify", "Policy and vehicle registration."],
            ["Describe", "Incident, garage and documents."],
            ["Track", "Status, payout estimate, next step."],
          ].map(([title, copy], index) => (
            <div
              className="rounded-xl border border-border bg-card p-3"
              key={title}
            >
              <span className="text-xs font-medium text-muted-foreground">
                Step {index + 1}
              </span>
              <p className="text-sm font-semibold">{title}</p>
              <p className="text-xs text-muted-foreground">{copy}</p>
            </div>
          ))}
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Try a demo policy</CardTitle>
            <CardDescription>
              Seeded customers you can use to walk through the flow.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {policies.slice(0, 4).map((policy) => (
              <Button
                key={policy.policy_no}
                onClick={() => applyDemoPolicy(policy)}
                size="sm"
                type="button"
                variant="outline"
              >
                {policy.policy_no} · {policy.vehicle.make_model}
              </Button>
            ))}
            {policies.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                Start the API to load the seeded policies.
              </p>
            ) : null}
          </CardContent>
        </Card>
      </div>

      <div className="flex flex-col gap-4">
        <Card>
          <CardHeader>
            <CardTitle>Start a new claim</CardTitle>
            <CardDescription>
              Enter the policy number and the registration plate exactly as they
              appear on your documents.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form className="flex flex-col gap-4" onSubmit={handleVerify}>
              <Field label="Policy number" htmlFor="policy-no">
                <Input
                  autoComplete="off"
                  id="policy-no"
                  onChange={(event) => setPolicyNo(event.target.value)}
                  placeholder="MP-1001"
                  required
                  value={policyNo}
                />
              </Field>
              <Field
                hint="Spaces and lowercase letters are fine."
                label="Vehicle registration"
                htmlFor="reg-no"
              >
                <Input
                  autoComplete="off"
                  id="reg-no"
                  onChange={(event) => setRegNo(event.target.value)}
                  placeholder="KA-01-AB-1234"
                  required
                  value={regNo}
                />
              </Field>
              {error ? (
                <p className="rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive">
                  {error}
                </p>
              ) : null}
              <Button disabled={busy} size="lg" type="submit">
                {busy ? "Checking…" : "Verify policy"}
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Track an existing claim</CardTitle>
            <CardDescription>
              Use the reference we gave you, for example <code>CL-0101</code>.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form
              className="flex flex-col gap-3"
              onSubmit={(event) => {
                event.preventDefault()
                setTrackError(null)
                if (!trackId.trim()) {
                  setTrackError("Enter a claim reference.")
                  return
                }
                onTrack(trackId.trim().toUpperCase())
              }}
            >
              <Input
                onChange={(event) => setTrackId(event.target.value)}
                placeholder="CL-0101"
                value={trackId}
              />
              {trackError ? (
                <p className="text-sm text-destructive">{trackError}</p>
              ) : null}
              <Button type="submit" variant="outline">
                Open claim
              </Button>
            </form>
          </CardContent>
        </Card>

        <p className="px-1 text-xs text-muted-foreground">
          Files are reviewed by a claims specialist. Estimates shown are
          indicative until the garage assessment is approved. Example payout
          basis starts from an IDV of {formatInr(650000)} on the demo policies.
        </p>
      </div>
    </div>
  )
}
