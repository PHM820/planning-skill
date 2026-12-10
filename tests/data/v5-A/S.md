<<FINAL MESSAGE>>
Mode: standard. The brief's nine concerns interact, and nine technology choices are left open on purpose.

I wrote the plan to `docs/phm-planning/2026-12-10-reliable-webhook-delivery/PLAN.md`. It is planning only: no code, and I didn't ask you any questions. I fixed two cross-reference slips in it afterwards (an acceptance-test ID and a section number).

- **Purpose:** webhook delivery a customer can trust and an operator can explain and repair, covering the brief's nine areas and nothing more.
- **Direct plan vs. changed decisions:** I kept the direct plan, an in-house outbox with delivery workers and an append-only attempt log. I made two changes:
  - **Swappable transport:** the HTTP sender and scheduler sit behind an interface, so a managed webhook service stays possible.
  - **Build-vs-buy check first:** T-01 checks build-vs-buy before anything else, since that is the cheapest decision to reverse.
- **What the plan contains:**
  - **Brief requirements:** R-1…R-11 are the brief's own list and nothing else.
  - **Choices:** 13 decisions, each with options, a recommended default and what would change it.
  - **Questions:** 7 open questions.
  - **Assumptions:** 7 assumptions.
  - **Design and tests:** the design, plus 18 technology-neutral acceptance tests mapped to the requirements.
  - **Tasks:** tasks T-01 to T-06.
- **Open choices:** every choice the brief left unspecified appears as a decision or question. That covers queue, database, cloud, HTTP framework, signature algorithm, retry limit, retention and UI. My placeholder numbers (retry base, cap and timeout) are marked as placeholders.
- **Extras I didn't take as requirements:** circuit-breaking, SSRF protection, bulk replay and secret rotation are listed as options or risks for T-02.
- **Review:** this was a self-review only, with no independent reviewer and no external research.
- **Status and next action:** the status is DRAFT, because the seven questions block starting implementation. The next step is for you to answer Q-1…Q-7 or accept the defaults, then run T-01.

<<FILE docs/phm-planning/2026-12-10-reliable-webhook-delivery/PLAN.md>>
# Reliable webhook delivery — planning artifact

Status: DRAFT (plan is complete for its purpose; 7 open questions block *implementation start*, not this document — see §6)
Depth: standard — the brief names nine concerns that interact (retries × idempotency × replay × audit × tenant isolation), and the brief deliberately leaves nine technology choices open, so the main risk is hidden decisions, not missing features.
Purpose: Produce a design plan for reliable webhook delivery for a TypeScript SaaS API, covering the nine areas in `brief.md`, with every unspecified technology choice exposed as a Decision (D), Assumption (A) or Open question (Q).
Next action: Product/engineering owner answers Q-1…Q-7 (or accepts the recommended defaults) → then T-01.
Open decisions: Q-1…Q-7 (recommended defaults given in §3).
Last review: 2026-12-10, self-review only (no independent reviewer was run); unresolved blockers: 0 design blockers, 7 open questions.
Updated: 2026-12-10 initial version.

Scope note: this is planning only. No code, infrastructure or vendor selection was done. Nothing here adds product requirements beyond `brief.md`; items beyond the brief's nine bullets are labelled as design decisions or options, not requirements.

---

## 1. Why

- **Background:** A TypeScript SaaS API needs to notify its customers' systems of events by HTTP callback (webhook). Naive "fire an HTTP POST" delivery loses events, duplicates them, and gives support no way to answer "was it delivered?".
- **Top-level purpose:** Webhook delivery that a customer can trust and an operator can explain and repair.
- **What changes on success:** Events are not silently lost; receivers can verify the sender and safely deduplicate; failures are retried sensibly, end up somewhere visible, and can be replayed by hand; one tenant's problem does not hurt another; operators can see what is happening.
- **Success evidence (for the later implementation; nothing is measured by this planning step):**
  - Acceptance tests AT-01…AT-18 in §4.10 pass against whatever stack is chosen. (Proxy measure.)
  - Underlying value: an operator can answer "what happened to event X for tenant Y?" from the audit log alone, without reading code or raw logs. Check by a scripted walkthrough of three scenarios (success, retry-then-success, dead-letter-then-replay).

## 2. Requirements, goals, assumptions

