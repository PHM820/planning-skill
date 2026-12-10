<<FINAL MESSAGE>>
**Status:** READY. It's a planning artifact only, and no code was written.

**Mode:** deep. I did not run independent subagent exploration or a red-team review. The brief is fixed, there is no code, and this is a controlled comparison. The only review was my own attack on the plan, and `RECORD.md` says so.

**Purpose:** Design webhook delivery that covers all nine items in the brief: signing, idempotency, retries, dead-letter, replay, audit log, tenant isolation, observability and acceptance tests. Every technology choice the brief leaves open is exposed as a decision, assumption or open question.

**Changes from the direct plan** (a broker pipeline with retry and dead-letter queues):
1. **State in the database:** Delivery state lives in the database through a transactional outbox, not in broker queues. This closes the gap where a state change and its queue write can disagree. It also keeps audit, replay and tenant filtering queryable in one place. A broker, if used, is only a wake-up hint.
2. **Stack-neutral ports:** The design sits behind narrow interfaces and a decision gate instead of picking a queue or database. This follows from the brief's rule to expose such choices.
3. **Idempotency split into three layers:** Intake, fan-out and receiver-facing id, plus fencing so a stale worker can't overwrite newer state. The guarantee is at-least-once, not exactly-once.

**Decisions still open:** The plan lists D-1 to D-14. Each has a recommended default. They cover the database, queue, HTTP framework, signature algorithm (default HMAC-SHA256), retry limit (placeholder numbers), retention, whether a replay keeps the original id, who may replay, and secret rotation. They also cover SSRF policy (not in the brief, so raised as an open question), tenant isolation mechanism, and observability tooling.

**Largest risk:** Crash and concurrency correctness of claim, lease and fencing, plus the outbox write. T-03 is a cheap spike on exactly that, before the rest is built.

**Next action:** The technical owner runs T-01, confirming or overriding D-1 to D-14. Only T-01 and T-02 should start until then. The plan has 11 tasks, T-01 to T-11, and 34 acceptance tests, AT-01 to AT-34.

**Files** (both in `docs/phm-planning/2026-12-10-reliable-webhook-delivery/`):
- `PLAN.md`
- `RECORD.md`

<<FILE docs/phm-planning/2026-12-10-reliable-webhook-delivery/PLAN.md>>
# Reliable webhook delivery for a TypeScript SaaS API

Status: READY (a planning artifact only; nothing is implemented. Every unspecified technology choice is an open decision with a recommended default, see §2.3)
Depth: deep
Purpose: Design webhook delivery that tenants can trust: signed, deduplicable, retried with backoff and jitter, dead-lettered, replayable by hand, fully audited, tenant-isolated, observable, and verified by acceptance tests.
Next action: Technical owner confirms or overrides decisions D-1..D-8 (T-01). Until then, only T-01 and T-02 may start.
Open decisions: D-1..D-14 (§2.3). Each has a recommended default, so work is not blocked except by the commit gates marked in §5.
Last review: 2026-12-10, self-attack only (no independent review was run). Unresolved blockers: 0. Unresolved open questions: see §2.3.
Updated: 2026-12-10 first version

Companion file: `RECORD.md` holds the original request, the alternative comparison, and the self-attack log.

## 1. Why

- **Background and problem.** A TypeScript SaaS API needs to push events to tenant-owned HTTP endpoints. Receivers can be slow, down, or wrong, and the sender's own processes can crash mid-delivery. Without a designed delivery layer, events are lost or duplicated, tenants cannot check authenticity, operators cannot explain what happened, and one tenant's failures can hurt another's. [inference from the brief]
- **Top-level purpose.** A written, stack-neutral design plus acceptance tests that let a team build webhook delivery with known guarantees, and that expose every choice the brief leaves open.
- **What changes on success.**
  - Every accepted event is delivered at least once to each target endpoint, or it ends up visibly dead-lettered and replayable.
  - Any delivery's history can be reconstructed from the audit log.
  - No tenant can see or affect another tenant's data or delivery capacity.
- **Success evidence.** (Proxy metrics are marked as proxies.)
  - Acceptance tests AT-01..AT-34 (§4.9) all pass against the implementation, including crash-injection and cross-tenant tests. This is the real evidence.
  - Every unspecified choice in the brief appears in §2.3 with a status of decided, assumed, or open. This is the evidence for the planning comparison itself.
  - Proxy: the share of attempts with a complete audit row. Target is 100% in tests. It is only a proxy because completeness does not show that the rows are useful.

## 2. What must be kept, and what may change

