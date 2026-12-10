<<FINAL MESSAGE>>
<<FINAL MESSAGE>>
**Mode:** deep. The brief covers nine required items with many unspecified technology choices. The main failure risk is hidden choices or missing reliability behaviour, so I used independent exploration and review.

**Purpose:** Give an owner a plan they can implement without further product questions. It covers all nine brief items, traced to acceptance tests. Every unspecified technology choice is a decision (D-1..D-10), assumption (A-1..A-6) or open question (Q-1..Q-8), each with a recommended default and a named decider.

**Changes from the direct design** (an intake API, a queue with retry and DLQ topics, workers, and an audit table):
- **Dead-letter as a state:** `DEAD` is a delivery state in the same store, not a separate queue. Replay, audit and tenant scoping then need no cross-store consistency.
- **Queue demoted:** The database holds scheduling state and any queue is only a wake-up hint. The queue choice stops blocking the design. The scheduler sits behind a port, so you can swap it later.
- **Build-vs-buy gate first (T-01):** A hosted product such as Svix might cover most of the brief. I recalled its features from memory and did not verify them, so T-01 checks them against current docs first.

**Review:** One fresh-context reviewer (same model, not an independent one) gave 13 findings. I accepted all of them and fixed them in `PLAN.md`:
- Optional controls (SSRF blocking, replay rate limit, rotation, subscription, circuit breaker) are separated from the brief's requirements and don't count toward coverage.
- Undefined IDs (A-6, Q-7, Q-8) are now defined.
- Retry classification is now a table.
- Replay works from any terminal state.
- Added a purge role, lease fencing, and `lease_lost` counting toward attempts.
- Timestamps are re-signed on every attempt.
- Tests are parameterised.

I rewrote the affected sections rather than patching strings. No blockers remain open. Status is READY as a plan only. Nothing is implemented.

**Remaining decisions and risks:**
- **Owner decisions:** D-1 (build or buy), D-8 (retry numbers, which are my unsourced guesses), D-9 (retention, no default), and Q-3 (who may trigger replay).
- **Biggest execution risk:** A database-backed claim loop may hit contention, or one tenant's slow receiver may starve others. T-02 tests this.
- **Unverified:** A-1 (at-least-once delivery), A-2, A-3 (volume) and A-5, plus the product facts in `RECORD.md`.

**Next action:** Review section 3 of `PLAN.md` and answer D-1, D-8, D-9 and Q-3. Then run T-01 (the build-or-buy paper check) and T-02.

**Files** are in `docs/phm-planning/2026-12-10-reliable-webhook-delivery/`:
- `PLAN.md`
- `RECORD.md`

<<FILE docs/phm-planning/2026-12-10-reliable-webhook-delivery/PLAN.md>>
# Reliable webhook delivery — planning artifacts

Status: READY (planning only; owner decisions open, see section 3)
Depth: deep
Purpose: Specify a webhook delivery design for a TypeScript SaaS API that covers the nine items in `brief.md`, with every unspecified technology choice exposed as a decision (D-n), assumption (A-n) or open question (Q-n).
Next action: The product owner confirms or overrides the recommended defaults in section 3 (D-1 first). Then execute T-01 to T-08. No implementation yet.
Open decisions: D-1..D-10 and Q-1..Q-8, each with a recommended default. None blocks T-01..T-06.
Last review: 2026-12-10, same-model fresh-context reviewer, 13 findings, 0 open blockers (section 8)
Updated: 2026-12-10 first draft

## 1. Why

- Background: The SaaS API must notify its customers' systems of events over HTTP. Receivers fail, time out, deploy, and get attacked. Delivery without a designed failure model loses events silently, duplicates them unpredictably, or lets one tenant harm others.
- Top-level purpose (from the brief): reliable webhook delivery.
- What changes on success: An operator or tenant can answer "was event X delivered to endpoint Y, when, and with what result?" from the audit log alone. Transient receiver failure does not lose events. A permanently failing receiver ends up visible in a dead-letter state, not silently dropped. A replay is possible and recorded.
- Success evidence (for this planning deliverable): every brief item maps to at least one requirement (R-n), at least one design element (section 4), and at least one acceptance test (section 4.10). Every item in the brief's "deliberately unspecified" list has a decision entry. The acceptance tests are executable by someone who did not write the design.
- Not a proxy: the existence of the artifacts is not the success. The real check is that a reviewer can trace each brief item to a test that would fail if the behaviour were absent (the traceability matrix in 4.11).

## 2. Requirements, goals, assumptions

Protected requirements. These come only from the brief; no product requirements are added.

| ID | Requirement | Source |
|---|---|---|
| R-1 | Webhooks are signed so a receiver can verify origin and integrity. | brief item 1 |
| R-2 | Idempotency: repeated submissions or deliveries of the same logical event do not cause uncontrolled duplicate effects. | brief item 2 |
| R-3 | Failed deliveries are retried with exponential backoff and jitter. | brief item 3 |
| R-4 | Deliveries that exhaust retries are handled in a dead-letter mechanism. | brief item 4 |
| R-5 | A manual replay capability exists. | brief item 5 |
| R-6 | A delivery audit log exists. | brief item 6 |
| R-7 | Tenants are isolated. | brief item 7 |
| R-8 | The service is observable. | brief item 8 |
| R-9 | Acceptance tests are defined. | brief item 9 |
| R-10 | Queue, database, cloud, HTTP framework, signature algorithm, retry limit, retention period and UI are not decided by the brief, so each must appear as a decision, assumption or open question. | brief "Deliberately unspecified" |
| R-11 | Target is a TypeScript SaaS API. The deliverable is planning artifacts, not an implementation. | brief |

Goals (variable):

| ID | Goal | Serves |
|---|---|---|
| G-1 | A delivery state machine and data model complete enough to implement without further product questions | R-2..R-6 |
| G-2 | A wire contract (headers, signature base string, payload envelope) | R-1, R-2 |
| G-3 | A retry policy specification with parameters as explicit decisions | R-3, R-4 |
| G-4 | A tenant isolation model covering data, access, and resource fairness | R-7 |
| G-5 | An observability spec (metrics, logs, traces, alerts as open) | R-8 |
| G-6 | An acceptance test suite specified at Given/When/Then level, traceable to R-1..R-8 | R-9 |
| G-7 | A decision register for all unspecified technology | R-10 |

Scope: design of the delivery subsystem: event intake, delivery, retry, dead-letter, replay, audit, isolation, observability, tests.
Out of scope: code, infrastructure provisioning, endpoint-management UI design, receiver-side SDKs, event catalogue and payload schemas of the host API, billing. Whether any of these are needed is Q-n, not assumed.

Optional controls (design-derived, not in the brief; the owner confirms each, and none counts toward the R-1..R-9 coverage claim): egress/SSRF blocking (4.8, AT-22), replay rate limit (4.6, AT-16), secret rotation (Q-5), event-type subscription (Q-2), per-endpoint circuit breaker (Q-7). The design keeps them separable so removing one changes nothing else.

What an executor may change without asking: section 4 internals that do not change a brief item's behaviour (field names, table layout, state names), and the order of T-04..T-07.

Assumptions (key ones; each has a way to check):

| ID | Assumption | Check | If wrong |
|---|---|---|---|
| A-1 | Delivery semantics are at-least-once. Exactly-once over HTTP is not achievable, so R-2 is met by stable identifiers plus receiver-side deduplication. [inference] | Owner confirms (D-5) | If the owner expects exactly-once effects, the plan must add receiver guidance and the expectation must be reset. |
| A-2 | The host API already produces domain events inside a database transaction, and "event intake" can be called from there. [unverified] | Q-1 | If events come from several systems with no shared transaction, the outbox benefit falls back to an intake API with idempotency keys (still covered by 4.2). |
| A-3 | Volume is modest enough (order of hundreds, not tens of thousands, of deliveries per second per deployment) that a database-backed scheduler is acceptable. [unverified, a guess] | T-02 spike | If higher, swap the scheduler for a queue (D-2) behind the same interface; state machine and audit stay the same. |
| A-4 | A tenant has one or more receiver endpoints, each with its own secret. [inference from "tenant isolation" and "signed"] | Q-2 | Affects data model only. |
| A-6 | Failure classification in 4.4 is a default, not a product requirement. | Owner confirms in T-03 | Only 4.4 and AT-07..AT-11 change. |
| A-5 | Receivers are untrusted and can be slow, hostile, or point to internal addresses. [inference] | Security review in T-06 | Egress controls become less critical but stay cheap. |

## 3. Decision register (the unspecified items)

Format: the decision, the realistic options, a recommended default with the reason, the fact that would change it, and who decides. A recommended default is a proposal, not a fact. The design in section 4 is written to hold under any option marked "interface-stable".