### Protected requirements (the brief's own list; nothing added)
| ID | Requirement | Source |
|---|---|---|
| R-1 | Webhooks are signed | brief |
| R-2 | Idempotency | brief |
| R-3 | Retries with exponential backoff and jitter | brief |
| R-4 | Dead-letter handling | brief |
| R-5 | Manual replay | brief |
| R-6 | Delivery audit log | brief |
| R-7 | Tenant isolation | brief |
| R-8 | Observability | brief |
| R-9 | Acceptance tests | brief |
| R-10 | Target is a TypeScript SaaS API | brief |
| R-11 | Unspecified choices (queue, database, cloud, HTTP framework, signature algorithm, retry limit, retention period, user interface) must be exposed as decisions/assumptions/open questions | brief |

### Goals (changeable, serve the purpose)
| ID | Goal | Serves |
|---|---|---|
| G-1 | A technology-neutral design (state machine, data model, contracts) that holds whichever queue/DB is chosen | R-1…R-8, R-11 |
| G-2 | A decision register where each open choice has options, a recommended default, and a "what would change it" trigger | R-11 |
| G-3 | Technology-neutral acceptance tests mapped to every requirement | R-9 |
| G-4 | A task list a later implementer can start from, with the cheapest checks first | all |

### Scope / non-scope
- In scope: design and plan for the nine areas.
- Out of scope: implementation, infrastructure provisioning, vendor purchase, a UI (the brief leaves UI open: see D-9), customer-facing docs.

### Assumptions (stated, not facts; confirm via T-01)
| ID | Assumption | If wrong |
|---|---|---|
| A-1 | Delivery semantics are **at-least-once**; exactly-once over HTTP is not achievable, so "idempotency" means the receiver can deduplicate safely (stable IDs) plus the sender never creates duplicate *events* for one trigger. | If the brief meant strict exactly-once, requirements need renegotiation: not technically possible end to end. |
| A-2 | Events are produced by the SaaS API's own business logic; there is one producer codebase. | If many producers, an event-ingest API is also needed. |
| A-3 | Each tenant registers one or more HTTPS endpoint URLs and chooses which event types go to which. (Registration itself is existing/adjacent behaviour; this plan only consumes it.) | If no registration exists, a small registration surface becomes a prerequisite task. |
| A-4 | No ordering guarantee between events is required. | If ordering is required, per-endpoint serialization is needed, which changes the queue and retry design (Q-6). |
| A-5 | An event must not be lost once the business change that caused it is committed. | If best-effort is acceptable, the outbox in D-1 can be dropped for a simpler enqueue. |
| A-6 | A "successful" delivery is an HTTP 2xx response within a timeout. | Adjust the classification table in §4.4. |
| A-7 | A single deployment/region initially. | Multi-region affects queue and DB choices. |

## 3. Chosen plan, decisions and open questions

### 3.1 Core approach
**Transactional outbox + asynchronous delivery workers + explicit delivery state machine + append-only attempt log.** The event row is written in the same DB transaction as the business change; workers claim due deliveries, sign and POST, record every attempt, and schedule the next attempt or move to dead state. Replay creates a new, linked delivery.

- **Direct plan (the brief taken at face value):** Build the above in-house, using the stack the SaaS already runs.
- **Alternatives considered (different working principle):**

| Alternative | Working principle | Fact that would make us choose it |
|---|---|---|
| Direct plan: in-house outbox + workers | Own the pipeline in the existing DB/stack | Team already runs a DB and a job runner; wants control over audit and tenancy model |
| Managed webhook service (a hosted "webhooks as a service" product) | Outsource signing, retries, DLQ, replay, portal | Team is small, no existing queue, and the vendor's tenant model, data residency and cost are acceptable. [unverified: no vendor was evaluated; no vendor names are recommended here] |
| Inline synchronous send with minimal retry in the request path | No queue at all | Only if A-5 is false and volume is tiny; fails R-3/R-4 in practice (retries would block or be lost on restart) |
| Do nothing / best-effort fire-and-forget | n/a | Does not satisfy the brief; listed only as the baseline |

- **Changed vs the direct plan:** Direct plan kept as the core. Two additions from the alternatives: (1) a **delivery-transport interface** so the HTTP sender and scheduler are swappable, which keeps a managed service viable as a later or partial option (D-2); (2) T-01 includes a build-vs-buy check *before* committing, because it is the cheapest decision to flip early.
- **This choice changes if:** the build-vs-buy check (T-01) shows an acceptable managed service; or Q-6 says strict ordering is required; or the existing stack has no transactional store that can host the outbox.