### 2.1 Protected requirements (taken only from the brief)

| ID | Requirement | Source |
|---|---|---|
| R-1 | Webhooks are signed so a receiver can verify authenticity. | brief |
| R-2 | Idempotency: duplicate submissions and redeliveries must be safe and detectable. | brief |
| R-3 | Retries with exponential backoff and jitter. | brief |
| R-4 | Dead-letter handling for deliveries that exhaust retries. | brief |
| R-5 | Manual replay. | brief |
| R-6 | A delivery audit log. | brief |
| R-7 | Tenant isolation. | brief |
| R-8 | Observability. | brief |
| R-9 | Acceptance tests. | brief |
| R-10 | Each unspecified choice (queue, database, cloud provider, HTTP framework, signature algorithm, retry limit, retention period, user interface) is exposed as a decision, assumption, or open question. | brief |
| R-11 | The system is a TypeScript SaaS API. Planning artifacts only, with no implementation of the webhook service. | brief |

I added no product requirements. Items such as endpoint-management UI, per-tenant rate plans, payload schemas, and secret-rotation UX do not appear above. Where the design touches them, they are marked as open questions, not requirements.

### 2.2 Goals (adjustable)

| ID | Goal | Serves |
|---|---|---|
| G-1 | Delivery semantics are defined precisely: at-least-once, with the guarantees and non-guarantees stated. | R-2, R-3, R-4 |
| G-2 | The design is stack-neutral behind narrow ports (store, scheduler, secret provider, clock, HTTP client), so D-1..D-4 can change without redesign. | R-10 |
| G-3 | The riskiest mechanism, atomic claim, lease and state transition under crash and concurrency, is proven cheaply before the rest is built. | R-2, R-3 |
| G-4 | Acceptance tests exist as an executable specification before the implementation. | R-9 |

- **In scope.** Event intake into delivery, signing, dispatch, retry, dead-letter, replay, audit, isolation, observability, tests.
- **Out of scope** (not required by the brief):
  - Tenant-facing UI.
  - Endpoint-registration UX.
  - Event catalog or schema design.
  - Billing and rate plans.
  - Receiver-side SDKs. Only the signature verification contract and test vectors are specified.
- **What an implementer may change on their own.** Table and field names, internal module layout, the numeric placeholder values in §4.4 (as configuration, with the change recorded), and test tooling.
- **Key assumptions.** Each has a way to check it.

| ID | Assumption | How to check |
|---|---|---|
| A-1 | A transactional relational store exists or is acceptable. [hypothesis] | T-01: inventory the current stack. |
| A-2 | Event producers live in the same service or database, so an outbox write can share the business transaction. [hypothesis] | T-01. If producers are separate services, intake becomes an authenticated API with idempotency keys, and the outbox is local to the webhook service (D-3). |
| A-3 | Receivers are arbitrary tenant-owned HTTPS endpoints that must tolerate duplicates. [inference: "idempotency" and "retries" imply at-least-once] | State it in the receiver contract (T-05). |
| A-4 | Event payload size is modest (not megabytes). [unverified] | T-01. It affects store choice and audit snapshots. |

### 2.3 Decisions, assumptions, open questions

The brief deliberately leaves these unspecified. The status column separates what is decided from what is assumed and what is still open. **Every default is a recommendation, not a fact.** "Gate" names the task that must not commit before the item is resolved.