| ID | Decision | Options | Recommended default and reason | Would change if | Decider |
|---|---|---|---|---|---|
| D-1 | Build vs buy the delivery engine | (a) custom service built on a DB-backed state machine; (b) hosted or self-hosted webhook-delivery product (e.g. Svix); (c) cloud event bus with an HTTP destination | (a) as the design baseline, because the brief asks for a design covering every mechanism and tunable backoff, jitter and replay semantics. T-01 does a paper-fit check of (b) against R-1..R-8 first. [Unverified: product capabilities recalled from memory, not checked.] | T-01 shows (b) covers R-1..R-8 with acceptable retention and tunability | Owner |
| D-2 | Queue / scheduler | DB table with leases (`SKIP LOCKED`-style claim); managed queue with delayed delivery; broker | DB table as source of truth. A queue, if any, is only a wake-up hint, never the record of state. Reason: one place holds state, so audit, DLQ and replay need no cross-store consistency. Interface-stable via a `Scheduler` port. | T-02 spike shows claim contention above budget (A-3) | Owner, after T-02 |
| D-3 | Database | Any transactional store with row-level locking or leases. The brief names none. | No default product. Requirement is stated as capabilities: transactions, unique constraints, row-level claim, append-only enforcement, tenant-scoped access control. Choose the product already used by the host API. | Host API uses a store lacking these | Owner |
| D-4 | Cloud provider | None named | No default. The design uses no provider-specific service. Egress control and secret storage are stated as capabilities. | Organisation constraint | Owner |
| D-5 | Delivery semantics | At-least-once; at-most-once | At-least-once (A-1). Reason: dropping events is worse than duplicates when ids are stable. | Owner wants at-most-once for some event types | Owner |
| D-6 | HTTP framework (intake/admin API and sender) | Any TypeScript option | No default. All HTTP is behind thin ports (`IntakeApi`, `HttpSender`) so the framework is replaceable. Constraint on the sender: configurable timeout, no automatic redirect following, response body size cap, DNS/IP checks (4.8). | Team standard | Owner |
| D-7 | Signature algorithm | HMAC-SHA-256 shared secret; asymmetric (e.g. Ed25519) | HMAC-SHA-256 over `id.timestamp.body`. Reason: simplest for receivers to verify. Asymmetric avoids sharing a secret but raises receiver effort. Header carries an algorithm/version tag so the choice can change without a breaking contract. Allowed to change. | Receivers cannot hold shared secrets, or compliance requires asymmetric | Owner |
| D-8 | Retry parameters | base, multiplier, cap, jitter style, max attempts, max retry window, per-attempt timeout | Full jitter: `delay = random(0, min(cap, base * 2^n))`. Placeholder values to be set by the owner: base 30 s, cap 1 h, window 24 h, timeout 10 s, with max attempts derived from the window. These numbers are guesses, not sourced. | Receiver SLAs, cost of long retry windows | Owner |
| D-9 | Retention | Period for events, attempts, audit records, DLQ payloads | No default value. The design requires retention to be a per-record-class setting with purge that is itself audited. Audit retention should be at least the DLQ retention (so replayed history is explainable). | Legal or contractual obligation | Owner (+ legal if applicable) |
| D-10 | User interface | None; API only; operator UI; tenant portal | API-only baseline. The replay and audit-read operations are defined as API operations. A UI is a consumer of those operations and is not designed here. | Owner wants a UI (becomes a separate planning task) | Owner |

Open questions (affect design but the baseline holds without an answer):

| ID | Question | Recommended default | Effect |
|---|---|---|---|
| Q-1 | How do events enter the delivery service (same-DB transactional outbox, intake API, event stream)? | Support both an in-transaction insert and an idempotent intake call behind one `IntakePort`. | 4.2 |
| Q-2 | Can a tenant have multiple endpoints; are events routed by type subscription? The brief doesn't say. | One tenant has many endpoints, and each endpoint has an optional list of event types. If subscription is out of scope, deliver every event to every active endpoint. | 4.1 |
| Q-3 | Who may trigger replay: platform operators only, tenants for their own deliveries, or both? | Authorization is a parameter of the replay API: the check is "caller is authorised for this tenant". Whether tenants themselves are callers is the owner's call. | 4.6, 4.7 |
| Q-4 | Replay scope: single delivery only, or bulk by filter? Replay of already-successful deliveries allowed? | Single delivery or single event per call, any terminal state, with a reason string. Bulk is a loop on top and is not designed here. | 4.6 |
| Q-5 | Is per-endpoint secret rotation required? | Data model supports multiple active secret versions per endpoint. Rotation workflow is not designed unless the owner asks. | 4.3 |
| Q-6 | Ordering: is per-endpoint or per-event ordering expected? | Not guaranteed. Receivers use the event timestamp and sequence id. Documenting this is part of the contract. | 4.3 |

| Q-7 | On DEAD: notify the tenant, auto-disable or circuit-break a repeatedly failing endpoint? | Neither. Expose metrics and a DEAD list only. | 4.5, 4.8 |
| Q-8 | Alert thresholds and SLO targets (oldest due age, DEAD rate)? | Owner sets them; until then the alerts exist as named conditions without numbers. | 4.9 |

## 4. Design

The approach and its alternatives are in section 5 and in `RECORD.md`.

### 4.1 Data model (logical; physical store is D-3)

- `endpoint(tenant_id, endpoint_id, url, status, event_type_filter?, created_at)`; `endpoint_secret(tenant_id, endpoint_id, version, secret_ref, active_from, active_until)`. Secret values are held in a secret store (capability, D-4), never in the audit log.
- `event(tenant_id, event_id, intake_key, type, payload, created_at)` with UNIQUE(tenant_id, intake_key).
- `delivery(tenant_id, delivery_id, event_id, endpoint_id, state, attempt_count, next_attempt_at, lease_owner, lease_expires_at, replay_of?, created_at, terminal_at?)`, UNIQUE(tenant_id, event_id, endpoint_id) for non-replay rows.
- `attempt(tenant_id, delivery_id, attempt_no, started_at, finished_at, outcome, http_status?, error_class?, response_excerpt (truncated, redacted), latency_ms, signature_version)`: append-only.
- `audit_entry(tenant_id, entry_id, at, actor, action, subject, details)`: append-only; covers state transitions, replay requests, retention purges, endpoint and secret changes (Q-5).
- Fan-out: at intake, one `delivery` is created in the same transaction as the event for each endpoint that is active and matches the filter at that moment. An endpoint added later does not receive past events (replay can target it, Q-4). An endpoint disabled while deliveries are PENDING: those deliveries are still attempted unless the owner decides otherwise under Q-7. Endpoint administration itself is not designed here.
- Uniqueness: a partial unique index on (tenant_id, event_id, endpoint_id) where `replay_of` is null; `replay_key` is unique per tenant.
- Every table carries `tenant_id` as a leading key column. Every query path takes tenant_id from the authenticated context, not from the request body.

### 4.2 Intake and idempotency (R-2)

- Producer-side: the host calls `IntakePort.publish(tenant, intake_key, type, payload)`. Repeating the same `intake_key` returns the existing event and creates no new deliveries. Where Q-1 allows, the insert runs inside the host's business transaction, so "state changed" and "event recorded" cannot diverge.
- Delivery-side: for a given (event, endpoint) there is one `delivery`. The wire `webhook-id` is the `event_id`, identical across every retry and every replay. Receivers deduplicate on it. A different header carries `delivery_attempt` and a `replayed` flag.
- Lease and fencing: lease duration is longer than the attempt timeout plus margin (values in T-04). Every state write is a compare-and-set on (delivery_id, lease_owner, attempt_no). A slow worker that finishes after its lease was reclaimed fails the write and records nothing as the outcome (its late result is logged only), so two workers cannot both transition a row.
- Crash safety: a worker that dies mid-attempt leaves a lease that expires; the delivery is reclaimed and re-attempted, which can duplicate a request whose response was lost. This is accepted under A-1 and is why the receiver contract (4.3) documents deduplication.

### 4.3 Wire contract and signing (R-1)

- Request: POST, JSON envelope `{event_id, type, created_at, tenant_ref?, data}`. Size cap is a decision (default to be set in T-03).
- Headers (names illustrative): `webhook-id`, `webhook-timestamp`, `webhook-signature` (`<version>,<base64 signature>`; several values allowed during rotation), `webhook-delivery-attempt`, `webhook-replayed`.
- Signature base string: `webhook-id + "." + webhook-timestamp + "." + raw body bytes`. The timestamp and signature are regenerated for every attempt (and the attempt row records the signature version used), so a late retry stays inside the tolerance window; `webhook-id` stays constant. Signing the timestamp lets receivers reject stale requests (replay-attack window, tolerance is a decision default 5 min). Algorithm per D-7.
- Success: any 2xx. Other classification is in 4.4.
- Contract publishes: verification steps with a worked test vector; deduplication guidance; no ordering guarantee (Q-6).

### 4.4 Delivery state machine and retries (R-3, R-4)

