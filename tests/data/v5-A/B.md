<<FINAL MESSAGE>>
I wrote three planning artifacts in `planning/`, all in English. I did not implement any code, and I added no product requirements beyond the nine in `brief.md`.

- **`01-plan.md`:**
  - **Purpose:** the nine capabilities all serve one outcome: each subscriber gets each event, the history can't be disputed, and tenants never affect each other.
  - **Facts vs. estimates:** over HTTP, delivery is at-least-once, not exactly-once. So "idempotency" means a stable ID the receiver can dedupe on.
  - **Mechanism comparison:** I rejected a direct "call, then retry in-process" design because a crash loses the retries. I compared three options: a transactional outbox with database-polling workers, a message broker with delayed redelivery, and a durable-workflow engine. I provisionally recommend the outbox. A throughput spike (S1) decides whether to switch to a broker.
  - **Design outline:** a technology-neutral design for each capability. Queue, database, UI and similar choices sit behind interfaces.
  - **Work plan:** tasks S0–S12, each with its purpose, acceptance criteria, and prerequisites or branches. S1 (throughput) and S2 (signature check against a second language) are the two spikes.
  - **Self-attack:** a table of weaknesses in the plan and the fix for each, and an out-of-scope list.
- **`02-decisions-assumptions-questions.md`:** a register of 10 decisions, 7 assumptions and 8 open questions. Each decision has a proposal marked provisional. This covers every item the brief left unspecified: queue, database, cloud, HTTP framework, signature algorithm, retry limit, retention and UI.
- **`03-acceptance-tests.md`:** technology-neutral tests grouped by capability. They use a scriptable fake receiver and an injected clock and random source, so the jitter tests aren't flaky.

Three things to check:
- **Placeholder load numbers:** the brief gives no load figures, so spike S1 would use placeholder numbers. The register flags these as assumptions, not requirements.
- **Outbound-address protection:** assumption A-6 treats blocking deliveries to private or internal addresses as part of tenant isolation. The brief doesn't name it. Its test, AT-TEN-6, is conditional and is removed if the assumption is rejected.
- **Numeric values left unset:** the retry limit, backoff base and cap, and retention periods have no numbers. They stay configuration items, because the brief doesn't set them.

<<FILE planning/01-plan.md>>
# Reliable Webhook Delivery — Plan

Source: `brief.md` only (case `reliable-webhook-delivery`). Nothing here is a new product requirement. Items the brief does not settle appear as **D-n** (decision), **A-n** (assumption) or **Q-n** (open question) and are listed in `02-decisions-assumptions-questions.md`. No code is produced.

## 1. Purpose behind the request

The brief lists nine capabilities. They serve one outcome: **a tenant's subscriber receives each event it should, despite failures on either side, and nobody can tell a different story afterward than what happened. One tenant can never see or disturb another.**

Mapping, so each capability stays tied to that outcome:

| Capability (mandatory, from brief) | What it is for |
|---|---|
| Signed webhooks | Receiver can verify origin and integrity |
| Idempotency | Retries and replays do not cause duplicate effects |
| Retries + exponential backoff + jitter | Survive transient receiver failure without a retry storm |
| Dead-letter handling | Failed deliveries are parked, not lost or retried forever |
| Manual replay | A human can recover after the cause is fixed |
| Delivery audit log | Accountability and debuggability |
| Tenant isolation | No cross-tenant leakage or noisy-neighbor harm |
| Observability | Operators detect and diagnose problems |
| Acceptance tests | Prove all of the above |

The mandatory items are kept as written. The *means* (queue, DB, algorithm, UI, ...) are not mandated and are treated below as choices.

## 2. Facts vs. estimates

Facts (properties of the problem, not of a technology):
- F1. Over HTTP, delivery cannot be exactly-once; the achievable guarantee is **at-least-once delivery + receiver-side dedupe**. So "idempotency" must give the receiver a stable identifier that survives retries and replays.
- F2. A signed payload is only verifiable if the receiver can reproduce the exact signed bytes; signing must happen over the bytes sent.
- F3. If the event is recorded and the delivery work is enqueued in two separate systems without a shared transaction, a crash between them loses or duplicates work.
- F4. Retries without jitter synchronize across many endpoints; retries without a cap or deadline never terminate (hence a dead letter needs a limit — the *value* is unspecified).

