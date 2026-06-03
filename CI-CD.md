# CI/CD Pipeline

> Production-grade release pipeline introduced in the MVP-to-Production upgrade
> (Phase 4, 2026-06-01). Aligned with `docs/Compliance-Privacy.md` and
> `docs/Observability.md`.

## Pipeline overview

```
PR opened → pr.yml     (fast feedback: fmt, clippy, check, nextest shards)
                  ↓
PR merged → main.yml    (full gate: clippy, coverage ≥80%, build, rustdoc)
                  ↓
                security.yml (cargo-audit, cargo-deny, CodeQL — also weekly cron)
                  ↓
                release-plz (auto-PR bumps version, regenerates CHANGELOG)
                  ↓
Tag v* pushed → release.yml (multi-OS matrix, SBOM, cosign, GitHub Release)
                  ↓
Dependabot weekly → cargo + github-actions patch/minor PRs (grouped)
```

## Workflows

### `pr.yml` — PR fast feedback

Triggers on every `pull_request` to `main`. Concurrency group cancels in-progress
runs on the same PR. Jobs:

| Job | Purpose | Typical time |
|---|---|---|
| `fmt` | `cargo fmt --all -- --check` | <30s |
| `clippy` | `cargo clippy --workspace --all-targets --locked -- -D warnings` | ~2m |
| `check` | `cargo check --workspace --locked --all-targets` | ~2m |
| `unit-tests` | `cargo nextest run --shard 1/2` (filters out integration_) | ~3m |
| `integration-tests` | `cargo nextest run --shard 2/2` | ~3m |

`Swatinem/rust-cache@v2` is configured with the `workspaces` input so the
target/ and registry are shared across the five parallel jobs.

### `main.yml` — Main-branch gate

Triggers on `push: branches: [main]` and `workflow_dispatch`. Source of truth
for "green main". Jobs:

| Job | Purpose | Notes |
|---|---|---|
| `fmt`, `clippy` | Same as PR | |
| `test-coverage` | `cargo llvm-cov nextest --lcov` | Gates on ≥80% lines |
| `build-release` | `cargo build --release --workspace --locked` | Uploads `binderd-*` artifact |
| `docs-build` | `cargo doc --no-deps` with `-D warnings` | Uploads `target/doc` |

Coverage gate logic (in `test-coverage` job):

```bash
python3 -c "
import re,sys
data=open('lcov.info').read()
lf=sum(int(m.group(1)) for m in re.finditer(r'^LF:(\d+)', data, re.M))
lh=sum(int(m.group(1)) for m in re.finditer(r'^LH:(\d+)', data, re.M))
pct=(lh/lf*100) if lf else 0
print(f'Coverage: {lh}/{lf} = {pct:.2f}%')
sys.exit(0 if pct >= 80 else 1)
"
```

### `security.yml` — Security scanning

Triggers on PR + main push + weekly cron (Mon 06:17 UTC) + `workflow_dispatch`.
Required `security-events: write` permission for CodeQL upload. Jobs:

| Job | Tool | What it checks |
|---|---|---|
| `audit` | `cargo-audit` (RUSTSEC) | `--deny warnings` fails on any new advisory |
| `deny` | `cargo-deny` | licenses, bans, sources per `deny.toml` |
| `codeql` | GitHub CodeQL | Rust security-and-quality queries, results in Security tab |

### `release.yml` — Tag-driven release

Triggers on `v*` tag push. Required permissions: `contents: write`,
`id-token: write` (for cosign keyless), `attestations: write`. Jobs:

| Job | Notes |
|---|---|
| `build` | Matrix: ubuntu/macOS/windows × {x86_64, aarch64} (Linux + macOS), x86_64 (Windows). Stages `binderd`, `binderctl`, `binder-mcp`, `cargo-binder`. |
| `sbom` | `cargo cyclonedx-bom` produces JSON + XML SBOMs (CycloneDX 1.5) |
| `sign` | `cosign sign-blob --bundle` (keyless, OIDC) for each archive |
| `release` | `softprops/action-gh-release` attaches tarballs/zip/SBOMs/signatures |

### `dependabot.yml`

Weekly Monday 06:00 UTC. Cargo PRs grouped `minor-and-patch` and `major`;
GitHub Actions PRs grouped `actions-minor-patch`. PR limit 10 (cargo) / 5
(actions). Labels: `dependencies`, `rust` or `ci`.

## Release flow

1. Land commits on `main` with conventional prefixes (`feat:`, `fix:`, `refactor:` …).
2. `release-plz` (runs on push to main via its own CI workflow — add separately
   if not already installed as a GitHub App) opens a `release-plz-…` PR with
   `CHANGELOG.md` updated and `workspace.package.version` bumped.
3. Merge the release-plz PR. release-plz (or a follow-up workflow) pushes the
   `vX.Y.Z` tag.
4. `release.yml` runs:
   - multi-OS builds
   - SBOM generation
   - cosign signing
   - GitHub Release creation with all artifacts
5. Consumers verify with `cosign verify-blob --bundle binder-agent-vX.Y.Z-<target>.tar.xz.bundle …`.

## Local checks mirroring CI

```bash
# Mirror pr.yml + main.yml gate locally
cargo fmt --all -- --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo check --workspace --locked --all-targets
cargo nextest run --workspace --locked

# Mirror security.yml
cargo install --locked cargo-audit cargo-deny
cargo audit --deny warnings
cargo deny check

# Mirror SBOM
cargo install --locked cargo-cyclonedx
cargo cyclonedx-bom --format json --override-filename target/sbom
```

## Open follow-ups (not yet wired)

- SLSA L3 provenance attestation for the native Rust binaries. The `provenance`
  job in `release.yml` is intentionally a no-op until we move to a slsa
  binary-build workflow (the slsa-github-generator's `generator_container_slsa3`
  is container-oriented). Tracked in the upgrade roadmap.
- Android NDK build matrix (x86_64, arm64-v8a, armeabi-v7a) lives in
  `bin/binder-host-android` and is currently out-of-band of release.yml.
  Track in Phase 6 (Deployment).
- Branch protection: `main` should be configured to require the new
  `pr.yml` + `security.yml` checks before merge. Apply via the GitHub UI or
  `gh api` once the workflows are green.
- Codecov (or alternative) upload is intentionally deferred — we emit
  `lcov.info` as an artifact and gate the percentage in-line, so the project
  can adopt Codecov without a breaking pipeline change.