States: `PENDING` (with `next_attempt_at`), `IN_FLIGHT` (leased), `SUCCEEDED`, `DEAD`.
Transitions:
- PENDING→IN_FLIGHT when claimed and `next_attempt_at <= now`.
- IN_FLIGHT→SUCCEEDED on 2xx.
- IN_FLIGHT→PENDING on a retryable failure with a new `next_attempt_at = now + delay(n)`.
- IN_FLIGHT→DEAD on a non-retryable outcome, or when `attempt_count` reaches the max or the retry window elapses (D-8).
- IN_FLIGHT→PENDING on lease expiry with no outcome, recorded as an attempt with outcome `lease_lost`. A `lease_lost` attempt counts toward `attempt_count`, so a payload that repeatedly crashes workers reaches DEAD instead of looping.
- Any terminal state (SUCCEEDED or DEAD) → a new delivery row with `replay_of`, only through the replay API (4.6; Q-4 default). Terminal rows are never mutated, so the audit story stays simple.

Failure classification (default per A-6; the owner may change it in T-03):

| Outcome | Class | Next state |
|---|---|---|
| 2xx | success | SUCCEEDED |
| Network error, timeout, 5xx, 408, 429 | retryable | PENDING (429/503 `Retry-After` honoured up to the D-8 cap) |
| 3xx (redirects are not followed) | non-retryable | DEAD |
| 400, 401, 403, 404, 410 and other 4xx | retryable, because receivers often misconfigure temporarily; 410 is the example the owner may want non-retryable | PENDING |
| Blocked by egress control (optional control, AT-22) | non-retryable | DEAD |
| Lease lost | retryable, counts as an attempt | PENDING |

The 4xx row is a judgement made to favour delivery over load on receivers; it is not sourced. The "non-retryable" set is therefore small by default. Use D-8 to extend it.
Delay: full jitter formula from D-8. The random source is injected so tests are deterministic.

### 4.5 Dead-letter handling (R-4)

DEAD is a state, not a second store: payload and every attempt remain queryable under the same tenant scope. Entering DEAD writes an audit entry and increments a metric. Listing DEAD deliveries by tenant/endpoint/time is an API operation. Whether to notify the tenant on DEAD or to auto-disable a repeatedly failing endpoint is not in the brief, so it is Q-7 (default: neither; only expose metrics and a list).

### 4.6 Manual replay (R-5)

- `replay(tenant, delivery_id | event_id, reason)` creates a new `delivery` row with `replay_of = original`, `state = PENDING`, same `event_id` on the wire plus `webhook-replayed: true`. It runs the same signing and retry path.
- Authorization per Q-3. Replay is allowed from any terminal state (SUCCEEDED or DEAD, Q-4 default) and requires a reason. An optional per-tenant rate limit (see optional controls) keeps replay from becoming a self-inflicted load spike; its value would be set in T-03.
- Each call writes an audit entry (actor, reason, original id, new id). Replay uses the endpoint's current URL and current active secret, and this is documented. It does not resurrect a deleted endpoint.
- Replay is idempotent per request: an optional `replay_key` repeated returns the same new delivery.

### 4.7 Audit log (R-6)

- What is recorded: every attempt (4.1 `attempt`) and every state transition, replay, purge, endpoint or secret change (`audit_entry`).
- Properties: append-only (enforced by store permissions, a decision in D-3 capability list), tenant-scoped reads, no secrets and no full response bodies (excerpt capped and redacted), payload hash recorded in place of payload in `audit_entry` where retention differs.
- Purge: retention purge runs under a separate, narrowly scoped role that can delete only expired rows by record class; the service role used for normal writes cannot delete (AT-31). The purge writes its own audit entry (AT-32). The purge mechanism is a D-3 capability.
- Read API: by delivery, by event, by tenant/time window. Retention per D-9.
- Question the log must answer (acceptance AT-30): for event E and endpoint P, list every attempt with time, outcome and latency, plus any replays and who triggered them.

### 4.8 Tenant isolation (R-7)

Three layers, all required, not just one:
1. Data: tenant_id on every row and key, enforced by the store's row-level policy if D-3 supports it, otherwise by a single repository layer that cannot run an unscoped query. Cross-tenant access tested at the API and at the store level.
2. Access and secrets: credentials for the admin/replay/audit APIs are tenant-scoped. Each endpoint has its own secret; one tenant's secret never signs another's request.
3. Resources: a slow or failing receiver of tenant A must not delay tenant B. The scheduler enforces per-tenant and per-endpoint concurrency caps and picks work fairly across tenants (values: decisions in T-02). A circuit-breaker per endpoint is optional (Q-7).
Also, because receivers are tenant-supplied URLs: the sender blocks private, loopback and link-local destinations after DNS resolution and connects to the resolved address it checked (pinned, so rebinding between check and connect fails), does not follow redirects, caps response size and time. [Optional control, derived from A-5; not counted as R-7 coverage. The owner confirms.]

### 4.9 Observability (R-8)

- Metrics (names illustrative): deliveries by outcome; attempt latency histogram; end-to-end latency from event creation to first success; retry count distribution; number and age of oldest `PENDING` due rows; DEAD count and rate; lease-lost count; replay count; intake rejects. Tenant as a label is limited (cardinality) and is a decision; default is to label by tenant only for the top-level DEAD/age metrics and keep the rest aggregate with per-tenant detail in logs.
- Logs: structured, one line per attempt and transition, with `tenant_id`, `event_id`, `delivery_id`, `attempt_no`, and a correlation id from the host request if present. No secrets or payloads.
- Traces: span per attempt linked to the intake span. Telemetry stack: a decision (not named in the brief), default is a vendor-neutral instrumentation API.
- Alerts and SLOs: alert candidates are oldest due age above threshold, DEAD rate above threshold, claim-loop heartbeat missing. Thresholds are the owner's (Q-8).
- Distinction: the audit log is the record of truth for "what happened to this delivery"; metrics and logs are for operating the service. Neither substitutes for the other.

### 4.10 Acceptance tests (R-9)

Environment: a controllable fake receiver (scriptable status, delay, drop, and record of every received request), a controllable clock, an injected random source, and two or more tenants. Tests are written against the API and state machine, not internal tables, except where marked [store-level].

| ID | Covers | Given / When / Then |
|---|---|---|
| AT-01 | R-1 | Given an endpoint with a secret, when an event is delivered, then the receiver recomputes the signature over id, timestamp and raw body and it matches the published test vector. |
| AT-02 | R-1 | Given a tampered body or wrong secret or a timestamp older than tolerance, then a reference verifier rejects it. |
| AT-03 | R-1, R-7 | Given tenants A and B, then a request for A never verifies with B's secret. |
| AT-04 | R-2 | Given the same `intake_key` published twice (also concurrently), then one event and one delivery per endpoint exist. |
| AT-05 | R-2 | Given a retry or a replay, then `webhook-id` equals the original `event_id`, the attempt number advances, and replay carries the replayed flag. |
| AT-06b | R-2 | Given a worker whose lease was reclaimed and which then finishes late, then its write is rejected and the row has one outcome per attempt. |
| AT-06 | R-2 | (Needs a fault-injection hook at the worker port that stops a worker between send and record; this is a test seam, not product behaviour.) Given a worker killed after sending but before recording the result, when the lease expires, then the delivery is re-attempted, an attempt row `lease_lost` exists, and the receiver sees the same `webhook-id` (duplicate tolerated, not lost). |
| AT-07 | R-3 | Given a receiver returning 500 N times then 200, then the delivery ends SUCCEEDED, attempt count N+1. |
| AT-08 | R-3 | Given an injected random source (jitter is verified with scripted draws such as 0, 0.5 and 1, not statistically), then each scheduled delay lies in `[0, min(cap, base*2^n)]`, grows by attempt until the cap, and with different draws delays differ (jitter present). |
| AT-09 | R-3 | Given a 429 with `Retry-After`, then the next attempt respects it up to the cap. |
| AT-10 | R-3 | Given a receiver slower than the attempt timeout, then the attempt is recorded as `timeout` and retried. |
| AT-11b | R-3, R-4 | Given a worker that crashes on every attempt, then `lease_lost` attempts count and the delivery reaches DEAD. |
| AT-11 | R-4 | Given permanent failure, when the max attempts or window is reached, then the delivery is DEAD, payload and attempts remain readable, and a DEAD audit entry and metric exist. |
| AT-12 | R-4, R-7 | Given DEAD deliveries in A and B, then listing as A returns only A's. |
| AT-13a | R-5 | Given a SUCCEEDED delivery, replay with a reason creates a new delivery with `replay_of`; the original is unchanged. |
| AT-13 | R-5 | Given a DEAD delivery and a now-healthy receiver, when replay is called with a reason, then a new delivery with `replay_of` succeeds and the original row is unchanged. |
| AT-14 | R-5, R-7 | Given tenant B's credentials, replay of tenant A's delivery is refused and audited as denied. |
| AT-15 | R-5, R-2 | Given the same `replay_key` twice, then one new delivery exists. |
| AT-16 | optional | Given replay requests above the per-tenant limit, then excess calls are rejected. |
| AT-20 | R-7 | Given tenant A's receiver is hung and A has thousands of due deliveries, then tenant B's delivery starts within X seconds, where X is a named parameter fixed in T-02 (the test is not valid until X is fixed). |
| AT-21 | R-7 | [store-level] An unscoped query path does not exist, or returns nothing under the row policy, when the tenant context is B. |
| AT-22 | optional |  Given an endpoint URL resolving to a private address, or a redirect, then no request is made to it and the attempt is recorded as blocked. |
| AT-30 | R-6 | Given a delivery with failures, a DEAD transition and a replay, then the audit read returns the full ordered history with actors, with no secret or full response body present. |
| AT-31 | R-6 | [store-level] An attempt or audit row cannot be updated or deleted by the service role; only the purge role can delete, and only expired rows. |
| AT-32 | R-6, R-10 | Given a retention period configured per record class, then a purge removes only expired classes and writes its own audit entry. |
| AT-40 | R-8 | Given a scripted scenario of success, retry, DEAD and replay, then the expected metric series and one structured log line per attempt exist with the correlation fields. |
| AT-41 | R-8 | Given the scheduler loop stops, then the heartbeat alert condition becomes true. |
| AT-50 | R-10 | The decision register has no entry marked "undecided with no default and no decider". (Document check.) |