### 3.2 Decision register (each unspecified choice from the brief, plus the ones it implies)
Status key: **Open** = needs a human answer; **Default** = proposed, reversible, proceed unless told otherwise.

| ID | Choice | Options | Recommended default (and why) | Status | Changes if |
|---|---|---|---|---|---|
| D-1 | Event capture | Transactional outbox; enqueue after commit; CDC | Outbox in the primary DB: only option that gives A-5 without a distributed transaction | Default | Primary DB isn't transactional or multi-store writes |
| D-2 | Queue / scheduler | DB table polled with row locking; managed cloud queue; Redis-based job library; message broker | **Open (Q-1).** Provisional: use whatever the stack already runs. Design assumes only: "claim due items, visibility timeout, delayed re-enqueue at arbitrary time" | Open | Volume, existing infra, cloud choice |
| D-3 | Database | Relational (e.g. Postgres) vs document/NoSQL | **Open (Q-2).** Design needs: transactions with the business write, indexed by tenant, append-only attempt storage | Open | Existing stack |
| D-4 | Cloud provider / hosting | any | **Open (Q-3).** Design is cloud-neutral; no provider-specific service is required | Open | Org constraints |
| D-5 | HTTP framework (API side, for endpoint/replay/audit APIs) | Fastify, Express, NestJS, others | Use the framework the API already uses; none introduced by this plan | Default | N/A |
| D-6 | Signature algorithm | HMAC-SHA-256 shared secret; asymmetric (e.g. Ed25519) | HMAC-SHA-256 over `timestamp + "." + raw body`: simple, widely implemented by receivers. Asymmetric if receivers must verify without holding a secret | Default (confirm Q-4) | Receivers' tooling or compliance asks |
| D-7 | Retry policy | Limit, base, cap, window | Exponential backoff with **full jitter**: `delay = random(0, min(cap, base × 2^(attempt-1)))`. **Placeholders, not facts:** base 30 s, cap 1 h, max attempts ~8-10 or ~24-72 h window. Final numbers: Q-5 | Default shape; numbers Open (Q-5) | Customer expectations, load |
| D-8 | Retention period (audit log, dead letters, payloads) | days/months/years; payload vs metadata | **Open (Q-5b).** Design makes retention a configuration with a purge job; payload and metadata may have different retention | Open | Legal, cost, support needs |
| D-9 | User interface | None (API only); admin UI; tenant-facing portal | API-first (audit query, replay, dead-letter list as endpoints); any UI is a separate decision **Open (Q-7)** | Open | Who needs to operate it (support vs tenants) |
| D-10 | Secret storage and rotation | KMS-wrapped secret in DB; secrets manager | Per-endpoint secret, encrypted at rest; support two active secrets for rotation overlap. Mechanism depends on D-4 | Default (rotation is a design option, not a brief requirement) | Q-3 |
| D-11 | Observability stack | Vendor-neutral instrumentation vs a specific vendor | Emit via a vendor-neutral standard (OpenTelemetry-style metrics/traces + structured logs); backend open | Default (backend Open) | Existing tooling |
| D-12 | Replay semantics | Reuse same delivery row vs new linked delivery | New delivery row linked to the original; same event ID; own attempt history. Keeps audit append-only | Default | N/A |
| D-13 | Payload storage | Store snapshot at event time vs re-render at send time | Snapshot at event time, so retries and replay send the same body and the signature is reproducible | Default | Payload size/privacy concerns |

### 3.3 Open questions (each changes a decision; answer once, all together)
| ID | Question | Decision affected | Recommended default if unanswered |
|---|---|---|---|
| Q-1 | Which queue/scheduler does the platform already run, or may a new one be added? | D-2 | Use DB-backed queue in the same database if volume is modest; revisit at scale |
| Q-2 | Which database is the system of record? | D-3, D-1 | Relational with transactions |
| Q-3 | Cloud provider / hosting constraints, data residency? | D-4, D-10 | Cloud-neutral design |
| Q-4 | Do receivers have a required signature scheme or existing customer integrations to stay compatible with? | D-6 | HMAC-SHA-256 |
| Q-5 | Retry limit / total window, and retention periods (audit log, dead letters, payload bodies)? | D-7, D-8 | Placeholders in D-7; retention configurable, no default period asserted |
| Q-6 | Is ordering of events per endpoint/resource required? Does "idempotency" in the brief also include a client-supplied idempotency key on the API call that triggers an event (producer side), or only receiver-side dedup? | A-4, A-1, §4.2 | No ordering; support both producer-side dedup key and receiver-side event ID |
| Q-7 | Who operates replay and reads the audit log: tenants themselves, internal support, or both? UI needed now? | D-9, §4.6, §4.7 | Internal support and tenant API access scoped to own tenant; no UI |