| ID | Choice | Status | Recommended default (and why) | Alternatives | Gate |
|---|---|---|---|---|---|
| D-1 | Database / state store | Open | Use the relational store the SaaS already runs, if transactional. It gives atomic outbox writes and a single source of truth. [inference] | Document store with transactions; a dedicated delivery DB | T-03 |
| D-2 | Queue / scheduling mechanism | Open | The delivery table doubles as the queue: a polling worker claims rows with a lease (`next_attempt_at <= now`). It adds no new infrastructure, and delayed retries are natural. [inference] | Broker with delay queues (SQS, RabbitMQ, Redis streams); durable workflow engine (Temporal, Step Functions) | T-03 |
| D-3 | Intake path | Assumed (A-2) | The outbox row is written in the same transaction as the business change. | Authenticated intake API with idempotency key | T-04 |
| D-4 | Cloud provider / runtime | Open | None needed. Keep the design provider-neutral. Containers plus the existing deployment. | Any | none |
| D-5 | HTTP framework (intake/replay API and worker HTTP client) | Open | Use whatever the SaaS API already uses. The worker's outbound client sits behind a port. | Fastify, Express, NestJS | T-06 |
| D-6 | Signature algorithm and scheme | Assumed | HMAC-SHA256 over `id.timestamp.body` with a per-endpoint symmetric secret (Standard Webhooks style). It is widely implemented and simple for receivers. [inference] | Ed25519 asymmetric signatures (no shared secret, receiver cannot forge; costs verification complexity and key distribution) | T-05 |
| D-7 | Retry limit and schedule | Open (numbers are placeholders) | See §4.4. Placeholders are marked [hypothesis] and live in configuration. | Any | T-06 |
| D-8 | Retention periods (events, attempts, audit, dead-letters) | Open | Provisional rule: nothing is purged while a delivery is non-terminal or dead-letter and replayable. Numbers are for the product owner. | Per-tenant retention; archive tier | T-08 |
| D-9 | Replay identity semantics: does a replay keep the original `webhook-id`? | Open | Keep the original event id, so receiver dedupe still works. Add a `webhook-replay: true` style marker header. The receiver contract says whether replays are meant to be processed again. | New id per replay (breaks receiver dedupe) | T-07 |
| D-10 | Who may trigger replay, and through what interface (user interface is unspecified) | Open | An authenticated, tenant-scoped API operation. An internal operator path exists only if tenant-scoped replay alone proves insufficient. A UI is out of scope. | CLI; admin UI; both | T-07 |
| D-11 | Secret storage, rotation, and multiple active secrets | Open | Secrets are referenced through a secret-provider port, never stored in logs or audit rows. Support at least two active secrets per endpoint at signing time, so rotation is possible. Whether rotation is a product feature is not decided here. | Single secret, rotation by endpoint recreation | T-05 |
| D-12 | Outbound target policy (SSRF protection, allowed schemes, redirects, private address ranges) | Open question. The brief does not mention it, but tenant-supplied URLs make it a security concern. | Deny private and link-local ranges, require HTTPS, do not follow redirects. Labelled a recommendation only. Scope belongs to the product owner. | Allowlist per tenant | T-06 |
| D-13 | Tenant isolation mechanism in storage | Open | Application-level scoping through a mandatory tenant-bound repository, plus database row-level security if D-1 supports it (defence in depth). | Schema- or database-per-tenant (stronger, costlier) | T-04 |
| D-14 | Observability stack and alert thresholds | Open | OpenTelemetry for metrics, traces, and logs, with backend-agnostic export. Alert thresholds are not set until baselines exist. | Vendor-specific agent | T-10 |

## 3. Chosen plan

- **Chosen approach.** A **transactional outbox plus a lease-based delivery worker over a durable state store**, written against ports so the store and scheduler can be swapped (G-2). Delivery is **at-least-once with stable identifiers**. The design does not claim exactly-once.
  - The database is the source of truth for every delivery's state.
  - Any broker is an optional wake-up or scheduling hint and never holds truth (D-2).
  - Every state transition is a compare-and-set guarded by a fencing counter, so a slow or zombie worker cannot corrupt state.
- **Direct plan** (the request taken at face value). A queue-based pipeline: publish to a broker, a consumer posts with an HMAC, a retry queue with delay and jitter, a dead-letter queue, a replay endpoint, and a log table.
- **Changes from the direct plan.**
  1. **State lives in the database, not in broker queues.** Broker retry and dead-letter queues split truth across systems. They make audit, replay, and tenant filtering hard, and they cannot answer "what is the state of delivery X?". The dual-write gap (state change versus enqueue) is the most likely source of lost events, so the outbox closes it. The broker, if used, becomes a wake-up hint.
  2. **A stack-neutral port design with a decision gate**, instead of picking a queue or database. This follows from R-10: the brief forbids hiding such choices.
  3. **Idempotency is split into three layers** (§4.2) instead of one "idempotency key" notion, because the brief's single word covers three different failure modes.
- **What would change this choice.**
  - A (D-1) shows no transactional store is available: move state into a workflow engine (alternative C in `RECORD.md`).
  - A (A-4) shows large payloads: store payloads in object storage and keep references in the database.
  - T-03 shows the polling claim cannot meet throughput on the chosen store: add a broker as a wake-up and scheduling layer, keeping the database as truth.
  - Product owner decides to avoid owning this subsystem: evaluate buying a managed webhook service (alternative D). Tenant-isolation, audit, and replay-control requirements must then be checked against the vendor.

## 4. Detailed design

### 4.1 Entities and state machine

Entities (names are illustrative). Every row has `tenant_id`.