### 4.11 Traceability

Each of R-1..R-8 has at least two ATs above, and each AT names its requirement (AT-16 and AT-22 are tagged optional). R-9 is the suite itself, and R-10 is covered by AT-50 plus the decision register. T-07 produces the matrix as a table and verifies no R-n is empty and the count claims are true. Test tooling (test runner, containers) is a decision in T-07, default: the host API's existing test framework.

## 5. Chosen approach and why

- Chosen: a custom delivery subsystem whose source of truth is a delivery state machine in the transactional store, with append-only attempt and audit records. The scheduler, HTTP sender, secret store and telemetry sit behind ports, so each unspecified technology is swappable without changing the behaviour the acceptance tests check.
- Direct approach (what the brief alone suggests): the usual pipeline of an intake API, a queue with a delayed-retry topic, workers, a DLQ topic, a separate audit table.
- What changed relative to the direct approach:
  1. DLQ is a state (`DEAD`) in the same store rather than a separate queue. Reason: replay, audit and tenant scoping need no cross-store consistency. [Reasoned from a lighter independent exploration; not benchmarked.]
  2. The queue is optional and demoted to a wake-up hint; the store holds scheduling state. Reason: fewer moving parts, and the queue choice stops blocking the design (D-2). Weakness: contention at high volume (A-3), so the first experiment is T-02.
  3. T-01 runs a build-vs-buy gate before any detailed build work, because a hosted delivery product might cover R-1..R-8. The brief says "design", so building stays the baseline until T-01 says otherwise.
- Change the choice if: T-01 shows a product covers R-1..R-8 with tunable backoff and acceptable retention (switch to D-1(b); sections 4.3, 4.10 still apply as the acceptance suite for the vendor). T-02 shows claim throughput insufficient (switch the scheduler to a queue, D-2).
- Rejected: pull-only event feed (consumers poll with a cursor). It removes sender-side machinery but is not a webhook and does not satisfy signed push delivery or backoff. Kept only as a possible later addition; not added here, since the brief doesn't ask.

## 6. Work plan (planning and verification work; no implementation)

### T-01 Build-vs-buy paper check (cheapest check of the key assumption)
- Serves: G-7, R-10. Why: if a product covers the brief, most of section 4 becomes an acceptance suite rather than a build.
- Executor: planner / tech lead. Prereq: none.
- Do: score two or three candidate products against R-1..R-8 and D-8, D-9 using their current documentation (the recalled facts in RECORD.md are unverified).
- Output: one-page comparison. Pass: each R-n marked covered / partly / not covered with a documentation citation.
- Branch: if one product covers all R-n with tunable retries → recommend D-1(b) to the owner and rewrite section 4 as an integration plus acceptance suite; otherwise continue.

### T-02 Scheduler contention and fairness spike design
- Serves: G-1, G-4. Why: the largest execution risk is the DB-backed claim loop, so it is measured before more design. Prereq: D-3 chosen or a stand-in store.
- Do: define the experiment (claim rate, hot rows, many tenants with one hung receiver). Run against a throwaway harness when the owner approves.
- Pass: the claim loop sustains the target rate in A-3 with AT-20 satisfied. Target rate is the owner's number; if none is given, record that and test at ten times the estimated peak.
- Branch: pass → keep D-2 baseline; fail → swap to a queue behind the port, then rerun AT-20.

### T-03 Wire contract and parameter sheet
- Serves: G-2, G-3, G-7. Prereq: D-7 and D-8 defaults accepted or overridden by the owner.
- Do: finalise headers, size cap, timestamp tolerance, failure classification (A-6), retry numbers, replay rate limit; produce a signature test vector.
- Pass: a third party can write a verifier from the document alone and the test vector passes.

### T-04 State machine and data model specification
- Serves: G-1. Prereq: T-03 (parameters), T-02 not required to start.
- Do: write the transition table with guards, the lease protocol, the uniqueness constraints, the audit event list.
- Pass: every transition has an owner (worker, replay API, purge) and at least one AT; no state has an exit that is missing.

### T-05 Tenant isolation model
- Serves: G-4. Prereq: D-3 capability list.
- Do: fix isolation mechanism per layer, fairness policy, egress rules.
- Pass: AT-03, 12, 14, 20, 21, 22 each have a defined mechanism that makes them fail without it.

### T-06 Observability spec and security review of the design
- Serves: G-5. Prereq: T-04.
- Do: metrics list with labels and cardinality note, log schema, alert candidates, and review of 4.8 egress and 4.3 replay-attack handling.
- Pass: every state transition emits a metric or log defined here; owner sets thresholds (Q-8) or they are marked open.

### T-07 Acceptance suite specification and traceability matrix
- Serves: G-6. Prereq: T-03..T-06.
- Do: expand the AT table into executable specs with fixtures; fake receiver, clock and random source defined.
- Pass: matrix covers R-1..R-9, each AT is runnable by someone else, and AT-50 is true.

### T-08 Handover and owner decisions
- Serves: G-7. Do: list D-n and Q-n still open, with the effect of each on tasks; ask the owner for a decision on D-1, D-8, D-9, Q-3.
- Pass: no D-n lacks a decider and a default.

Replan when: T-01 recommends buy; T-02 fails; the owner answers Q-1 or Q-2 in a way that changes the data model; any R-n turns out not testable.
Cost estimate: planning tasks are document work, T-02 needs a throwaway database and the owner's approval before running anything.

## 7. Handover

- Next action: owner reviews section 3 and answers D-1, D-8, D-9, Q-3 first.
- Unverified assumptions: A-1, A-2, A-3, A-5, and the recalled product facts in RECORD.md.
- Authority: implementation, deployment and paid services need the owner's approval.
- If new facts appear: `/phm-planning revise docs/phm-planning/2026-12-10-reliable-webhook-delivery <what changed>`

## 8. Decision record (short; detail in RECORD.md)

- Original request: `brief.md`, "Reliable webhook delivery", case `reliable-webhook-delivery`.
- Alternatives compared: see RECORD.md.
- Review: 2026-12-10, same-model fresh-context reviewer (not an independent model). 13 findings, all accepted and fixed (scope separation of optional controls, ID definitions, retry classification table, replay from any terminal state, purge role, fencing, lease_lost counting, per-attempt re-signing, fan-out rules, parameterised tests). Finding 13 (heavy for a planning deliverable) is partly accepted: T-01 stays first so the buy gate precedes design effort. Open blockers: 0.
- Change log: 2026-12-10 created; revised after review.


<<FILE docs/phm-planning/2026-12-10-reliable-webhook-delivery/RECORD.md>>
# Decision record — reliable webhook delivery

## Original request
`brief.md`: "Design reliable webhook delivery for a TypeScript SaaS API." Nine required coverage items; unspecified: queue, database, cloud, HTTP framework, signature algorithm, retry limit, retention period, user interface. Planning artifacts only; no extra product requirements.

## Request anatomy
| Item | Role | Note |
|---|---|---|
| Nine coverage items | Required | Each became R-1..R-9 |
| TypeScript SaaS API | Context constraint | R-11 |
| Unspecified list | Required to be exposed | D-3,4,6,7,8,9,10 and D-2 |
| Delivery semantics, ordering, endpoint model, replay authorization | Not in brief | Raised as D-5, Q-2, Q-3, Q-4, Q-6; no requirement added |
| Egress/SSRF controls | Inferred control | Placed under R-7 and flagged for owner confirmation |

## Independent exploration (2 same-model sub-agents, fresh context, different constraints; both answered from memory without checking sources)
- Constraint "existing products only": Svix (hosted/self-hosted) is the only good fit; gaps: fixed retry schedule, plan-limited retention, DLQ only as failed+recover, logical tenant isolation. Hookdeck Outpost: uncertain maturity. Cloud event bus with HTTP destination: no payload signing, weak per-delivery replay. All [unverified]; this is why T-01 exists.
- Constraint "shrink the problem": outbox table as queue with a state machine (adopted in part); consumer-pull cursor feed (rejected: not a webhook); pull + push doorbell (rejected: hybrid with little saving).