## 4. Design

### 4.1 Core entities (technology-neutral)
- **Event**: `event_id` (stable, globally unique), `tenant_id`, `type`, `created_at`, payload snapshot (D-13), optional `dedup_key`.
- **Endpoint**: `endpoint_id`, `tenant_id`, URL, subscribed event types, secret(s) (D-10), enabled flag.
- **Delivery**: one per (event, endpoint) pair; `delivery_id`, `event_id`, `endpoint_id`, `tenant_id`, `state`, `attempt_count`, `next_attempt_at`, `replay_of` (nullable), timestamps.
- **Attempt** (append-only): `attempt_id`, `delivery_id`, `tenant_id`, start/end time, outcome class, HTTP status (if any), error class, duration, truncated response snippet.
- **Audit entry** (append-only): attempts plus state changes plus operator actions (replay, endpoint disable), each with actor and `tenant_id`.

### 4.2 Idempotency (R-2)
Three separate layers, which must not be confused:
1. **Event creation:** if a `dedup_key` is provided for the same tenant, a unique constraint makes a second create return the existing event. (Scope depends on Q-6.)
2. **Fan-out:** unique (`event_id`, `endpoint_id`) so a retried fan-out job cannot create two deliveries.
3. **Receiver side:** every request carries stable `event_id` and `delivery_id` headers (same across retries; a replay keeps `event_id` and has a new `delivery_id`) so receivers can deduplicate. Documented at-least-once contract (A-1).
Worker crash after the POST but before recording the result produces a duplicate send. This is accepted under A-1, and layer 3 is the mitigation.

### 4.3 Signing (R-1)
- Headers: `event_id`, `delivery_id`, timestamp, signature (header names are a decision for T-02).
- Signed string: `timestamp + "." + raw body bytes` (D-6 default). The timestamp lets receivers reject stale requests. Each attempt is re-signed with a fresh timestamp; the body is identical (D-13).
- Secrets never logged or returned after creation. During rotation, send signatures for all active secrets (D-10).
- Documented verification procedure with constant-time compare for receivers.

### 4.4 Delivery state machine and retries (R-3, R-4)
States: `pending → in_flight → succeeded` | `in_flight → retry_scheduled → in_flight …` | `→ dead`.
Outcome classification (defaults, A-6):
| Outcome | Action |
|---|---|
| 2xx within timeout | succeeded |
| network error, timeout, 5xx, 429 | retry (honour `Retry-After` if present, capped) |
| 4xx other than 408/429 | retry or dead? Default: treat as non-retryable-ish → retry limited times, then dead. **Decision for T-02** |
| 3xx | Not followed by default (decision, safer against redirects); counts as failure |
Backoff per D-7 with full jitter; per-attempt timeout is a decision (placeholder 10 s). Attempts and `next_attempt_at` persisted before the worker exits so restart loses nothing. A worker claims a delivery with a lease; expired leases are re-claimed.
Circuit-breaking/auto-disable of persistently failing endpoints is **not** in the brief; listed as an option for T-02 (it affects tenant isolation and load) and not planned unless approved.

### 4.5 Dead-letter handling (R-4)
- After the retry limit (Q-5), state → `dead`, retained with last error and full attempt history, and visible via list/query scoped by tenant.
- Dead items are never deleted by the retry path; only by retention (D-8).
- Metric and alert hook on dead-letter count/rate (see 4.8).

### 4.6 Manual replay (R-5)
- Replay targets a delivery (typically `dead` or `succeeded`) or an event+endpoint; creates a new delivery with `replay_of` set (D-12); same payload snapshot, new signature timestamp.
- Records actor, time, and reason in the audit log.
- Authorization: caller must belong to the delivery's tenant, or hold an internal operator role (Q-7). Bulk replay (e.g. all dead for an endpoint) is a design option; if included, it must be rate-limited so it cannot flood the endpoint or other tenants.
- Replay of an event whose payload has been purged by retention returns a clear error rather than re-rendering.