| Entity | Key fields |
|---|---|
| `endpoint` | tenant_id, url, secret refs (D-11), enabled flag |
| `event` | tenant_id, event_id, `idempotency_key` (unique per tenant), payload snapshot, type, created_at |
| `delivery` | one per (event, endpoint); state, attempt_count, `next_attempt_at`, lease owner, `lease_until`, fencing counter, `origin` (auto or replay), `replay_of` |
| `audit_log` | append-only (§4.6) |

Delivery states: `pending` → `in_flight` → `succeeded` | `retry_scheduled` → `in_flight` ... → `dead`.

- `succeeded` and `dead` are terminal for that delivery.
- Replay never reopens a terminal delivery. It creates a **new** delivery linked by `replay_of`, so history stays immutable.
- A claim moves a delivery to `in_flight` with `lease_until`. If the lease expires, another worker reclaims it. An expired lease is treated as a failed attempt for counting and audit, with a distinct error class.

### 4.2 Idempotency (three layers)

1. **Intake.** The same `(tenant_id, idempotency_key)` yields one event. A duplicate submission returns the existing event and creates nothing new.
2. **Fan-out.** The unique constraint on (event, endpoint) yields one delivery per target. A retried fan-out job cannot duplicate deliveries.
3. **Receiver-facing.** The webhook identifier (`webhook-id`) is the event id and is **stable across attempts**. A receiver can dedupe on it. A replay's identity is decision D-9.
4. **Worker-side fencing.** State updates are compare-and-set on the fencing counter. A worker whose lease expired may still complete its HTTP call, but its state write is rejected and its attempt is recorded as superseded.

**Stated guarantee.** At-least-once. A duplicate delivery is possible, for example when a worker crashes after the receiver returned 2xx and before the state write. The design does not claim to prevent this. It makes duplicates detectable through the stable id (A-3).

### 4.3 Signing (D-6 and D-11 settle the details)

- Headers: `webhook-id`, `webhook-timestamp`, `webhook-signature` (names are a decision for T-05).
- Signed content: `id`, `timestamp`, and the **exact raw body bytes** that are sent. Serialization happens once and the bytes are stored or reproduced deterministically.
- The timestamp is generated **per attempt**, so a receiver can apply a replay-protection tolerance window. The signature is therefore recomputed per attempt.
- Receivers verify using constant-time comparison. The receiver contract and **published test vectors** are deliverables of T-05.
- Secrets never appear in logs, traces, or audit rows. Only a secret identifier or version is recorded.

### 4.4 Retry policy (D-7: numbers are placeholders)

- Delay before retry *n* (n starting at 1): `random(0, min(cap, base × 2^(n-1)))` (full jitter), drawn from an injectable random source so tests are deterministic.
- Placeholder parameters, all configuration, none a requirement: base 10 s, cap 1 h, max attempts 8, request timeout 10 s. [hypothesis; the brief gives no retry limit]
- Classification (decision to confirm in T-06):
  - 2xx is success.
  - Network error, timeout, 408, 429, and 5xx are retryable. A `Retry-After` header on 429 or 503 may raise the delay up to the cap (recommended, not required).
  - Other 4xx (including 3xx if redirects are off) are non-retryable by default and go straight to `dead` with the class recorded. This is a decision, not a fact: some receivers return 4xx for transient states.
- When attempts are exhausted the delivery becomes `dead`.

### 4.5 Dead-letter and manual replay

- A `dead` delivery keeps its payload snapshot, the last error class, attempt history, and a reason. Dead deliveries are queryable per tenant and counted in a metric.
- **Replay** is an operation taking (tenant, delivery or event id, optional endpoint), authorised per D-10. It:
  1. validates tenant ownership;
  2. creates a new delivery with `origin = replay`, `replay_of` set, and a fresh retry budget;
  3. writes an audit entry with the actor, reason, and the source delivery;
  4. sends the **stored payload snapshot** (not a re-rendered event), so the receiver sees what the original would have carried. Re-rendering is an open alternative.
- Replay requests are themselves idempotent. The same replay request id does not create two deliveries.
- Replaying a delivery that succeeded is allowed only if D-10 confirms it. The default is yes, for the same tenant, with an audit entry.
- Replay of an event whose payload has been purged by retention (D-8) fails with a clear, audited error.

### 4.6 Delivery audit log

- Append-only: the application role has insert and select only. This is not tamper-proof against database administrators, and stronger tamper evidence is out of scope unless the owner asks for it.
- Entries: every attempt (start, end, endpoint, attempt number, signing-secret version, HTTP status or error class, latency, truncated response snippet, worker id, lease or fencing value) and every state transition and manual action (actor, tenant, reason, source and target ids).
- Response bodies are truncated and treated as untrusted receiver data. Whether they are stored at all is a privacy decision (D-8 and §2.3 gap): default is a short truncated snippet with a configurable cap.
- Read access is tenant-scoped (§4.7).