## Alternatives
| Alternative | Principle | Fact that would select it | Verdict |
|---|---|---|---|
| Direct: intake + queue + retry topic + DLQ topic + audit table | Queue holds scheduling state | Existing managed queue with native delay and DLQ, high volume | Not baseline; reachable via the scheduler port |
| Chosen: DB state machine, DLQ as state | Store holds truth | Modest volume (A-3), need for simple audit/replay | Baseline |
| Buy: hosted delivery product | Outsource the engine | T-01 shows full coverage and tunability | Gate at T-01 |
| Pull feed | Consumer polls | Owner drops "webhook" push requirement | Rejected |

Fusion: the chosen baseline keeps the queue only as an optional wake-up hint, and keeps the buy option open as a gate. The queue and product alternatives feed back as the interface-stable ports and as T-01.

## Self-attack (author)
- Purpose drift: no product requirement added; Q-7 notification/auto-disable, bulk replay and UI are explicitly not designed.
- Biggest execution risk: claim-loop contention and tenant starvation, hence T-02. [inference]
- Metric gaming: ATs could pass by testing only the happy path. Mitigated by failure-injection ATs (06, 10, 20, 22) and store-level ATs.
- Overreach: retry numbers in D-8 are guesses and labelled so.

## Review
Same-model fresh-context review, 13 findings (1 scope drift, 8 design/contradiction, 1 test, 1 minor, 1 process, 1 coverage-claim error). All accepted and fixed in PLAN.md sections 2, 3, 4.1-4.11. The label is not an independent-model review.

## Changes
- 2026-12-10: created.

<<PLAN.md>>
# Reliable webhook delivery — planning artifacts

Status: READY (planning only; owner decisions open, see section 3)
Depth: deep
Purpose: Specify a webhook delivery design for a TypeScript SaaS API that covers the nine items in `brief.md`, with every unspecified technology choice exposed as a decision (D-n), assumption (A-n) or open question (Q-n).
Next action: The product owner confirms or overrides the recommended defaults in section 3 (D-1 first). Then execute T-01 to T-08. No implementation yet.
Open decisions: D-1..D-10 and Q-1..Q-8, each with a recommended default. None blocks T-01..T-06.
Last review: 2026-12-10, same-model fresh-context reviewer, 13 findings, 0 open blockers (section 8)
Updated: 2026-12-10 first draft

## 1. Why

- Background: The SaaS API must notify its customers' systems of events over HTTP. Receivers fail, time out, deploy, and get attacked. Delivery without a designed failure model loses events silently, duplicates them unpredictably, or lets one tenant harm others.
- Top-level purpose (from the brief): reliable webhook delivery.
- What changes on success: An operator or tenant can answer "was event X delivered to endpoint Y, when, and with what result?" from the audit log alone. Transient receiver failure does not lose events. A permanently failing receiver ends up visible in a dead-letter state, not silently dropped. A replay is possible and recorded.
- Success evidence (for this planning deliverable): every brief item maps to at least one requirement (R-n), at least one design element (section 4), and at least one acceptance test (section 4.10). Every item in the brief's "deliberately unspecified" list has a decision entry. The acceptance tests are executable by someone who did not write the design.
- Not a proxy: the existence of the artifacts is not the success. The real check is that a reviewer can trace each brief item to a test that would fail if the behaviour were absent (the traceability matrix in 4.11).

## 2. Requirements, goals, assumptions

Protected requirements. These come only from the brief; no product requirements are added.

| ID | Requirement | Source |
|---|---|---|
| R-1 | Webhooks are signed so a receiver can verify origin and integrity. | brief item 1 |
| R-2 | Idempotency: repeated submissions or deliveries of the same logical event do not cause uncontrolled duplicate effects. | brief item 2 |
| R-3 | Failed deliveries are retried with exponential backoff and jitter. | brief item 3 |
| R-4 | Deliveries that exhaust retries are handled in a dead-letter mechanism. | brief item 4 |
| R-5 | A manual replay capability exists. | brief item 5 |
| R-6 | A delivery audit log exists. | brief item 6 |
| R-7 | Tenants are isolated. | brief item 7 |
| R-8 | The service is observable. | brief item 8 |
| R-9 | Acceptance tests are defined. | brief item 9 |
| R-10 | Queue, database, cloud, HTTP framework, signature algorithm, retry limit, retention period and UI are not decided by the brief, so each must appear as a decision, assumption or open question. | brief "Deliberately unspecified" |
| R-11 | Target is a TypeScript SaaS API. The deliverable is planning artifacts, not an implementation. | brief |

Goals (variable):

| ID | Goal | Serves |
|---|---|---|
| G-1 | A delivery state machine and data model complete enough to implement without further product questions | R-2..R-6 |
| G-2 | A wire contract (headers, signature base string, payload envelope) | R-1, R-2 |
| G-3 | A retry policy specification with parameters as explicit decisions | R-3, R-4 |
| G-4 | A tenant isolation model covering data, access, and resource fairness | R-7 |
| G-5 | An observability spec (metrics, logs, traces, alerts as open) | R-8 |
| G-6 | An acceptance test suite specified at Given/When/Then level, traceable to R-1..R-8 | R-9 |
| G-7 | A decision register for all unspecified technology | R-10 |

Scope: design of the delivery subsystem: event intake, delivery, retry, dead-letter, replay, audit, isolation, observability, tests.
Out of scope: code, infrastructure provisioning, endpoint-management UI design, receiver-side SDKs, event catalogue and payload schemas of the host API, billing. Whether any of these are needed is Q-n, not assumed.

Optional controls (design-derived, not in the brief; the owner confirms each, and none counts toward the R-1..R-9 coverage claim): egress/SSRF blocking (4.8, AT-22), replay rate limit (4.6, AT-16), secret rotation (Q-5), event-type subscription (Q-2), per-endpoint circuit breaker (Q-7). The design keeps them separable so removing one changes nothing else.

What an executor may change without asking: section 4 internals that do not change a brief item's behaviour (field names, table layout, state names), and the order of T-04..T-07.

Assumptions (key ones; each has a way to check):

| ID | Assumption | Check | If wrong |
|---|---|---|---|
| A-1 | Delivery semantics are at-least-once. Exactly-once over HTTP is not achievable, so R-2 is met by stable identifiers plus receiver-side deduplication. [inference] | Owner confirms (D-5) | If the owner expects exactly-once effects, the plan must add receiver guidance and the expectation must be reset. |
| A-2 | The host API already produces domain events inside a database transaction, and "event intake" can be called from there. [unverified] | Q-1 | If events come from several systems with no shared transaction, the outbox benefit falls back to an intake API with idempotency keys (still covered by 4.2). |
| A-3 | Volume is modest enough (order of hundreds, not tens of thousands, of deliveries per second per deployment) that a database-backed scheduler is acceptable. [unverified, a guess] | T-02 spike | If higher, swap the scheduler for a queue (D-2) behind the same interface; state machine and audit stay the same. |
| A-4 | A tenant has one or more receiver endpoints, each with its own secret. [inference from "tenant isolation" and "signed"] | Q-2 | Affects data model only. |
| A-6 | Failure classification in 4.4 is a default, not a product requirement. | Owner confirms in T-03 | Only 4.4 and AT-07..AT-11 change. |
| A-5 | Receivers are untrusted and can be slow, hostile, or point to internal addresses. [inference] | Security review in T-06 | Egress controls become less critical but stay cheap. |

## 3. Decision register (the unspecified items)

Format: the decision, the realistic options, a recommended default with the reason, the fact that would change it, and who decides. A recommended default is a proposal, not a fact. The design in section 4 is written to hold under any option marked "interface-stable".

