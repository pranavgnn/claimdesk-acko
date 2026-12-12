import { useEffect, useMemo, useState } from "react"
import { ArrowLeftIcon, PlusIcon, TrashIcon } from "lucide-react"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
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

import { CheckRow, Field, SectionHeading } from "@/components/field"
import { api, ApiError, type ClaimType, type EstimateLine, type Garage, type Policy } from "@/lib/api"
import {
  ALL_DOCUMENTS,
  CAUSES,
  CLAIM_TYPES,
  DOCUMENT_LABELS,
  PART_TYPES,
  REQUIRED_DOCUMENTS,
  formatInr,
} from "@/lib/claims"

const TEXTAREA_CLASS =
  "min-h-24 w-full rounded-lg border border-input bg-transparent px-2.5 py-2 text-sm outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"

const DEFAULT_CAUSE: Record<ClaimType, string> = {
  accident: "collision",
  fire: "fire",
  theft: "theft",
  flood: "flood",
  glass: "glass_breakage",
}

function todayIso(): string {
  return new Date().toISOString().slice(0, 10)
}

export function ClaimForm({
  policy,
  onBack,
  onFiled,
}: {
  policy: Policy
  onBack: () => void
  onFiled: (claimId: string) => void
}) {
  const [claimType, setClaimType] = useState<ClaimType>("accident")
  const [incidentDate, setIncidentDate] = useState(todayIso())
  const [description, setDescription] = useState("")
  const [garageId, setGarageId] = useState("none")
  const [garages, setGarages] = useState<Garage[]>([])
  const [documents, setDocuments] = useState<string[]>([])
  const [validLicence, setValidLicence] = useState(true)
  const [alcohol, setAlcohol] = useState(false)
  const [commercial, setCommercial] = useState(false)
  const [cause, setCause] = useState("collision")
  const [keyMisplaced, setKeyMisplaced] = useState(false)
  const [keyNote, setKeyNote] = useState("")
  const [estimate, setEstimate] = useState<EstimateLine[]>([])
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api
      .listGarages(policy.city)
      .then(setGarages)
      .catch(() => setGarages([]))
  }, [policy.city])

  function selectClaimType(next: ClaimType) {
    setClaimType(next)
    setCause(DEFAULT_CAUSE[next])
    setDocuments((current) =>
      current.filter((code) => (ALL_DOCUMENTS as readonly string[]).includes(code))
    )
    if (next === "theft") setGarageId("none")
  }

  const isTheft = claimType === "theft"
  const requiredDocs = useMemo(() => {
    if (isTheft && keyMisplaced) {
      return REQUIRED_DOCUMENTS.theft.filter((code) => code !== "BOTH_KEYS")
    }
    return REQUIRED_DOCUMENTS[claimType]
  }, [claimType, isTheft, keyMisplaced])

  const garageItems = [
    { value: "none", label: "Choose a garage later" },
    ...garages.map((garage) => ({
      value: garage.garage_id,
      label: `${garage.name}${garage.network ? " · network" : ""}`,
    })),
  ]

  function toggleDocument(code: string, next: boolean) {
    setDocuments((current) =>
      next
        ? [...new Set([...current, code])]
        : current.filter((item) => item !== code)
    )
  }

  function updateLine(index: number, patch: Partial<EstimateLine>) {
    setEstimate((current) =>
      current.map((line, position) =>
        position === index ? { ...line, ...patch } : line
      )
    )
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault()
    setError(null)
    if (!description.trim()) {
      setError("Tell us briefly what happened.")
      return
    }
    if (isTheft && keyMisplaced && !keyNote.trim()) {
      setError("Describe when and where the key was misplaced.")
      return
    }
    const invalidLine = estimate.find(
      (line) => !line.item.trim() || line.amount_inr < 0
    )
    if (invalidLine) {
      setError("Every estimate line needs a description and a valid amount.")
      return
    }
    const documentsToSend = isTheft && keyMisplaced
      ? [...documents, "KEY_MISPLACEMENT"]
      : documents

    setBusy(true)
    try {
      const created = await api.createClaim({
        policy_no: policy.policy_no,
        claim_type: claimType,
        incident_date: incidentDate,
        description: description.trim(),
        garage_id: isTheft || garageId === "none" ? null : garageId,
        declarations: {
          driver_had_valid_licence: validLicence,
          alcohol_involved: alcohol,
          commercial_use: commercial,
          cause,
          key_misplaced: isTheft && keyMisplaced,
          key_misplacement_note: isTheft && keyMisplaced ? keyNote.trim() : null,
        },
        documents_submitted: documentsToSend,
        estimate: estimate
          .filter((line) => line.item.trim())
          .map((line) => ({ ...line, item: line.item.trim() })),
      })
      onFiled(created.claim_id)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not file the claim.")
      setBusy(false)
    }
  }

  return (
    <form className="flex flex-col gap-5" onSubmit={handleSubmit}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-col gap-1">
          <Button
            className="w-fit -ml-2"
            onClick={onBack}
            size="sm"
            type="button"
            variant="ghost"
          >
            <ArrowLeftIcon /> Back
          </Button>
          <h1 className="text-2xl font-semibold tracking-tight">File a claim</h1>
          <p className="text-sm text-muted-foreground">
            {policy.policy_no} · {policy.vehicle.make_model} ·{" "}
            {policy.vehicle.reg_no}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge variant="outline">IDV {formatInr(policy.idv_inr)}</Badge>
          {policy.zero_dep_addon ? (
            <Badge variant="outline">Zero depreciation</Badge>
          ) : null}
          <Badge variant="outline">{policy.city}</Badge>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>What happened?</CardTitle>
          <CardDescription>
            Pick the type of claim. It decides which documents we need.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2">
          {CLAIM_TYPES.map((type) => {
            const selected = claimType === type.value
            return (
              <button
                className={`flex flex-col items-start gap-1 rounded-xl border p-3 text-left transition-colors ${
                  selected
                    ? "border-primary bg-primary/5 ring-1 ring-primary"
                    : "border-border hover:bg-muted/60"
                }`}
                key={type.value}
                onClick={() => selectClaimType(type.value)}
                type="button"
              >
                <span className="text-sm font-semibold">{type.label}</span>
                <span className="text-xs text-muted-foreground">{type.blurb}</span>
              </button>
            )
          })}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Incident details</CardTitle>
          <CardDescription>
            Dates are in Indian Standard Time. Estimates are optional and can be
            added later.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <Field label="Date of incident" htmlFor="incident-date">
            <Input
              id="incident-date"
              max={todayIso()}
              onChange={(event) => setIncidentDate(event.target.value)}
              required
              type="date"
              value={incidentDate}
            />
          </Field>
          <Field label="Cause" htmlFor="cause">
            <Select
              items={CAUSES}
              onValueChange={(value) => setCause(String(value))}
              value={cause}
            >
              <SelectTrigger className="w-full" id="cause">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {CAUSES.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    {option.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
          <Field
            className="sm:col-span-2"
            hint="Include the road, landmark and what was damaged."
            label="Description"
            htmlFor="description"
          >
            <textarea
              className={TEXTAREA_CLASS}
              id="description"
              maxLength={4000}
              onChange={(event) => setDescription(event.target.value)}
              placeholder="On the way home from work, another car changed lanes and hit the front-left door…"
              required
              value={description}
            />
          </Field>
        </CardContent>
      </Card>

      {!isTheft ? (
        <Card>
          <CardHeader>
            <CardTitle>Preferred garage</CardTitle>
            <CardDescription>
              Network garages support cashless settlement. You can change this
              later with the claims team.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Select
              items={garageItems}
              onValueChange={(value) => setGarageId(String(value))}
              value={garageId}
            >
              <SelectTrigger className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {garageItems.map((item) => (
                  <SelectItem key={item.value} value={item.value}>
                    {item.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>Theft details</CardTitle>
            <CardDescription>
              Theft claims are settled at the insured declared value less the
              policy excess. No garage selection is needed.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            <CheckRow
              checked={keyMisplaced}
              hint="If a key was lost or left somewhere rather than stolen, tell us where and when."
              label="The key was misplaced rather than stolen with the vehicle"
              onChange={setKeyMisplaced}
            />
            {keyMisplaced ? (
              <Field
                hint="This note is for the claims team only."
                label="When and where was the key misplaced?"
                htmlFor="key-note"
              >
                <textarea
                  className={TEXTAREA_CLASS}
                  id="key-note"
                  maxLength={2000}
                  onChange={(event) => setKeyNote(event.target.value)}
                  placeholder="Left in the locker at the gym on 3 December around 7 pm."
                  required
                  value={keyNote}
                />
              </Field>
            ) : null}
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Declarations</CardTitle>
          <CardDescription>
            We check these against the policy. Some answers make the claim
            non-payable under the policy terms.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-2">
          <CheckRow
            checked={validLicence}
            hint="Everyone driving at the time of the incident held a valid licence."
            label="A valid driving licence was held"
            onChange={setValidLicence}
          />
          <CheckRow
            checked={alcohol}
            label="Alcohol or drugs were involved"
            onChange={setAlcohol}
          />
          <CheckRow
            checked={commercial}
            label="The vehicle was being used for commercial purposes"
            onChange={setCommercial}
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Document checklist</CardTitle>
          <CardDescription>
            Tick what you have ready. Missing items stay visible in your tracking
            page so you can add them later.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-2 sm:grid-cols-2">
          {requiredDocs.map((code) => (
            <CheckRow
              badge={
                <Badge className="h-4 px-1.5" variant="secondary">
                  Required
                </Badge>
              }
              checked={documents.includes(code)}
              hint={DOCUMENT_LABELS[code]}
              key={code}
              label={code.replaceAll("_", " ")}
              onChange={(next) => toggleDocument(code, next)}
            />
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <SectionHeading
            description="Add the repair estimate line by line. This is separate from the document checklist."
            title="Repair estimate"
          />
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          {estimate.length === 0 ? (
            <p className="rounded-lg border border-dashed border-border px-3 py-6 text-center text-sm text-muted-foreground">
              No estimate lines yet. You can add them now or bring them later.
            </p>
          ) : null}
          {estimate.map((line, index) => (
            <div
              className="grid gap-2 sm:grid-cols-[1fr_150px_140px_auto]"
              key={index}
            >
              <Input
                onChange={(event) => updateLine(index, { item: event.target.value })}
                placeholder="Front-left door"
                value={line.item}
              />
              <Select
                items={PART_TYPES.map((part) => ({ value: part, label: part }))}
                onValueChange={(value) =>
                  updateLine(index, { part_type: String(value) })
                }
                value={line.part_type}
              >
                <SelectTrigger className="w-full">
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
                placeholder="Amount (₹)"
                type="number"
                value={line.amount_inr || ""}
              />
              <Button
                onClick={() =>
                  setEstimate((current) =>
                    current.filter((_, position) => position !== index)
                  )
                }
                size="icon"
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
              setEstimate((current) => [
                ...current,
                { item: "", part_type: "metal", amount_inr: 0 },
              ])
            }
            type="button"
            variant="outline"
          >
            <PlusIcon /> Add line
          </Button>
          {estimate.length > 0 ? (
            <p className="text-sm text-muted-foreground">
              Total estimate:{" "}
              <span className="font-medium text-foreground">
                {formatInr(
                  estimate.reduce((sum, line) => sum + (line.amount_inr || 0), 0)
                )}
              </span>
            </p>
          ) : null}
        </CardContent>
      </Card>

      {error ? (
        <p className="rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {error}
        </p>
      ) : null}

      <CardFooter className="flex flex-wrap items-center justify-end gap-2 rounded-xl border border-border bg-card px-4 py-3">
        <p className="mr-auto text-xs text-muted-foreground">
          Submitting sends this to the claims queue. You can add documents later.
        </p>
        <Button onClick={onBack} type="button" variant="outline">
          Cancel
        </Button>
        <Button disabled={busy} type="submit">
          {busy ? "Filing…" : "Submit claim"}
        </Button>
      </CardFooter>
    </form>
  )
}