### 4.7 Tenant isolation

- **Data.** Every table carries `tenant_id`. All access passes through a tenant-bound repository with no unscoped query path (D-13). Row-level security is a second layer where available. Replay, audit reads, and dead-letter listings take the tenant from the authenticated context, never from request parameters.
- **Secrets.** Per-endpoint secrets, referenced through the secret provider, are never shared between tenants.
- **Capacity (fairness).** One tenant's slow or failing receiver must not starve others. Per-tenant and per-endpoint concurrency limits apply at claim time, and the claim query is fair across tenants (for example round-robin or oldest-first per tenant). A repeatedly failing endpoint backs off through its own retry schedule only.
- **Observability.** Logs and traces carry the tenant id. Tenant-facing views never expose other tenants' data. Metric labels use tenant ids only where cardinality is safe (D-14), otherwise aggregate by tenant tier or sample.
- **Tests.** Cross-tenant access attempts (read, replay, audit) must fail in every operation, and a noisy-tenant test must show bounded impact on others (AT-27..AT-30).

### 4.8 Observability

- **Metrics:** attempts by outcome class, delivery latency, end-to-end event-to-first-attempt delay, `next_attempt_at` lag (oldest due delivery age), retry depth distribution, dead-letter count and age, replay count, lease expirations, claim contention, signing failures.
- **Logs:** structured, one line per attempt and transition, with correlation ids (`event_id`, `delivery_id`, `attempt`), no secrets, no raw payloads by default.
- **Traces:** one trace per attempt linked to the originating request where possible.
- **Alerting:** thresholds are an open decision (D-14). The plan specifies which signals must exist, not their limits.
- **Health:** a stalled-worker signal (oldest due delivery age rising while workers are alive).

### 4.9 Acceptance tests (the executable specification, G-4)

Tests run against a controllable receiver stub, an injectable clock, and an injectable random source. "Fault injection" means killing the worker or the store connection at a named step.

| ID | Area | Given / When / Then |
|---|---|---|
| AT-01 | Signing | A delivery's signature verifies with the published reference verifier and the endpoint secret over the raw body bytes. |
| AT-02 | Signing | A modified body, id, or timestamp fails verification. |
| AT-03 | Signing | The published test vectors pass in an independent verifier written separately from the signer. |
| AT-04 | Signing | The timestamp differs between attempts and each attempt's signature is valid for its own timestamp. |
| AT-05 | Signing | The secret value never appears in logs, traces, or audit rows (scan test). |
| AT-06 | Idempotency | Two intake calls with the same tenant and idempotency key produce one event and one delivery per endpoint. |
| AT-07 | Idempotency | The same idempotency key under two different tenants produces two independent events. |
| AT-08 | Idempotency | `webhook-id` is identical across all attempts of one delivery. |
| AT-09 | Idempotency | Fault injection: worker killed after receiver 2xx and before the state write. The event is delivered again, with the same `webhook-id`, and the attempt is audited. This is the documented at-least-once behaviour. |
| AT-10 | Idempotency | Two workers race on the same due delivery: exactly one claims it. |
| AT-11 | Idempotency | A worker whose lease expired finishes late: its state write is rejected and the attempt is recorded as superseded. |
| AT-12 | Retry | After a failure, the next attempt's scheduled time lies within `[0, min(cap, base·2^(n-1))]` for each n (deterministic random source, boundary values 0 and 1 included). |
| AT-13 | Retry | Over many seeded runs, delays are not all equal (jitter exists) and never exceed the cap. |
| AT-14 | Retry | 5xx, timeout, connection reset, 408, and 429 are retried. |
| AT-15 | Retry | A non-retryable status follows the configured classification and goes to `dead` with its class recorded. |
| AT-16 | Retry | With a receiver recovering on attempt k, delivery succeeds on k, no further attempts occur, and the state is `succeeded`. |
| AT-17 | Retry | A worker restart during the backoff wait does not lose or shorten the scheduled retry. |
| AT-18 | Dead-letter | After the configured maximum attempts, the delivery is `dead`, keeps its payload and attempt history, and increments the dead-letter metric. |
| AT-19 | Dead-letter | A dead delivery is never retried automatically. |
| AT-20 | Replay | Replaying a dead delivery creates a new linked delivery with a fresh retry budget, the original stays `dead`, and success is audited. |
| AT-21 | Replay | The same replay request submitted twice creates one delivery. |
| AT-22 | Replay | Replay sends the stored snapshot and follows the D-9 identity rule. |
| AT-23 | Replay | Replay of a purged payload fails with a clear audited error. |
| AT-24 | Audit | Every attempt has exactly one audit row with status, latency, error class, and secret version, for success, failure, timeout, and superseded cases. |
| AT-25 | Audit | Every manual action records the actor and reason. The application role cannot update or delete audit rows. |
| AT-26 | Audit | A full delivery history can be reconstructed from audit rows alone, in order. |
| AT-27 | Isolation | Tenant A cannot read, replay, or list tenant B's events, deliveries, dead letters, or audit rows (by id guessing and by filter manipulation). |
| AT-28 | Isolation | Tenant A's endpoint secret is never used to sign tenant B's delivery. |
| AT-29 | Isolation | Noisy tenant: with tenant A's receiver hanging, tenant B's delivery latency stays within the agreed bound. |
| AT-30 | Isolation | Logs and traces for a tenant-scoped operation contain only that tenant's identifiers. |
| AT-31 | Observability | The documented metrics are emitted for success, retry, dead-letter, and replay paths, with correct labels. |
| AT-32 | Observability | The oldest-due-delivery lag metric rises when workers are stopped and falls when they resume. |
| AT-33 | Observability | One attempt can be followed from log line to trace to audit row through correlation ids. |
| AT-34 | Intake atomicity | Fault injection between the business change and the outbox write: either both persist or neither does. |