Estimates / assumptions (unverified; see register): expected volume, receiver latency profile, payload size, tenant count, and whether replay needs to be bulk. None are in the brief; they drive choice D-1 below and are validated in spikes (§5).

## 3. Core mechanism: alternatives compared

The direct reading is "call the receiver after the business action, retry in-process". It violates F3 (process crash loses retries) and is rejected. Three alternatives differ in *how durable state and scheduling are held*:

| | A. Transactional outbox + DB-polled workers | B. Broker/queue with delayed redelivery | C. Durable-workflow engine, one workflow per delivery |
|---|---|---|---|
| Principle | Delivery rows in the same DB as business data; workers lease due rows | Event published to a queue; broker holds retry timing | Engine persists timers and state machine |
| F3 (atomic with business write) | Native, one transaction | Needs outbox anyway, or dual-write risk | Needs start-workflow-in-tx or outbox |
| Audit log and replay | Same table/rows; easy queries | Audit must be a separate store; replay = republish | Engine history is the audit but is hard to query per tenant |
| Tenant fairness | Must be built (per-tenant lease limits) | Per-tenant queues/partitions; cost grows with tenants | Per-tenant task queues possible |
| New infrastructure | None beyond DB | Broker | Workflow cluster |
| Throughput ceiling | Bounded by DB polling | High | Medium-high |
| Main risk | Polling contention at scale | Dual-write, plus second store for audit | Operational weight, lock-in |

**Recommendation (provisional, D-1): A**, because it needs the least new infrastructure and gives F3 plus audit and replay in one store. The recommendation flips to B if spike S1 shows the DB cannot sustain the target polling rate, and to C only if the team already runs a workflow engine. The choice is an *interface boundary* (see §4): a `DeliveryScheduler` port keeps this reversible.

## 4. Design outline (technology-neutral)

Components: Event Recorder → Delivery Store → Scheduler/Workers → Signer → HTTP Sender → Attempt Recorder → Dead-Letter state → Replay Service → Audit/Metrics emitters.

1. **Event recording.** Event gets a stable `event_id` and, per subscribed endpoint, a `delivery_id`. Producer-side dedupe key (caller-supplied or derived — Q-3) prevents double event creation. Event + deliveries are written in one transaction (F3).
2. **Signing.** Signature over a canonical string of timestamp + exact body bytes, with a per-endpoint secret; timestamp enables replay-window checks by receivers. Algorithm, header names, secret rotation: D-3 (default proposal HMAC-SHA-256; to be confirmed, not assumed).
3. **Idempotency headers.** Every attempt for one delivery carries the same `event_id`/`delivery_id`; manual replay keeps `event_id` and records a new attempt lineage (D-6: does replay reuse or mint a delivery_id?). Receiver dedupe is documented, not enforced by us.
4. **Retry.** Attempt outcome classification (success / retryable / permanent) per HTTP status and network error (D-4). Delay = random(0, min(cap, base·2^n)) ("full jitter") as proposal; base, cap, max attempts, total deadline are parameters with unspecified values (D-5).
5. **Dead letter.** After limit, the delivery moves to terminal `dead` state with last error retained. Not deleted by retry logic. Retention: Q-2.
6. **Manual replay.** Operator/tenant action (who: Q-4) that creates a new attempt sequence for a dead or completed delivery; authorized per tenant; itself audited.
7. **Audit log.** Append-only record: event created, attempt (timestamp, status/latency, error class, never secrets), state transitions, replay requests with actor. Redaction rules for payload and response bodies: D-8.
8. **Tenant isolation.** `tenant_id` on every row and every query path; enforced centrally (D-7: DB row-level security vs. repository layer filter vs. schema-per-tenant). Per-tenant concurrency cap so one slow receiver cannot starve others. Secrets scoped per endpoint. Outbound SSRF protection is *assumed in scope as a security property of tenant isolation* (A-6; flagged since the brief does not name it).
9. **Observability.** Structured logs with tenant/event/delivery IDs; metrics (attempts, outcomes, latency, queue lag, dead-letter count, per-tenant); traces across record → attempt. Tooling (OTel vs vendor): D-9. Alert thresholds: Q-6.