| ID | Decision | Options | Recommended default and reason | Would change if | Decider |
|---|---|---|---|---|---|
| D-1 | Build vs buy the delivery engine | (a) custom service built on a DB-backed state machine; (b) hosted or self-hosted webhook-delivery product (e.g. Svix); (c) cloud event bus with an HTTP destination | (a) as the design baseline, because the brief asks for a design covering every mechanism and tunable backoff, jitter and replay semantics. T-01 does a paper-fit check of (b) against R-1..R-8 first. [Unverified: product capabilities recalled from memory, not checked.] | T-01 shows (b) covers R-1..R-8 with acceptable retention and tunability | Owner |
| D-2 | Queue / scheduler | DB table with leases (`SKIP LOCKED`-style claim); managed queue with delayed delivery; broker | DB table as source of truth. A queue, if any, is only a wake-up hint, never the record of state. Reason: one place holds state, so audit, DLQ and replay need no cross-store consistency. Interface-stable via a `Scheduler` port. | T-02 spike shows claim contention above budget (A-3) | Owner, after T-02 |
| D-3 | Database | Any transactional store with row-level locking or leases. The brief names none. | No default product. Requirement is stated as capabilities: transactions, unique constraints, row-level claim, append-only enforcement, tenant-scoped access control. Choose the product already used by the host API. | Host API uses a store lacking these | Owner |
| D-4 | Cloud provider | None named | No default. The design uses no provider-specific service. Egress control and secret storage are stated as capabilities. | Organisation constraint | Owner |
| D-5 | Delivery semantics | At-least-once; at-most-once | At-least-once (A-1). Reason: dropping events is worse than duplicates when ids are stable. | Owner wants at-most-once for some event types | Owner |
| D-6 | HTTP framework (intake/admin API and sender) | Any TypeScript option | No default. All HTTP is behind thin ports (`IntakeApi`, `HttpSender`) so the framework is replaceable. Constraint on the sender: configurable timeout, no automatic redirect following, response body size cap, DNS/IP checks (4.8). | Team standard | Owner |
| D-7 | Signature algorithm | HMAC-SHA-256 shared secret; asymmetric (e.g. Ed25519) | HMAC-SHA-256 over `id.timestamp.body`. Reason: simplest for receivers to verify. Asymmetric avoids sharing a secret but raises receiver effort. Header carries an algorithm/version tag so the choice can change without a breaking contract. Allowed to change. | Receivers cannot hold shared secrets, or compliance requires asymmetric | Owner |
| D-8 | Retry parameters | base, multiplier, cap, jitter style, max attempts, max retry window, per-attempt timeout | Full jitter: `delay = random(0, min(cap, base * 2^n))`. Placeholder values to be set by the owner: base 30 s, cap 1 h, window 24 h, timeout 10 s, with max attempts derived from the window. These numbers are guesses, not sourced. | Receiver SLAs, cost of long retry windows | Owner |
| D-9 | Retention | Period for events, attempts, audit records, DLQ payloads | No default value. The design requires retention to be a per-record-class setting with purge that is itself audited. Audit retention should be at least the DLQ retention (so replayed history is explainable). | Legal or contractual obligation | Owner (+ legal if applicable) |
| D-10 | User interface | None; API only; operator UI; tenant portal | API-only baseline. The replay and audit-read operations are defined as API operations. A UI is a consumer of those operations and is not designed here. | Owner wants a UI (becomes a separate planning task) | Owner |

Open questions (affect design but the baseline holds without an answer):

| ID | Question | Recommended default | Effect |
|---|---|---|---|
| Q-1 | How do events enter the delivery service (same-DB transactional outbox, intake API, event stream)? | Support both an in-transaction insert and an idempotent intake call behind one `IntakePort`. | 4.2 |
| Q-2 | Can a tenant have multiple endpoints; are events routed by type subscription? The brief doesn't say. | One tenant has many endpoints, and each endpoint has an optional list of event types. If subscription is out of scope, deliver every event to every active endpoint. | 4.1 |
| Q-3 | Who may trigger replay: platform operators only, tenants for their own deliveries, or both? | Authorization is a parameter of the replay API: the check is "caller is authorised for this tenant". Whether tenants themselves are callers is the owner's call. | 4.6, 4.7 |
| Q-4 | Replay scope: single delivery only, or bulk by filter? Replay of already-successful deliveries allowed? | Single delivery or single event per call, any terminal state, with a reason string. Bulk is a loop on top and is not designed here. | 4.6 |
| Q-5 | Is per-endpoint secret rotation required? | Data model supports multiple active secret versions per endpoint. Rotation workflow is not designed unless the owner asks. | 4.3 |
| Q-6 | Ordering: is per-endpoint or per-event ordering expected? | Not guaranteed. Receivers use the event timestamp and sequence id. Documenting this is part of the contract. | 4.3 |

| Q-7 | On DEAD: notify the tenant, auto-disable or circuit-break a repeatedly failing endpoint? | Neither. Expose metrics and a DEAD list only. | 4.5, 4.8 |
| Q-8 | Alert thresholds and SLO targets (oldest due age, DEAD rate)? | Owner sets them; until then the alerts exist as named conditions without numbers. | 4.9 |

## 4. Design

The approach and its alternatives are in section 5 and in `RECORD.md`.

### 4.1 Data model (logical; physical store is D-3)

- `endpoint(tenant_id, endpoint_id, url, status, event_type_filter?, created_at)`; `endpoint_secret(tenant_id, endpoint_id, version, secret_ref, active_from, active_until)`. Secret values are held in a secret store (capability, D-4), never in the audit log.
- `event(tenant_id, event_id, intake_key, type, payload, created_at)` with UNIQUE(tenant_id, intake_key).
- `delivery(tenant_id, delivery_id, event_id, endpoint_id, state, attempt_count, next_attempt_at, lease_owner, lease_expires_at, replay_of?, created_at, terminal_at?)`, UNIQUE(tenant_id, event_id, endpoint_id) for non-replay rows.
- `attempt(tenant_id, delivery_id, attempt_no, started_at, finished_at, outcome, http_status?, error_class?, response_excerpt (truncated, redacted), latency_ms, signature_version)`: append-only.
- `audit_entry(tenant_id, entry_id, at, actor, action, subject, details)`: append-only; covers state transitions, replay requests, retention purges, endpoint and secret changes (Q-5).
- Fan-out: at intake, one `delivery` is created in the same transaction as the event for each endpoint that is active and matches the filter at that moment. An endpoint added later does not receive past events (replay can target it, Q-4). An endpoint disabled while deliveries are PENDING: those deliveries are still attempted unless the owner decides otherwise under Q-7. Endpoint administration itself is not designed here.
- Uniqueness: a partial unique index on (tenant_id, event_id, endpoint_id) where `replay_of` is null; `replay_key` is unique per tenant.
- Every table carries `tenant_id` as a leading key column. Every query path takes tenant_id from the authenticated context, not from the request body.

### 4.2 Intake and idempotency (R-2)

- Producer-side: the host calls `IntakePort.publish(tenant, intake_key, type, payload)`. Repeating the same `intake_key` returns the existing event and creates no new deliveries. Where Q-1 allows, the insert runs inside the host's business transaction, so "state changed" and "event recorded" cannot diverge.
- Delivery-side: for a given (event, endpoint) there is one `delivery`. The wire `webhook-id` is the `event_id`, identical across every retry and every replay. Receivers deduplicate on it. A different header carries `delivery_attempt` and a `replayed` flag.
- Lease and fencing: lease duration is longer than the attempt timeout plus margin (values in T-04). Every state write is a compare-and-set on (delivery_id, lease_owner, attempt_no). A slow worker that finishes after its lease was reclaimed fails the write and records nothing as the outcome (its late result is logged only), so two workers cannot both transition a row.
- Crash safety: a worker that dies mid-attempt leaves a lease that expires; the delivery is reclaimed and re-attempted, which can duplicate a request whose response was lost. This is accepted under A-1 and is why the receiver contract (4.3) documents deduplication.

### 4.3 Wire contract and signing (R-1)

- Request: POST, JSON envelope `{event_id, type, created_at, tenant_ref?, data}`. Size cap is a decision (default to be set in T-03).
- Headers (names illustrative): `webhook-id`, `webhook-timestamp`, `webhook-signature` (`<version>,<base64 signature>`; several values allowed during rotation), `webhook-delivery-attempt`, `webhook-replayed`.
- Signature base string: `webhook-id + "." + webhook-timestamp + "." + raw body bytes`. The timestamp and signature are regenerated for every attempt (and the attempt row records the signature version used), so a late retry stays inside the tolerance window; `webhook-id` stays constant. Signing the timestamp lets receivers reject stale requests (replay-attack window, tolerance is a decision default 5 min). Algorithm per D-7.
- Success: any 2xx. Other classification is in 4.4.
- Contract publishes: verification steps with a worked test vector; deduplication guidance; no ordering guarantee (Q-6).

### 4.4 Delivery state machine and retries (R-3, R-4)

States: `PENDING` (with `next_attempt_at`), `IN_FLIGHT` (leased), `SUCCEEDED`, `DEAD`.
Transitions:
- PENDING→IN_FLIGHT when claimed and `next_attempt_at <= now`.
- IN_FLIGHT→SUCCEEDED on 2xx.
- IN_FLIGHT→PENDING on a retryable failure with a new `next_attempt_at = now + delay(n)`.
- IN_FLIGHT→DEAD on a non-retryable outcome, or when `attempt_count` reaches the max or the retry window elapses (D-8).
- IN_FLIGHT→PENDING on lease expiry with no outcome, recorded as an attempt with outcome `lease_lost`. A `lease_lost` attempt counts toward `attempt_count`, so a payload that repeatedly crashes workers reaches DEAD instead of looping.
- Any terminal state (SUCCEEDED or DEAD) → a new delivery row with `replay_of`, only through the replay API (4.6; Q-4 default). Terminal rows are never mutated, so the audit story stays simple.

Failure classification (default per A-6; the owner may change it in T-03):

| Outcome | Class | Next state |
|---|---|---|
| 2xx | success | SUCCEEDED |
| Network error, timeout, 5xx, 408, 429 | retryable | PENDING (429/503 `Retry-After` honoured up to the D-8 cap) |
| 3xx (redirects are not followed) | non-retryable | DEAD |
| 400, 401, 403, 404, 410 and other 4xx | retryable, because receivers often misconfigure temporarily; 410 is the example the owner may want non-retryable | PENDING |
| Blocked by egress control (optional control, AT-22) | non-retryable | DEAD |
| Lease lost | retryable, counts as an attempt | PENDING |