The pass bar for the implementation is that all of these pass. Thresholds inside AT-29 are set in T-02 after a baseline exists.

## 5. Execution plan

Nothing here is executed yet. Implementation and deployment need explicit user approval.

### T-01 Resolve gating decisions
- Serves: G-2 / R-10
- Why: D-1, D-2, D-3 decide everything downstream; deferring them is the largest rework risk.
- Owner: technical owner, with the planner presenting §2.3.
- Prerequisites: none.
- Do: inventory the current stack (database, queue, framework, deployment, payload sizes). Confirm A-1..A-4. For each of D-1..D-14, mark the default accepted or overridden.
- Output: a short decision log appended to `RECORD.md`.
- Pass: no gate-marked decision in §2.3 remains "Open" for tasks about to start.
- Branches:
  - A-1 false (no transactional store) → replan around alternative C.
  - A-2 false (separate producers) → D-3 becomes an authenticated intake API.
  - Existing queue already mandated → keep the database as truth and use the queue as a wake-up hint only.

### T-02 Make the acceptance tests executable
- Serves: G-4 / R-9
- Why: tests first fix what "reliable" means before code exists.
- Owner: implementer; the technical owner reviews.
- Prerequisites: T-01 for the test tooling choice.
- Do: build the receiver stub, injectable clock and random source, fault-injection hooks, and test skeletons for AT-01..AT-34, initially failing. Set AT-29 thresholds from a baseline.
- Output: failing test suite plus a harness README.
- Pass: every AT has a runnable skeleton and an unambiguous pass condition, and every R-1..R-9 maps to at least one AT.

### T-03 Spike: claim, lease, fencing, and atomic outbox (cheapest check of the largest risk)
- Serves: G-3 / R-2, R-3
- Why: a double claim, a lost lease, or a dual-write gap would break every guarantee. This is the most probable failure and the costliest one to find late. [inference]
- Owner: implementer.
- Prerequisites: T-01 (D-1, D-2).
- Do: on the chosen store, implement only the claim, lease expiry, fenced update, and the outbox transaction. Run AT-10, AT-11, AT-17, AT-34 and a concurrency stress test with worker kills.
- Output: spike code (disposable) and measured throughput and contention figures.
- Pass: AT-10, AT-11, AT-17, AT-34 pass repeatedly under stress; zero double claims in the stress run; the measured claim rate meets the target agreed in T-01.
- Branches: pass → continue. Fail on contention or throughput → add a broker as wake-up hint, or partition by tenant. Fail on correctness → replan the store (D-1) before anything else.

### T-04 Data model and tenant-bound repository
- Serves: G-1 / R-6, R-7
- Prerequisites: T-03, D-13.
- Do: schema, state machine, tenant-bound repository, append-only audit permissions.
- Pass: AT-06, AT-07, AT-25 (permissions part), AT-27 (storage level) pass.

### T-05 Signing module and receiver contract
- Serves: G-1 / R-1
- Prerequisites: D-6, D-11.
- Do: signer behind a port, secret-provider port, header names, receiver contract (at-least-once, dedupe on `webhook-id`, timestamp tolerance), published test vectors, independent reference verifier.
- Pass: AT-01..AT-05 pass.

