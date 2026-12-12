-- ClaimDesk schema. Applied idempotently at startup.

CREATE TABLE IF NOT EXISTS policies (
    policy_no               text PRIMARY KEY,
    holder_first_name       text NOT NULL,
    city                    text NOT NULL,
    make_model              text NOT NULL,
    reg_no                  text NOT NULL,
    first_registration_date date NOT NULL,
    idv_inr                 integer NOT NULL,
    start_date              date NOT NULL,
    end_date                date NOT NULL,
    zero_dep_addon          boolean NOT NULL,
    ncb_percent             numeric NOT NULL,
    base_od_premium_inr     integer NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS policies_reg_no_idx ON policies (reg_no);

CREATE TABLE IF NOT EXISTS garages (
    garage_id text PRIMARY KEY,
    name      text NOT NULL,
    city      text NOT NULL,
    network   boolean NOT NULL
);

CREATE SEQUENCE IF NOT EXISTS claim_id_seq START WITH 200;

CREATE TABLE IF NOT EXISTS claims (
    claim_id               text PRIMARY KEY,
    policy_no              text NOT NULL REFERENCES policies (policy_no),
    claim_type             text NOT NULL,
    incident_date          date NOT NULL,
    reported_at            timestamp NOT NULL,
    garage_id              text REFERENCES garages (garage_id),
    description            text NOT NULL,
    declarations           jsonb NOT NULL DEFAULT '{}'::jsonb,
    documents_submitted    text[] NOT NULL DEFAULT '{}'::text[],
    status                 text NOT NULL,
    status_updated_at      timestamp NOT NULL,
    reminders_sent         integer NOT NULL DEFAULT 0,
    last_reminder_at       timestamp,
    approved_amount_inr    integer,
    estimated_payable_inr  integer NOT NULL DEFAULT 0,
    customer_pays_inr      integer NOT NULL DEFAULT 0,
    missing_documents      text[] NOT NULL DEFAULT '{}'::text[],
    flags                  text[] NOT NULL DEFAULT '{}'::text[],
    notifications          text[] NOT NULL DEFAULT '{}'::text[],
    ncb_stake_inr          integer NOT NULL DEFAULT 0,
    ncb_confirmed          boolean NOT NULL DEFAULT false,
    priority               text NOT NULL DEFAULT 'NORMAL',
    escalation_reason      text,
    escalated_at           timestamp,
    escalated_by           text,
    closure_reason         text,
    created_at             timestamp NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS claims_queue_idx
    ON claims (priority, reported_at, claim_id);
CREATE INDEX IF NOT EXISTS claims_status_idx ON claims (status);
CREATE INDEX IF NOT EXISTS claims_policy_idx ON claims (policy_no, incident_date);
CREATE INDEX IF NOT EXISTS claims_type_idx ON claims (claim_type);

CREATE TABLE IF NOT EXISTS claim_estimate_lines (
    id         bigserial PRIMARY KEY,
    claim_id   text NOT NULL REFERENCES claims (claim_id) ON DELETE CASCADE,
    source     text NOT NULL CHECK (source IN ('CUSTOMER', 'OPS', 'SEED')),
    item       text NOT NULL,
    part_type  text NOT NULL,
    amount_inr integer NOT NULL CHECK (amount_inr >= 0),
    position   integer NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS estimate_lines_claim_idx
    ON claim_estimate_lines (claim_id, source, position);

CREATE TABLE IF NOT EXISTS claim_events (
    id               bigserial PRIMARY KEY,
    claim_id         text NOT NULL REFERENCES claims (claim_id) ON DELETE CASCADE,
    event_type       text NOT NULL,
    actor_role       text NOT NULL,
    actor_name       text,
    summary          text NOT NULL,
    customer_summary text,
    changes          jsonb NOT NULL DEFAULT '{}'::jsonb,
    customer_visible boolean NOT NULL DEFAULT false,
    created_at       timestamp NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS claim_events_claim_idx
    ON claim_events (claim_id, created_at, id);

CREATE TABLE IF NOT EXISTS outbox (
    id         bigserial PRIMARY KEY,
    claim_id   text REFERENCES claims (claim_id) ON DELETE SET NULL,
    recipient  text NOT NULL CHECK (recipient IN ('CUSTOMER', 'OPS_LEAD')),
    template   text NOT NULL,
    payload    jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamp NOT NULL DEFAULT now(),
    sent_at    timestamp
);

CREATE INDEX IF NOT EXISTS outbox_claim_idx ON outbox (claim_id, created_at);