### 4.7 Audit log (R-6)
- Append-only; no update/delete outside retention purge.
- Every attempt and state transition and operator action is recorded with `tenant_id`, timestamps, outcome, status code, and actor.
- Stores the minimum needed: no secrets, signature values or auth headers; response bodies truncated; payload content retention governed separately (D-8).
- Query API by tenant, event, endpoint, state, time range; pagination required.

### 4.8 Observability (R-8)
- **Metrics** (names illustrative): deliveries created, attempts by outcome class, delivery latency (event creation to success), attempt duration, retry queue depth, oldest-due age (lag), dead-letter count and inflow, replay count. Label by tenant only if cardinality is acceptable (open point in T-02; otherwise per-tenant data comes from the audit log).
- **Logs:** structured, carry `tenant_id`, `event_id`, `delivery_id`, `attempt`, no secrets or payload bodies.
- **Traces:** one trace linking event creation → fan-out → each attempt, propagated via IDs (D-11).
- **Alerts (proposals):** growing oldest-due age, dead-letter inflow spike, attempt error rate. Thresholds depend on real traffic, so they are set after baseline.

### 4.9 Tenant isolation (R-7)
- **Data:** every table carries `tenant_id`; every query path takes it from the authenticated context, not from request input; enforce by repository-layer scoping and, if the DB supports it, row-level policies. Cross-tenant access returns "not found".
- **Secrets:** per-endpoint, never shared across tenants.
- **Noisy neighbour:** the scheduler must not let one tenant's backlog or slow endpoint starve others, e.g. per-tenant and per-endpoint concurrency limits and fair claiming. This is a design property to be tested (AT-16), mechanism depends on D-2.
- **Outbound safety:** endpoint URLs can point to internal network addresses (SSRF). The brief doesn't mention it; flagged as an **open risk** for T-02: either block private ranges / validate at send time or explicitly accept the risk.
- **Observability and replay** respect the same scoping (4.6-4.8).

### 4.10 Acceptance tests (R-9) — technology-neutral, Given/When/Then
Run against a stub receiver the test controls (programmable status, latency, and capturing requests).
| ID | Covers | Test |
|---|---|---|
| AT-01 | R-1 | Delivered request verifies with the documented algorithm and the endpoint secret; tampered body or wrong secret fails verification |
| AT-02 | R-1 | Request with timestamp older than tolerance is rejected by the reference verifier |
| AT-03 | R-1 | Secret never appears in logs, audit entries, or API responses after creation |
| AT-04 | R-2 | Two creates with the same tenant + `dedup_key` produce one event and one delivery per endpoint |
| AT-05 | R-2 | Retries and replay carry the same `event_id`; retries keep `delivery_id`, replay gets a new one |
| AT-06 | R-2 | Kill the worker after the POST but before result recording: event is delivered at least once and the duplicate carries identical IDs |
| AT-07 | R-3 | Receiver fails N times then succeeds: delivery ends `succeeded`; attempt gaps follow the bounded exponential envelope; jitter present (gaps not identical across runs/deliveries) |
| AT-08 | R-3 | Attempts survive a worker/process restart without loss or double-scheduling |
| AT-09 | R-3 | `Retry-After` and non-retryable status handling match the classification table |
| AT-10 | R-4 | After the retry limit the delivery is `dead`, appears in the dead-letter listing with last error and full history, and stops retrying |
| AT-11 | R-5 | Replaying a dead delivery re-sends the same payload, creates a new linked delivery, and records actor and time; success marks the new delivery `succeeded` |
| AT-12 | R-5, R-7 | Replay by a user from another tenant is denied; unauthorized/unknown role denied |
| AT-13 | R-6 | Each attempt, state change, and replay produces an audit entry; the audit log cannot be modified through the API |
| AT-14 | R-6 | Scripted walkthrough: three scenarios answerable from the audit log alone |
| AT-15 | R-7 | Tenant A cannot read, list, or replay tenant B's events, deliveries, endpoints, attempts, or audit entries (including via guessed IDs) |
| AT-16 | R-7 | A tenant whose endpoint hangs or fails heavily does not delay other tenants' deliveries beyond a stated bound |
| AT-17 | R-8 | The listed metrics change as expected in AT-07, AT-10, AT-11; logs carry `tenant_id`/`event_id`/`delivery_id` and no secrets |
| AT-18 | R-11 | Retention purge removes data past the configured period and leaves younger data; replay past purge returns the defined error |
(AT numbering is for this plan; pass thresholds such as "stated bound" are filled once Q-5/Q-1 are answered.)