### T-06 Delivery worker and retry policy
- Serves: G-1 / R-2, R-3, R-4
- Prerequisites: T-03, T-04, T-05, D-5, D-7, D-12.
- Do: dispatch, response classification, backoff with jitter, dead-letter transition, fair claim across tenants, outbound target policy.
- Pass: AT-08, AT-09, AT-12..AT-19, AT-28, AT-29 pass.

### T-07 Replay
- Serves: G-1 / R-5
- Prerequisites: T-06, D-9, D-10.
- Do: replay operation, request idempotency, authorization, audit.
- Pass: AT-20..AT-23 pass.

### T-08 Audit log completeness and retention
- Serves: G-1 / R-6
- Prerequisites: T-06, D-8.
- Do: complete audit rows for all paths, reconstruction query, retention job honouring "never purge replayable dead letters" until D-8 says otherwise.
- Pass: AT-24..AT-26 pass.

### T-09 Isolation hardening
- Serves: G-1 / R-7
- Prerequisites: T-06, T-07, T-08.
- Do: cross-tenant test sweep over every read and write path, log and trace scoping.
- Pass: AT-27..AT-30 pass.

### T-10 Observability
- Serves: G-1 / R-8
- Prerequisites: T-06, D-14.
- Do: metrics, structured logs, traces, lag signal, dashboards; alert thresholds proposed from measured baselines.
- Pass: AT-31..AT-33 pass.

### T-11 Full acceptance run and failure drills
- Serves: G-4 / R-9
- Prerequisites: T-04..T-10.
- Do: run all AT-01..AT-34, then a chaos drill (worker kills, store failover, receiver outages).
- Pass: all pass; every defect found is either fixed or recorded as an accepted risk by the owner.

**Re-plan conditions.**
- T-03 fails (store cannot meet claim correctness or throughput).
- D-1 or D-2 is overridden after T-04 starts.
- The product owner adds requirements the brief did not contain (for example tenant-facing UI or rate plans). Use `revise`.

**Estimated cost, permissions, user time.** Not estimated: the brief gives no team size, volume, or stack, and I will not invent numbers. User time is the T-01 decision review. Implementation, deployment, and any paid service need your approval first.

## 6. Handover

- **Next action:** technical owner runs T-01.
- **Unverified assumptions:** A-1..A-4, plus the §4.4 placeholder numbers.
- **How to verify:** T-01 inventory, T-03 spike, T-11 full run.
- **Permission boundary:** implementation, deployment, and paid services only after your approval.
- **If new facts appear:** `/phm-planning revise docs/phm-planning/2026-12-10-reliable-webhook-delivery <content>`

## 7. Decision record (short; details in `RECORD.md`)

- **Original request:** `brief.md`, "Reliable webhook delivery" (case `reliable-webhook-delivery`), quoted in full in `RECORD.md`.
- **Alternatives:** database-as-queue outbox (chosen), broker-centred pipeline (direct plan), durable workflow engine, buy a managed webhook service. Comparison in `RECORD.md`.
- **Review:** self-attack only. No independent review and no independent exploration were run. The weaknesses that follow from that are listed in `RECORD.md`.
- **Change history:** 2026-12-10 first version.


<<FILE docs/phm-planning/2026-12-10-reliable-webhook-delivery/RECORD.md>>
# Decision record: reliable webhook delivery

## 1. Original request (verbatim input, `brief.md`)

> # Reliable webhook delivery
>
> Case ID: `reliable-webhook-delivery`
>
> Design reliable webhook delivery for a TypeScript SaaS API.
>
> The design must cover: signed webhooks; idempotency; retries with exponential backoff and jitter; dead-letter handling; manual replay; a delivery audit log; tenant isolation; observability; and acceptance tests.
>
> Comparison boundary: Every framework receives this brief as its product input. A framework may ask for technical choices or express assumptions, but it does not receive extra product requirements. The comparison covers the planning artifacts, not an implementation of the webhook service.
>
> Deliberately unspecified: The brief does not choose a queue, database, cloud provider, HTTP framework, signature algorithm, retry limit, retention period, or user interface. Each artifact must expose such choices as decisions, assumptions, or open questions instead of treating them as hidden facts.

Invocation arguments added no product requirements: write in English, no code, no follow-up questions.

## 2. Request breakdown