## 5. Work plan

Each task: purpose → acceptance → prerequisite / branch. "Done" is judged against `03-acceptance-tests.md` IDs.

| # | Task | Serves | Acceptance | Prerequisite / branch |
|---|---|---|---|---|
| S0 | Resolve blocking decisions D-1, D-2, D-3, D-7 with stakeholder (or adopt stated defaults and mark "provisional") | All; avoids hidden facts | Register shows owner + status for each | None |
| S1 | **Spike:** DB-polling throughput with lease/`SKIP LOCKED`-style claiming at assumed load A-2 | D-1 choice | Documented measurement; decision rule: sustains ≥ target at p99 lag < target → keep A; else → B | Needs A-2 numbers (or use stated placeholder, flagged) |
| S2 | **Spike:** signature round-trip with a reference receiver in a second language; byte-exactness (F2) | Signing | Verifier in different runtime validates; tampered body/timestamp rejected | D-3 |
| S3 | Delivery data model + state machine (`pending → in_flight → succeeded / retrying → dead`, `replayed`) | Idempotency, DLQ, audit | State-transition table reviewed; illegal transitions impossible by test | S0 |
| S4 | Event recorder with atomic enqueue and producer-side dedupe | Idempotency, F3 | AT-IDEM-1..3, AT-ATOM-1 | S3, Q-3 |
| S5 | Signer module | Signed webhooks | AT-SIG-* | S2 |
| S6 | Worker: lease, send, classify, schedule retry (jittered backoff) | Retries | AT-RETRY-* ; backoff bounds proven with injected clock and RNG | S1, D-4, D-5 |
| S7 | Dead-letter transition + listing | DLQ | AT-DLQ-* | S6 |
| S8 | Replay service + authorization | Manual replay | AT-REPLAY-* | S7, Q-4 |
| S9 | Audit log writer + query | Audit | AT-AUD-* | S3 |
| S10 | Tenant isolation enforcement + per-tenant concurrency cap | Isolation | AT-TEN-* incl. noisy-neighbor test | D-7 |
| S11 | Telemetry + dashboards/alerts definition | Observability | AT-OBS-* | D-9, Q-6 |
| S12 | Acceptance suite assembled against a fake receiver, in CI | Proof | All AT-* pass; failure injection deterministic | S4–S11 |

Interface to the user's unspecified items (queue, DB, cloud, HTTP framework, UI): none are required to start S0–S3; they stay behind ports (`DeliveryStore`, `Scheduler`, `Clock`, `Rng`, `HttpClient`). **UI is unspecified**: replay and dead-letter inspection are planned as API operations; any UI is deferred (Q-5).

## 6. Self-attack on this plan

| Attack | Weakness | Fix in plan |
|---|---|---|
| "At-least-once" contradicts a reader's idea of "idempotency" | Brief word is ambiguous | F1 stated; Q-3 asks which sense; tests cover both producer dedupe and stable receiver ID |
| Choosing A by default is a hidden fact | Recommendation could be treated as settled | Marked provisional; flip rule tied to S1 measurement |
| Placeholder load numbers are invented | A-2 has no source | Labeled as assumption; S1 outcome only valid for those numbers; re-run if they change |
| Replay could re-trigger side effects at the receiver | Receiver may not dedupe | Replay keeps `event_id`; documented in receiver guidance; Q-4 on confirm step is open |
| Per-tenant isolation tested only on reads | Writes, queues, logs, metrics can leak | AT-TEN covers store, worker scheduling, logs, metrics labels, replay API |
| Jitter makes tests flaky | Randomness | Injected RNG and clock; bounds asserted, not values |
| Secrets in audit/logs | Leakage | D-8 redaction + AT-AUD-4 scans logs for secret material |
| SSRF via tenant-supplied URLs | Not in brief | Listed as A-6 only; if rejected by stakeholder, remove AT-TEN-6 — not silently added to scope |
| Scope creep (endpoint mgmt, UI, billing) | Brief silent | Explicitly out of scope: see register A-1 |