## 5. Work plan (for a later implementer; planning step does not execute it)

### T-01 Cheapest check first: facts and build-vs-buy
- Serves: G-2, G-4 / R-11. Why: wrong stack or build-vs-buy answers would invalidate the most downstream work.
- Owner: product/engineering lead with the planner. Prerequisite: none.
- Do: answer Q-1…Q-7 (or accept defaults); inventory existing queue/DB/observability; confirm A-1…A-7; do a short, bounded look at whether a managed webhook service fits (cost, tenancy, residency). No vendor is recommended here.
- Output: filled decision register, confirmed or revised assumptions.
- Accept: every D-n is Default-confirmed or answered; no Open left that blocks T-02.
- Branch: if a managed service is acceptable, rewrite §3.1/§4 around it and shrink T-03…T-06 to integration and audit mapping; otherwise continue.

### T-02 Decision records for remaining design choices
- Serves: G-1, G-2. Needs: T-01.
- Do: settle header names, timeout, 4xx handling, redirect policy, retry numbers, metric label cardinality, SSRF stance, auto-disable option, bulk replay option.
- Accept: each has a written decision and reason.

### T-03 Data model and state machine spec
- Serves: G-1 / R-2, R-3, R-4, R-6, R-7. Needs: T-02.
- Do: concrete schema/DDL-equivalent for entities in 4.1 with uniqueness and tenant-scoping rules; transition table with allowed transitions.
- Accept: every acceptance test in 4.10 is expressible against the spec; reviewers can trace each R to a spec element.

### T-04 Contract spec (public)
- Serves: G-1 / R-1, R-2, R-5, R-6. Needs: T-02.
- Do: webhook request format, headers, verification guide with receiver examples; replay and audit-query API shapes.
- Accept: a reference verifier written from the doc alone passes AT-01/AT-02 (when implemented).

### T-05 Acceptance-test suite specification
- Serves: G-3 / R-9. Needs: T-03, T-04.
- Do: turn 4.10 into executable test descriptions with the stub receiver design and numeric bounds from Q-5.
- Accept: every R-1…R-8 has at least one test; every D-n that affects behaviour is referenced by a test or marked untested with a reason.

### T-06 Implementation outline and risk spike
- Serves: G-4. Needs: T-03.
- Do: slice into increments (outbox + one-attempt delivery → retries → dead/replay → audit query → observability). Spike the riskiest element, which is likely the scheduler's fair claiming and lease/restart behaviour (AT-08, AT-16), on the chosen queue.
- Accept: spike shows restart-safe leasing and no starvation under a slow-tenant scenario, or the queue choice (D-2) is reopened.

Re-plan when: Q-6 requires ordering; the spike fails; a managed service becomes viable; volume estimates differ widely from assumptions.
Cost and permissions: planning is complete at no external cost. Execution needs engineering time and decisions from the product owner; any implementation, deploy, vendor or paid service requires explicit user approval.

## 6. Handoff
- Next action: owner answers Q-1…Q-7 (one pass, defaults acceptable) → start T-01.
- Unconfirmed assumptions: A-1…A-7. The most damaging if wrong: A-5 (lossless capture) and A-4 (no ordering).
- Biggest execution risks (self-assessed; not independently reviewed): (1) at-least-once semantics misunderstood by stakeholders as "no duplicates"; (2) scheduler fairness and restart safety; (3) retention/purge conflicting with replay and audit.
- Authority boundary: implementation, deployment and paid services need user approval.
- On new facts: `/phm-planning revise docs/phm-planning/2026-12-10-reliable-webhook-delivery <what changed>`.

## 7. Decision record
- Original request: `brief.md` ("Reliable webhook delivery", case `reliable-webhook-delivery`) read in full; the invocation args asked for planning artifacts only, no added requirements, English, no follow-up questions.
- Alternatives: see §3.1.
- Review: self-review only. Checked: no requirement beyond the brief was added (circuit breaker, SSRF, bulk replay, secret rotation, metric alerts are labelled options or risks); every R maps to at least one test; every unspecified choice named in the brief has a D or Q (queue D-2/Q-1, database D-3/Q-2, cloud D-4/Q-3, HTTP framework D-5, signature algorithm D-6/Q-4, retry limit D-7/Q-5, retention D-8/Q-5, UI D-9/Q-7). No independent reviewer was used. No external sources or vendors were consulted; "managed service" is a category, not an evaluated option.
- Change history: 2026-12-10 created.