| Item | Role | Note |
|---|---|---|
| Reliable webhook delivery for a TypeScript SaaS API | Confirmed purpose | |
| The nine coverage items | Required | R-1..R-9 |
| Do not add product requirements | Constraint on the planner | Open points stay as questions (e.g. D-12 SSRF, D-11 rotation) |
| Expose unspecified choices | Required | R-10, §2.3 of the plan |
| Planning only, no implementation | Required | R-11 |
| Queue, database, etc. | Not chosen by the user | Open decisions, not "means given by the user" |

Nothing the user gave as a means needed overriding.

## 3. Alternatives

| Alternative | Working principle | What would make us choose it | Verdict |
|---|---|---|---|
| A. Database-as-queue outbox with lease-based workers (**chosen**, with ports) | State and schedule live in one transactional store; workers poll and claim with fenced leases | The SaaS already has a transactional relational store, volume is moderate, and audit and replay must be queryable per tenant | Chosen, conditional on D-1 and on the T-03 spike |
| B. Broker-centred pipeline (direct plan): publish, consume, delay and dead-letter queues | Truth is spread across broker queues, with a store for logs | The organisation already runs a broker with delay-queue support, and throughput is the dominant constraint | Not chosen: state and audit split across systems, dual-write gap, tenant filtering and replay harder. Kept as an optional wake-up hint if T-03 shows contention |
| C. Durable workflow engine, one workflow per delivery | The engine owns retries, timers, and history | A workflow engine is already in the stack, or no transactional store is available (A-1 false) | Not chosen by default: new platform dependency. Becomes the fallback if A-1 fails |
| D. Buy a managed webhook service | Outsource delivery, signing, retries, replay | The owner prefers not to own the subsystem and can accept vendor limits on isolation, audit, and data location | Not chosen: it dissolves the design problem the brief asks us to design, and requirement fit can't be verified without the vendor. Listed as the option that removes the problem entirely |
| E. Do nothing or fire-and-forget | None | n/a | Rejected: contradicts R-2..R-6 |

**Fusion.** From B, keep an optional wake-up and scheduling hint so polling latency and load can be reduced. From C, keep the discipline of an explicit per-delivery state machine with timers and history. A, B, and C differ in where truth and timers live, and the port design (G-2) keeps that switchable.

**Why the alternatives are really different.** The deciding facts differ: existing store versus existing broker versus existing workflow engine versus the buy-not-build stance. If none of those facts is known, A is the default because it adds the least new infrastructure. That is a judgment, not a measurement. [inference]

## 4. Largest execution risk

Crash and concurrency correctness of claim, lease, fencing, and the outbox write (not the most interesting topic, the most probable and most expensive one). It drives T-03 as the first build task after the decision gate.

## 5. Self-attack log (the only review performed)

| Attack | Finding | Response (where fixed) |
|---|---|---|
| Did I drift from the brief? | Early drafts leaned toward tenant-facing endpoint management and secret rotation features | Both are marked out of scope or open (§2.1, D-11) |
| Hidden facts presented as decided? | Retry numbers and HMAC looked like facts | Retry numbers are labelled placeholders (§4.4). HMAC is "assumed" (D-6) |
| "Idempotency" used loosely | One word covered intake, fan-out, and receiver dedupe | Split into layers (§4.2) |
| Replay semantics could silently break receiver dedupe | New id per replay defeats dedupe | Exposed as D-9 with a default |
| Zombie worker could overwrite newer state | Lease alone is not enough | Fencing counter and AT-11 |
| One tenant's slow endpoint could starve others | Isolation covered only data | Fair claim and per-tenant limits (§4.7), AT-29 |
| Audit log "append-only" overstated | A database admin can still alter rows | Stated as not tamper-proof (§4.6) |
| Retention could erase replayable data | Unspecified retention vs replay | Provisional rule in D-8, AT-23 |
| Tenant-supplied URLs: SSRF | Not in the brief | Raised as an open question D-12, not a requirement |
| Acceptance tests are only a list | Needs pass conditions and mapping | Given/When/Then table, with R-to-AT mapping check in T-02 |

## 6. Known weaknesses of this review

- No independent exploration or independent review was run. Blind spots shared with the author remain possible, especially around store-specific behaviours and real throughput.
- No external sources were consulted. Statements about common practice (HMAC-SHA256 header schemes, full-jitter backoff) rest on general knowledge and are marked [inference] where they shape a decision.
- No numbers for scale or cost were given, so none are claimed.

## 7. Change history

| Date | Change | Reason | Decided by |
|---|---|---|---|
| 2026-12-10 | First version | Initial planning for the brief | Planner (decisions remain open for the technical owner) |