## 7. Out of scope
Implementation; choice of concrete vendor; endpoint-management UX; event schema design; receiver-side SDKs; billing/quotas.


<<FILE planning/02-decisions-assumptions-questions.md>>
# Decisions, Assumptions, Open Questions

Status: `open` = no answer; `proposed` = default offered, awaiting confirmation (not a fact); `blocking` = needed before the listed task. The brief chooses none of these.

## Decisions (D)
| ID | Topic | Options | Proposal (provisional) | Rationale / flip condition | Blocks |
|---|---|---|---|---|---|
| D-1 | Core mechanism / queue | A outbox+DB polling; B broker; C workflow engine | A | Least infra, atomic with business write; flip per spike S1 | S1, S3 |
| D-2 | Database & cloud | Any relational DB; any provider | Open; must support transactions and row leasing | Needed for D-1=A; cloud affects secrets/KMS | S3 |
| D-3 | Signature algorithm & format | HMAC-SHA-256 shared secret; asymmetric (Ed25519); header layout; secret rotation overlap | HMAC-SHA-256 over `timestamp.body`, per-endpoint secret, dual-secret rotation window | Simple for receivers; asymmetric if receivers must not hold shared secrets | S2, S5 |
| D-4 | Retry classification | Which statuses/errors are retryable (e.g. 5xx, 429, timeouts) vs. permanent (e.g. most 4xx); redirect handling; honor `Retry-After` | Retry 5xx/429/network/timeouts; others permanent | Must be documented to receivers | S6 |
| D-5 | Retry parameters | base, cap, max attempts, total deadline, per-attempt timeout; jitter type | Formula only (full jitter); **numeric values unset** | Brief names no limit; set as config, not code | S6 |
| D-6 | Replay identity | Replay reuses delivery_id vs. new delivery_id linked to original | Keep `event_id`, new linked delivery_id | Receiver dedupe by event_id vs. delivery_id depends on Q-3 | S8 |
| D-7 | Tenant enforcement layer | DB row-level security; repository-layer filter; schema/DB per tenant | Open; at minimum central, not per-call-site | Per-tenant DB raises isolation but cost | S10 |
| D-8 | Audit content & redaction | Store payload? response bodies? truncation; secrets never | Metadata always; bodies truncated/optional | Privacy vs. debuggability | S9 |
| D-9 | Observability stack | OpenTelemetry vs. vendor; metric cardinality of tenant label | OpenTelemetry-compatible, tenant label bounded | Cardinality risk with many tenants | S11 |
| D-10 | HTTP framework / TS runtime / test tooling | Any | Open; hidden behind ports | No design impact | — |

## Assumptions (A) — unverified, change only by explicit decision
- A-1. Endpoint registration (tenant URL + secret) already exists or is out of scope; this design consumes it.
- A-2. Load is unknown. Spike S1 uses a **placeholder** (to be stated in the spike report), not a requirement.
- A-3. Receivers are third-party HTTPS endpoints that may be slow, down, or malicious.
- A-4. At-least-once delivery is acceptable (F1).
- A-5. Event ordering across events is **not** guaranteed unless stakeholders say otherwise (see Q-7).
- A-6. Protecting outbound calls from SSRF counts as part of tenant isolation/safety. Remove if stakeholders disagree.
- A-7. Replay and dead-letter inspection are API-level operations.

## Open questions (Q)
| ID | Question | Why it matters | Default if unanswered |
|---|---|---|---|
| Q-1 | Retry limit and total retry window? | Defines dead-letter entry | Configurable; no number committed |
| Q-2 | Retention for audit log, dead letters, payloads? | Storage, privacy | Configurable; no number committed |
| Q-3 | "Idempotency": producer-side (dedupe event creation), receiver-side (stable ID), or both? | Scope of S4 | Both, as in plan |
| Q-4 | Who may replay: tenant users, operators, or both? Single or bulk? Confirmation needed? | AuthZ model | API for tenant-scoped authorized caller; single + filtered bulk are undecided |
| Q-5 | Any user interface needed? | Scope | None; API only |
| Q-6 | Alert thresholds / SLOs (delivery latency, success rate)? | Observability acceptance | Dashboards without paging thresholds |
| Q-7 | Is per-endpoint ordering required? | Concurrency design | Not required (A-5) |
| Q-8 | Can a tenant have multiple endpoints per event; fan-out limits? | Data model | Multiple allowed |


