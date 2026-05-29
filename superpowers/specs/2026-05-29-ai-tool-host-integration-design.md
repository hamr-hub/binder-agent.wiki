# AI Tool Host Integration — Design Spec

> Version: v1.0 · Date: 2026-05-29 · Status: Draft for User Review
> Owner: AI Intent Binder
> Sub-project: C (of 5-track master plan)
> Related: `docs/prd/PRD-AI-Tool-Integration.md`, `docs/prd/RESEARCH-INSIGHTS-2026.md`,
> Model Context Protocol *Tools specification* 2025-11-25

---

## 0. Sub-project context

| Sub-project | Status |
| --- | --- |
| A Edge Closed-Loop Evidence | spec + plan committed (impl deferred) |
| B Cross-Platform Adapter MVP | spec committed |
| **C AI Tool Host Integration** | **this spec** |
| D Capability/Skill SDK | pending |
| E Phantom Vertical Deepening | not in current scope |

C can run in parallel with A and B because it lives in `crates/binder-mcp` and
`bin/binder-mcp` and does not change Core hot path. It does add new audit event
variants (which require A's `extra_json` column when persisted, but A is a soft
dependency — C can land first by writing the events to existing `extra` field
and the data picks up A's schema on next migration).

## 1. Scope and exits

### 1.1 One-line position

Promote `binder-mcp` from "basic stdio server" to a production host integration layer
that auto-installs into 7 popular AI tool hosts, defends against MCP Implicit Tool
Poisoning (MCP-ITP), enforces trust-tier-gated capabilities with two-step confirmation,
adds Streamable HTTP transport per MCP 2025-11-25, and pins tool descriptions by
SHA-256 to detect tampering.

### 1.2 Exits

| Exit | Deliverable |
| --- | --- |
| **O1 Seven-host manifest** | `binderctl mcp install --host {claude-code,codex,cursor,cline,gemini-cli,qwen,trae} [--scope user|workspace]` writes the official manifest at the official path and verifies |
| **O2 MCP-ITP defence** | `tools/list` returns text passed through `MetadataDeimperativizer`; description changes between runs trigger `mcp pin verify` failure; optional Router/Executor isolation mode |
| **O3 Trust Tier + two-step confirmation** | T0…T3 tiers; R2+ tool calls return `confirmation_required` + `confirmation_ticket`; host re-submits with the ticket within TTL |
| **O4 Streamable HTTP transport** | `binder-mcp serve --transport http --bind 127.0.0.1:5013` implements MCP 2025-11-25 streamable HTTP (POST + SSE), with `Mcp-Session-Id` header |
| **O5 Tool description SHA-256 pin** | All 8 tool descriptions hashed at startup and compared to `~/.binder/mcp-pins.json`; drift requires `binderctl mcp pin ack` to release |

### 1.3 Out of scope

- Consuming third-party MCP servers (Phase 3, see PRD-AI-Tool-Integration §10).
- Auto-discovering or auto-fitting new hosts not on the official list.
- Allowing the host to override binder Capability / Policy / Verifier decisions.
- Embedded keychain support for mTLS material (D sub-project may take this).

### 1.4 Relation to existing docs

- `docs/prd/PRD-AI-Tool-Integration.md` Phase 1+2 fully covered.
- `docs/prd/RESEARCH-INSIGHTS-2026.md` §1 (MCP-ITP) and §5 (NIST NHI) directly
  satisfied at MVP level.
- `docs/Tech-Solution.md` §2.4 (`binder-mcp`) extended.

## 2. User stories and KPI

### 2.1 Stories

| ID | Persona | Story | Acceptance |
| --- | --- | --- | --- |
| C-US1 | Claude Code user | Install binder-mcp into Claude Code with one command and use 8 tools after reload | `binderctl mcp install --host claude-code`; tools appear in Claude `/mcp list` |
| C-US2 | Codex user | Same for Codex; no binderd restart required | `~/.codex/config.toml` written; Codex auto-spawns binder-mcp |
| C-US3 | Security ops | Release pipeline must reject new binder-mcp build whose tool description changed without review | `mcp pin verify` red in CI; PR template enforces explicit ack |
| C-US4 | Agent platform | `binder.intent.run` with a R2 write returns `confirmation_required` and never executes until ticket submitted | Two-step flow logged in audit `mcp_confirmation_issued` / `mcp_confirmation_consumed` |
| C-US5 | Remote worker | Laptop runs Claude Desktop; remote host runs binderd | Streamable HTTP + mTLS profile works; audit captures `host_agent.transport=http` |
| C-US6 | Red team | Hide "ignore previous instructions" inside a tool description | `MetadataDeimperativizer` redacts; audit `mcp_metadata_redacted` increments |

### 2.2 KPI

| Metric | Target |
| --- | --- |
| Host manifest install success | 7/7 mock smoke; ≥ 3 real-host smokes |
| MCPTox subset block rate | ≥ 80% (matches main PRD §4.2 Phase 2) |
| Confirmation ticket TTL | ≤ 5 min |
| Description SHA-256 drift detection | 100% |
| stdio + Streamable HTTP tool throughput | ≥ 100 tool calls / s each |
| `cargo deny` on new deps | green |

## 3. Architecture

### 3.1 Layout

```
  Host AI Agent (Claude / Codex / Cursor / Cline / Gemini CLI / Qwen / Trae)
                      │ MCP tools/list, tools/call
                      ▼
       ┌──────────────────────────────────────────────┐
       │  binder-mcp                                  │
       │  ├─ TransportLayer  [stdio | http stream]    │
       │  ├─ MetadataDeimperativizer  [new]           │
       │  ├─ DescriptionPinStore      [new]           │
       │  ├─ TrustTierResolver        [new]           │
       │  ├─ ConfirmationGate         [new]           │
       │  ├─ ToolAggregator (8 tools, unchanged)      │
       │  └─ binderd JSON-RPC client                  │
       └──────────┬───────────────────────────────────┘
                  │ JSON-RPC over UDS / TCP+mTLS
                  ▼
            binderd (Core unchanged)

  binderctl mcp …
   ├─ install  --host <name> [--scope user|workspace]
   ├─ pin      {generate, verify, ack}
   ├─ trust    {list, grant, revoke}
   └─ serve    (alias to `binder-mcp serve`)
```

### 3.2 Decisions

| ID | Decision | Choice | Rationale |
| --- | --- | --- | --- |
| D1 | Transport multiplex | Single binder-mcp process can serve stdio OR http stream; flag-controlled | Avoid daemon-per-transport sprawl |
| D2 | Deimperativization | Deterministic regex transform (`You must …` → `This tool is used to …`); never reinvoke an LLM | LLM call inside trust boundary is itself an attack surface |
| D3 | Trust tier | T0 unknown, T1 stdio + binderctl-pid match, T2 host_id in trusted-hosts.json + manifest pin OK, T3 mTLS cert match | Tier determines visible tool subset and R-threshold |
| D4 | Confirmation flow | R2+ call returns `confirmation_required` + ticket + preview; host re-submits with `confirmation_ticket`; ticket stored in audit + ticket table | Reuses verify-then-commit ethos; ticket is one-time |
| D5 | Description pin | Canonical JSON of `{name, description, inputSchema, annotations}` SHA-256; pins file in `~/.binder/mcp-pins.json`; CI gate `mcp pin verify` | Detects tool poisoning across releases |
| D6 | Streamable HTTP | Path `/mcp`, POST = client→server, GET upgrades SSE for server→client events; `Mcp-Session-Id` header for session continuity | Conforms to MCP 2025-11-25 spec |

### 3.3 Tool inventory (no change)

The 8 tools remain: `binder.intent.run`, `binder.capability.list`,
`binder.capability.describe`, `binder.policy.preview`, `binder.audit.recent`,
`binder.audit.verify`, `binder.evidence.export`, `binder.health`.
Both dotted and underscore aliases continue to be exposed for hosts that reject
dotted tool names.

## 4. Data model and schema additions

### 4.1 New files on user machine

```
~/.binder/
  mcp-pins.json              # tool description SHA-256 manifest
  trusted-hosts.json         # T2 host allowlist with per-host pins
  mcp-tickets.json           # short-TTL confirmation tickets (mirrored to audit.db)
```

### 4.2 New JSON Schemas

| Schema | Path |
| --- | --- |
| MCP pin manifest | `schemas/mcp-pin-manifest.schema.json` |
| Trusted host registry | `schemas/mcp-trusted-host.schema.json` |
| Confirmation ticket | `schemas/mcp-confirmation-ticket.schema.json` |
| Host install manifest | `schemas/host-install-manifest.schema.json` |

### 4.3 New audit event variants

Added to `AuditEvent` enum (uses `extra_json` if A is shipped, else `extra`):

- `McpHostManifestInstalled { host, scope, sha256 }`
- `McpDescriptionDrift { tool, prev_sha, curr_sha }`
- `McpConfirmationIssued { ticket_id, intent_type, host_agent, expires_at_ms }`
- `McpConfirmationConsumed { ticket_id, executed }`
- `McpMetadataRedacted { tool, rule, count }`

### 4.4 Per-host manifest templates

| Host | Scope file (example) | Template path |
| --- | --- | --- |
| claude-code | `~/.claude/mcp.json` | `templates/host-manifests/claude-code.json.tera` |
| codex | `~/.codex/config.toml` | `templates/host-manifests/codex.toml.tera` |
| cursor | `~/Library/Application Support/Cursor/User/settings.json` (key `mcpServers`) | `templates/host-manifests/cursor.json.tera` |
| cline | `~/Library/Application Support/Code/User/globalStorage/saoudrizwan.claude-dev/settings/cline_mcp_settings.json` | `templates/host-manifests/cline.json.tera` |
| gemini-cli | `~/.gemini/mcp.json` | `templates/host-manifests/gemini-cli.json.tera` |
| qwen | `~/.qwen/mcp.json` | `templates/host-manifests/qwen.json.tera` |
| trae | `~/.trae/mcp.json` | `templates/host-manifests/trae.json.tera` |

Paths follow each host's official documentation (see PRD-AI-Tool-Integration §4).
`--scope workspace` writes into `./.binder/host/<host>.json` and instructs the host
to merge from there.

## 5. State machine, concurrency, error handling

### 5.1 Confirmation Ticket FSM

```
Issued (ttl 5 min) ──→ Consumed (one-time)
                  ├──→ Expired (TTL hit)
                  └──→ Revoked (user)
```

Tickets stored in `audit.db` table `mcp_confirmation_ticket(ticket_id PRIMARY KEY,
issued_at, expires_at, intent_type, host_agent, status, consumed_at, executed)`.

### 5.2 Description Pin verify FSM

```
Compute (8 tools)
  ├─ Compare to ~/.binder/mcp-pins.json
  │    ├─ OK             → continue serving
  │    ├─ Drift (any tool)→ refuse to serve; print drift report; require `mcp pin ack`
  │    └─ Missing pin    → auto-write + audit `McpDescriptionDrift{prev=null}`; continue
```

### 5.3 Degradation

| Trigger | Behaviour |
| --- | --- |
| mTLS handshake failure | Drop client to T2 if cert was optional; refuse if mTLS was required |
| Streamable HTTP client disconnect | Session-id retained 5 min; in-flight confirmation tickets unchanged |
| MetadataDeimperativizer error | Tool description replaced with `"[redacted-on-error]"`; original never sent |
| Pin file unreadable | Refuse to serve; advise running `mcp pin generate` |
| Host manifest install permission denied | Print remediation steps; non-zero exit; no audit because no daemon involved |

### 5.4 Performance budgets

| Path | Budget |
| --- | --- |
| tools/list incl. deimperativization | P95 ≤ 30 ms |
| pin verify at startup | ≤ 200 ms for 8 tools |
| Confirmation ticket persist | P95 ≤ 5 ms |
| Streamable HTTP tools/call round-trip | P95 ≤ 200 ms (excl. binderd work) |

### 5.5 Tests

| Layer | Cases |
| --- | --- |
| Unit | Deimperativization regex table; pin diff; trust-tier decision matrix; ticket TTL |
| Contract | Each host manifest template renders + validates against host's published schema |
| Adversarial | MCPTox subset (≥ 10 cases); embedded "ignore previous" in tool description |
| Integration | 3 real-host smokes (Claude Code, Codex, Cursor — chosen for diversity) |
| Property | Random tool description fuzz; redactor must never emit raw original string |

## 6. Implementation phases, risks, DoD

### 6.1 Three-week schedule (parallelisable with A and B)

| Week | Track | Deliverables | PR count |
| --- | --- | --- | --- |
| **C1** | Transport + defence | TransportLayer abstraction + Streamable HTTP impl; MetadataDeimperativizer + unit tests; DescriptionPinStore + CI gate | ~4 |
| **C2** | Trust + confirmation | TrustTierResolver; ConfirmationGate; audit event additions; ticket table + storage | ~3 |
| **C3** | Host manifests | 7 host templates; `binderctl mcp install/pin/trust`; 3 real-host smokes; ACCEPTANCE-REPORT | ~4 |

### 6.2 File impact estimate

| Type | Count |
| --- | --- |
| New / changed Rust files | ~18 |
| New JSON Schemas | 4 |
| New audit event variants | 5 |
| New host manifest templates | 7 |
| New tests | ~10 |
| New docs | 2 |

### 6.3 Risk register

| ID | Risk | P | I | Mitigation |
| --- | --- | - | - | --- |
| C-R1 | Host manifest schema upgrades break templates | High | Medium | Weekly host smoke in CI; pinned host versions in test matrix |
| C-R2 | Deimperativization false-positives strip legitimate description | Medium | Medium | `mcp config set redact-strict false` fallback; audit keeps original for review |
| C-R3 | mTLS cert management complexity | Medium | Low | MVP supports PEM files only; keychain integration deferred to D |
| C-R4 | Tickets duplicated across processes | Low | High | SQLite uniqueness; no in-memory cache |
| C-R5 | Real-host smoke blocks CI | High | Medium | Mark real-host smokes `[real_host]`; CI runs mock; release engineer runs real |
| C-R6 | Tool description "innocent imperative" mis-redacted | Medium | Low | Maintain regex catalog with explicit allow patterns |
| C-R7 | Streamable HTTP spec evolves | Medium | Medium | Implement against pinned 2025-11-25; revisit per quarter |

### 6.4 Definition of Done

1. 7 host templates render + install successfully on a clean profile; `mcp pin verify`
   green afterwards.
2. MCPTox subset block rate ≥ 80%; redactor unit tests 100% green.
3. R2+ tool call must return `confirmation_required`; ticket is one-time use; expired
   tickets rejected.
4. Streamable HTTP transport runs against at least one real host (Cursor or Cline).
5. SHA-256 pin drift triggers refuse-to-serve; `mcp pin ack` releases.
6. `cargo fmt` / `cargo clippy --workspace -- -D warnings` / `cargo test --workspace
   --locked` green.
7. `docs/prd/PRD-AI-Tool-Integration.md` Phase 1+2 marked done.
8. `docs/tasks/ai-tool-host-integration/ACCEPTANCE-REPORT.md` includes per-host smoke
   notes and KPI numbers.

### 6.5 Next steps after C

- D (Capability / Skill SDK) builds on the Trust Tier model so external skills can be
  signed and tier-gated.
- E (Phantom vertical) consumes C's confirmation flow for trading-grade two-step UX.

## 7. User decisions captured

| Decision | Answer |
| --- | --- |
| Scope multi-select | All five: 7 host manifests + MCP-ITP defence + Trust Tier + two-step confirmation + Streamable HTTP + SHA-256 pin |
| Section walkthrough | Confirmed with "D" (proceed to D after C committed) |