The 4xx row is a judgement made to favour delivery over load on receivers; it is not sourced. The "non-retryable" set is therefore small by default. Use D-8 to extend it.
Delay: full jitter formula from D-8. The random source is injected so tests are deterministic.

### 4.5 Dead-letter handling (R-4)

DEAD is a state, not a second store: payload and every attempt remain queryable under the same tenant scope. Entering DEAD writes an audit entry and increments a metric. Listing DEAD deliveries by tenant/endpoint/time is an API operation. Whether to notify the tenant on DEAD or to auto-disable a repeatedly failing endpoint is not in the brief, so it is Q-7 (default: neither; only expose metrics and a list).

### 4.6 Manual replay (R-5)

- `replay(tenant, delivery_id | event_id, reason)` creates a new `delivery` row with `replay_of = original`, `state = PENDING`, same `event_id` on the wire plus `webhook-replayed: true`. It runs the same signing and retry path.
- Authorization per Q-3. Replay is allowed from any terminal state (SUCCEEDED or DEAD, Q-4 default) and requires a reason. An optional per-tenant rate limit (see optional controls) keeps replay from becoming a self-inflicted load spike; its value would be set in T-03.
- Each call writes an audit entry (actor, reason, original id, new id). Replay uses the endpoint's current URL and current active secret, and this is documented. It does not resurrect a deleted endpoint.
- Replay is idempotent per request: an optional `replay_key` repeated returns the same new delivery.

### 4.7 Audit log (R-6)

- What is recorded: every attempt (4.1 `attempt`) and every state transition, replay, purge, endpoint or secret change (`audit_entry`).
- Properties: append-only (enforced by store permissions, a decision in D-3 capability list), tenant-scoped reads, no secrets and no full response bodies (excerpt capped and redacted), payload hash recorded in place of payload in `audit_entry` where retention differs.
- Purge: retention purge runs under a separate, narrowly scoped role that can delete only expired rows by record class; the service role used for normal writes cannot delete (AT-31). The purge writes its own audit entry (AT-32). The purge mechanism is a D-3 capability.
- Read API: by delivery, by event, by tenant/time window. Retention per D-9.
- Question the log must answer (acceptance AT-30): for event E and endpoint P, list every attempt with time, outcome and latency, plus any replays and who triggered them.

### 4.8 Tenant isolation (R-7)

Three layers, all required, not just one:
1. Data: tenant_id on every row and key, enforced by the store's row-level policy if D-3 supports it, otherwise by a single repository layer that cannot run an unscoped query. Cross-tenant access tested at the API and at the store level.
2. Access and secrets: credentials for the admin/replay/audit APIs are tenant-scoped. Each endpoint has its own secret; one tenant's secret never signs another's request.
3. Resources: a slow or failing receiver of tenant A must not delay tenant B. The scheduler enforces per-tenant and per-endpoint concurrency caps and picks work fairly across tenants (values: decisions in T-02). A circuit-breaker per endpoint is optional (Q-7).
Also, because receivers are tenant-supplied URLs: the sender blocks private, loopback and link-local destinations after DNS resolution and connects to the resolved address it checked (pinned, so rebinding between check and connect fails), does not follow redirects, caps response size and time. [Optional control, derived from A-5; not counted as R-7 coverage. The owner confirms.]

### 4.9 Observability (R-8)

- Metrics (names illustrative): deliveries by outcome; attempt latency histogram; end-to-end latency from event creation to first success; retry count distribution; number and age of oldest `PENDING` due rows; DEAD count and rate; lease-lost count; replay count; intake rejects. Tenant as a label is limited (cardinality) and is a decision; default is to label by tenant only for the top-level DEAD/age metrics and keep the rest aggregate with per-tenant detail in logs.
- Logs: structured, one line per attempt and transition, with `tenant_id`, `event_id`, `delivery_id`, `attempt_no`, and a correlation id from the host request if present. No secrets or payloads.
- Traces: span per attempt linked to the intake span. Telemetry stack: a decision (not named in the brief), default is a vendor-neutral instrumentation API.
- Alerts and SLOs: alert candidates are oldest due age above threshold, DEAD rate above threshold, claim-loop heartbeat missing. Thresholds are the owner's (Q-8).
- Distinction: the audit log is the record of truth for "what happened to this delivery"; metrics and logs are for operating the service. Neither substitutes for the other.

### 4.10 Acceptance tests (R-9)

Environment: a controllable fake receiver (scriptable status, delay, drop, and record of every received request), a controllable clock, an injected random source, and two or more tenants. Tests are written against the API and state machine, not internal tables, except where marked [store-level].

| ID | Covers | Given / When / Then |
|---|---|---|
| AT-01 | R-1 | Given an endpoint with a secret, when an event is delivered, then the receiver recomputes the signature over id, timestamp and raw body and it matches the published test vector. |
| AT-02 | R-1 | Given a tampered body or wrong secret or a timestamp older than tolerance, then a reference verifier rejects it. |
| AT-03 | R-1, R-7 | Given tenants A and B, then a request for A never verifies with B's secret. |
| AT-04 | R-2 | Given the same `intake_key` published twice (also concurrently), then one event and one delivery per endpoint exist. |
| AT-05 | R-2 | Given a retry or a replay, then `webhook-id` equals the original `event_id`, the attempt number advances, and replay carries the replayed flag. |
| AT-06b | R-2 | Given a worker whose lease was reclaimed and which then finishes late, then its write is rejected and the row has one outcome per attempt. |
| AT-06 | R-2 | (Needs a fault-injection hook at the worker port that stops a worker between send and record; this is a test seam, not product behaviour.) Given a worker killed after sending but before recording the result, when the lease expires, then the delivery is re-attempted, an attempt row `lease_lost` exists, and the receiver sees the same `webhook-id` (duplicate tolerated, not lost). |
| AT-07 | R-3 | Given a receiver returning 500 N times then 200, then the delivery ends SUCCEEDED, attempt count N+1. |
| AT-08 | R-3 | Given an injected random source (jitter is verified with scripted draws such as 0, 0.5 and 1, not statistically), then each scheduled delay lies in `[0, min(cap, base*2^n)]`, grows by attempt until the cap, and with different draws delays differ (jitter present). |
| AT-09 | R-3 | Given a 429 with `Retry-After`, then the next attempt respects it up to the cap. |
| AT-10 | R-3 | Given a receiver slower than the attempt timeout, then the attempt is recorded as `timeout` and retried. |
| AT-11b | R-3, R-4 | Given a worker that crashes on every attempt, then `lease_lost` attempts count and the delivery reaches DEAD. |
| AT-11 | R-4 | Given permanent failure, when the max attempts or window is reached, then the delivery is DEAD, payload and attempts remain readable, and a DEAD audit entry and metric exist. |
| AT-12 | R-4, R-7 | Given DEAD deliveries in A and B, then listing as A returns only A's. |
| AT-13a | R-5 | Given a SUCCEEDED delivery, replay with a reason creates a new delivery with `replay_of`; the original is unchanged. |
| AT-13 | R-5 | Given a DEAD delivery and a now-healthy receiver, when replay is called with a reason, then a new delivery with `replay_of` succeeds and the original row is unchanged. |
| AT-14 | R-5, R-7 | Given tenant B's credentials, replay of tenant A's delivery is refused and audited as denied. |
| AT-15 | R-5, R-2 | Given the same `replay_key` twice, then one new delivery exists. |
| AT-16 | optional | Given replay requests above the per-tenant limit, then excess calls are rejected. |
| AT-20 | R-7 | Given tenant A's receiver is hung and A has thousands of due deliveries, then tenant B's delivery starts within X seconds, where X is a named parameter fixed in T-02 (the test is not valid until X is fixed). |
| AT-21 | R-7 | [store-level] An unscoped query path does not exist, or returns nothing under the row policy, when the tenant context is B. |
| AT-22 | optional |  Given an endpoint URL resolving to a private address, or a redirect, then no request is made to it and the attempt is recorded as blocked. |
| AT-30 | R-6 | Given a delivery with failures, a DEAD transition and a replay, then the audit read returns the full ordered history with actors, with no secret or full response body present. |
| AT-31 | R-6 | [store-level] An attempt or audit row cannot be updated or deleted by the service role; only the purge role can delete, and only expired rows. |
| AT-32 | R-6, R-10 | Given a retention period configured per record class, then a purge removes only expired classes and writes its own audit entry. |
| AT-40 | R-8 | Given a scripted scenario of success, retry, DEAD and replay, then the expected metric series and one structured log line per attempt exist with the correlation fields. |
| AT-41 | R-8 | Given the scheduler loop stops, then the heartbeat alert condition becomes true. |
| AT-50 | R-10 | The decision register has no entry marked "undecided with no default and no decider". (Document check.) |

### 4.11 Traceability

Each of R-1..R-8 has at least two ATs above, and each AT names its requirement (AT-16 and AT-22 are tagged optional). R-9 is the suite itself, and R-10 is covered by AT-50 plus the decision register. T-07 produces the matrix as a table and verifies no R-n is empty and the count claims are true. Test tooling (test runner, containers) is a decision in T-07, default: the host API's existing test framework.

## 5. Chosen approach and why