<<FILE planning/03-acceptance-tests.md>>
# Acceptance Tests

Environment: fake receiver (scriptable status, delay, drops), injected clock and RNG, ≥2 tenants. All tests technology-neutral; they assert behavior, not a chosen queue/DB. Parameters (N attempts, base, cap) are read from config (D-5).

## Signing
- AT-SIG-1 A delivered request carries a signature a reference verifier (separate runtime) accepts.
- AT-SIG-2 Altering one body byte, the timestamp, or using another endpoint's secret fails verification.
- AT-SIG-3 Signed bytes equal the sent bytes (no re-serialization).
- AT-SIG-4 During rotation, both old and new secrets verify per D-3 window; after it, old fails.
## Idempotency
- AT-IDEM-1 Same producer dedupe key submitted twice yields one event, one delivery per endpoint (if Q-3 includes producer side).
- AT-IDEM-2 All attempts of one delivery carry identical event_id/delivery_id.
- AT-IDEM-3 Concurrent workers never send the same attempt twice at once (lease).
- AT-ATOM-1 Crash between business write and enqueue (fault injection) leaves either both or neither.
## Retry
- AT-RETRY-1 Receiver fails then succeeds: delivery ends `succeeded`, attempts recorded.
- AT-RETRY-2 Each delay lies within [0, min(cap, base·2^n)] for 1000 seeded runs; delays are not all equal (jitter present).
- AT-RETRY-3 Permanent-class response (D-4) does not retry.
- AT-RETRY-4 Worker crash mid-attempt: delivery is retried after lease expiry; not lost.
- AT-RETRY-5 Timeout counts as failed attempt.
## Dead letter
- AT-DLQ-1 After limit (D-5) delivery becomes `dead`, no further automatic attempts.
- AT-DLQ-2 Dead item keeps last error and attempt history; listable per tenant.
## Manual replay
- AT-REPLAY-1 Replay of a dead delivery after the receiver recovers succeeds; original history is preserved.
- AT-REPLAY-2 Replay keeps event_id and follows D-6 for delivery_id.
- AT-REPLAY-3 Unauthorized caller or another tenant's caller is rejected; no existence leak.
- AT-REPLAY-4 Replay writes an audit entry with actor and reason.
- AT-REPLAY-5 Replay of an in-flight delivery is rejected or deduplicated (no double concurrent send).
## Audit log
- AT-AUD-1 Every state transition and attempt has an entry with timestamp, tenant, ids, outcome.
- AT-AUD-2 Entries are append-only; update/delete through the service API is impossible.
- AT-AUD-3 Query by delivery reconstructs the full timeline.
- AT-AUD-4 Secrets and signature keys never appear in audit entries or logs (scan).
## Tenant isolation
- AT-TEN-1 Tenant B cannot read, list, or replay tenant A's events/deliveries/audit (every API).
- AT-TEN-2 Tenant A's endpoint secret is never used for tenant B's delivery.
- AT-TEN-3 Noisy neighbor: tenant A endpoint hangs/fails at volume; tenant B's p95 delivery lag stays within a stated bound.
- AT-TEN-4 Logs, metrics labels, and traces contain no other tenant's data.
- AT-TEN-5 Missing tenant context fails closed.
- AT-TEN-6 (only if A-6 accepted) Delivery to private/loopback/metadata addresses is blocked.
## Observability
- AT-OBS-1 Metrics exist for attempts by outcome, latency, backlog/lag, dead count, per tenant.
- AT-OBS-2 One delivery is traceable by id across record → attempts → dead/replay in logs.
- AT-OBS-3 Induced failure (receiver down) is visible in metrics within a stated interval.
## Traceability
Each test maps to a brief capability above; the suite is complete only when every capability has ≥1 passing test and every D/A/Q item referenced by a test is resolved or marked provisional in the report.