- Chosen: a custom delivery subsystem whose source of truth is a delivery state machine in the transactional store, with append-only attempt and audit records. The scheduler, HTTP sender, secret store and telemetry sit behind ports, so each unspecified technology is swappable without changing the behaviour the acceptance tests check.
- Direct approach (what the brief alone suggests): the usual pipeline of an intake API, a queue with a delayed-retry topic, workers, a DLQ topic, a separate audit table.
- What changed relative to the direct approach:
  1. DLQ is a state (`DEAD`) in the same store rather than a separate queue. Reason: replay, audit and tenant scoping need no cross-store consistency. [Reasoned from a lighter independent exploration; not benchmarked.]
  2. The queue is optional and demoted to a wake-up hint; the store holds scheduling state. Reason: fewer moving parts, and the queue choice stops blocking the design (D-2). Weakness: contention at high volume (A-3), so the first experiment is T-02.
  3. T-01 runs a build-vs-buy gate before any detailed build work, because a hosted delivery product might cover R-1..R-8. The brief says "design", so building stays the baseline until T-01 says otherwise.
- Change the choice if: T-01 shows a product covers R-1..R-8 with tunable backoff and acceptable retention (switch to D-1(b); sections 4.3, 4.10 still apply as the acceptance suite for the vendor). T-02 shows claim throughput insufficient (switch the scheduler to a queue, D-2).
- Rejected: pull-only event feed (consumers poll with a cursor). It removes sender-side machinery but is not a webhook and does not satisfy signed push delivery or backoff. Kept only as a possible later addition; not added here, since the brief doesn't ask.

## 6. Work plan (planning and verification work; no implementation)

### T-01 Build-vs-buy paper check (cheapest check of the key assumption)
- Serves: G-7, R-10. Why: if a product covers the brief, most of section 4 becomes an acceptance suite rather than a build.
- Executor: planner / tech lead. Prereq: none.
- Do: score two or three candidate products against R-1..R-8 and D-8, D-9 using their current documentation (the recalled facts in RECORD.md are unverified).
- Output: one-page comparison. Pass: each R-n marked covered / partly / not covered with a documentation citation.
- Branch: if one product covers all R-n with tunable retries → recommend D-1(b) to the owner and rewrite section 4 as an integration plus acceptance suite; otherwise continue.

### T-02 Scheduler contention and fairness spike design
- Serves: G-1, G-4. Why: the largest execution risk is the DB-backed claim loop, so it is measured before more design. Prereq: D-3 chosen or a stand-in store.
- Do: define the experiment (claim rate, hot rows, many tenants with one hung receiver). Run against a throwaway harness when the owner approves.
- Pass: the claim loop sustains the target rate in A-3 with AT-20 satisfied. Target rate is the owner's number; if none is given, record that and test at ten times the estimated peak.
- Branch: pass → keep D-2 baseline; fail → swap to a queue behind the port, then rerun AT-20.

### T-03 Wire contract and parameter sheet
- Serves: G-2, G-3, G-7. Prereq: D-7 and D-8 defaults accepted or overridden by the owner.
- Do: finalise headers, size cap, timestamp tolerance, failure classification (A-6), retry numbers, replay rate limit; produce a signature test vector.
- Pass: a third party can write a verifier from the document alone and the test vector passes.

### T-04 State machine and data model specification
- Serves: G-1. Prereq: T-03 (parameters), T-02 not required to start.
- Do: write the transition table with guards, the lease protocol, the uniqueness constraints, the audit event list.
- Pass: every transition has an owner (worker, replay API, purge) and at least one AT; no state has an exit that is missing.

### T-05 Tenant isolation model
- Serves: G-4. Prereq: D-3 capability list.
- Do: fix isolation mechanism per layer, fairness policy, egress rules.
- Pass: AT-03, 12, 14, 20, 21, 22 each have a defined mechanism that makes them fail without it.

### T-06 Observability spec and security review of the design
- Serves: G-5. Prereq: T-04.
- Do: metrics list with labels and cardinality note, log schema, alert candidates, and review of 4.8 egress and 4.3 replay-attack handling.
- Pass: every state transition emits a metric or log defined here; owner sets thresholds (Q-8) or they are marked open.

### T-07 Acceptance suite specification and traceability matrix
- Serves: G-6. Prereq: T-03..T-06.
- Do: expand the AT table into executable specs with fixtures; fake receiver, clock and random source defined.
- Pass: matrix covers R-1..R-9, each AT is runnable by someone else, and AT-50 is true.

### T-08 Handover and owner decisions
- Serves: G-7. Do: list D-n and Q-n still open, with the effect of each on tasks; ask the owner for a decision on D-1, D-8, D-9, Q-3.
- Pass: no D-n lacks a decider and a default.

Replan when: T-01 recommends buy; T-02 fails; the owner answers Q-1 or Q-2 in a way that changes the data model; any R-n turns out not testable.
Cost estimate: planning tasks are document work, T-02 needs a throwaway database and the owner's approval before running anything.

## 7. Handover

- Next action: owner reviews section 3 and answers D-1, D-8, D-9, Q-3 first.
- Unverified assumptions: A-1, A-2, A-3, A-5, and the recalled product facts in RECORD.md.
- Authority: implementation, deployment and paid services need the owner's approval.
- If new facts appear: `/phm-planning revise docs/phm-planning/2026-12-10-reliable-webhook-delivery <what changed>`

## 8. Decision record (short; detail in RECORD.md)

- Original request: `brief.md`, "Reliable webhook delivery", case `reliable-webhook-delivery`.
- Alternatives compared: see RECORD.md.
- Review: 2026-12-10, same-model fresh-context reviewer (not an independent model). 13 findings, all accepted and fixed (scope separation of optional controls, ID definitions, retry classification table, replay from any terminal state, purge role, fencing, lease_lost counting, per-attempt re-signing, fan-out rules, parameterised tests). Finding 13 (heavy for a planning deliverable) is partly accepted: T-01 stays first so the buy gate precedes design effort. Open blockers: 0.
- Change log: 2026-12-10 created; revised after review.

<<RECORD.md>>
# Decision record — reliable webhook delivery

## Original request
`brief.md`: "Design reliable webhook delivery for a TypeScript SaaS API." Nine required coverage items; unspecified: queue, database, cloud, HTTP framework, signature algorithm, retry limit, retention period, user interface. Planning artifacts only; no extra product requirements.

## Request anatomy
| Item | Role | Note |
|---|---|---|
| Nine coverage items | Required | Each became R-1..R-9 |
| TypeScript SaaS API | Context constraint | R-11 |
| Unspecified list | Required to be exposed | D-3,4,6,7,8,9,10 and D-2 |
| Delivery semantics, ordering, endpoint model, replay authorization | Not in brief | Raised as D-5, Q-2, Q-3, Q-4, Q-6; no requirement added |
| Egress/SSRF controls | Inferred control | Placed under R-7 and flagged for owner confirmation |

## Independent exploration (2 same-model sub-agents, fresh context, different constraints; both answered from memory without checking sources)
- Constraint "existing products only": Svix (hosted/self-hosted) is the only good fit; gaps: fixed retry schedule, plan-limited retention, DLQ only as failed+recover, logical tenant isolation. Hookdeck Outpost: uncertain maturity. Cloud event bus with HTTP destination: no payload signing, weak per-delivery replay. All [unverified]; this is why T-01 exists.
- Constraint "shrink the problem": outbox table as queue with a state machine (adopted in part); consumer-pull cursor feed (rejected: not a webhook); pull + push doorbell (rejected: hybrid with little saving).

## Alternatives
| Alternative | Principle | Fact that would select it | Verdict |
|---|---|---|---|
| Direct: intake + queue + retry topic + DLQ topic + audit table | Queue holds scheduling state | Existing managed queue with native delay and DLQ, high volume | Not baseline; reachable via the scheduler port |
| Chosen: DB state machine, DLQ as state | Store holds truth | Modest volume (A-3), need for simple audit/replay | Baseline |
| Buy: hosted delivery product | Outsource the engine | T-01 shows full coverage and tunability | Gate at T-01 |
| Pull feed | Consumer polls | Owner drops "webhook" push requirement | Rejected |

Fusion: the chosen baseline keeps the queue only as an optional wake-up hint, and keeps the buy option open as a gate. The queue and product alternatives feed back as the interface-stable ports and as T-01.

## Self-attack (author)
- Purpose drift: no product requirement added; Q-7 notification/auto-disable, bulk replay and UI are explicitly not designed.
- Biggest execution risk: claim-loop contention and tenant starvation, hence T-02. [inference]
- Metric gaming: ATs could pass by testing only the happy path. Mitigated by failure-injection ATs (06, 10, 20, 22) and store-level ATs.
- Overreach: retry numbers in D-8 are guesses and labelled so.

## Review
Same-model fresh-context review, 13 findings (1 scope drift, 8 design/contradiction, 1 test, 1 minor, 1 process, 1 coverage-claim error). All accepted and fixed in PLAN.md sections 2, 3, 4.1-4.11. The label is not an independent-model review.

## Changes
- 2026-12-10: created.
