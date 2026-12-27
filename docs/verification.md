# Verification, performance, and release acceptance

ENT-108 defines the acceptance plan for the compiler-backed linter. The
current suite runs style, semantic, edit-planner, publication, standard
library and archive checks. [Semantic tests](../tests/semantic.py) use
the pinned compiler to verify typed rules, severity overrides, byte ranges,
guard recognition and idempotent fixes. [Failure tests](../tests/validation.py)
exercise the file writer on all platforms. POSIX also runs compiler fault
injection, including malformed reports, rejected candidates, concurrent
edits and equivalent-byte file replacement. The matrix below describes the additional
coverage required as the corresponding features land.

## Fixtures and expected diagnostics

Keep existing smoke tests for package installation and basic behavior. Place
compiler-backed fixtures under `tests/fixtures/<area>/<case>/`. Each case has
a source tree, optional `zovlint.toml`, an invocation manifest, and expected
stdout, stderr, and exit status. The invocation manifest specifies argv,
working directory, and compiler fixture or pin. Include empty goldens where a
stream should be empty. Generate trailing whitespace, invalid UTF-8, and CRLF
as bytes in the fixture driver so repository whitespace checks and Git line
ending normalization cannot change the test.

Run in a temporary copy with an explicit compiler path, consistent locale
and timezone, and no inherited project config. Preserve raw bytes for
position and content checks. Normalize only the fixture workspace path and
platform line endings for text output from external tools. Compare linter
JSON Lines bytes directly for deterministic cases, using fixture-relative
paths. Never normalize byte ranges, diagnostic IDs, severities, or ordering.
Review changed goldens as behavioral changes.

| Area | Minimum cases and assertions |
| --- | --- |
| Rules | For each active rule, cover a finding, a near miss, and an intentional pattern from the catalog. Verify ID, severity, exact span, and default and overridden behavior. |
| Frontend | Match validated compiler syntax-view facts on the pinned compiler. Cover malformed files with provisional records, error then valid sibling, bad protocol version, missing terminal record, nonzero exit, output limit, and timeout. Verify no findings from rejected input. |
| Byte positions | UTF-8 multibyte prefixes, a non-BMP character in a comment, CRLF, empty input, and zero-width EOF. Check both endpoints, and reject reversed, out-of-bounds, or inconsistent diagnostic spans. |
| Config and suppression | Exercise the ENT-105 precedence and validation tables, conflicting patterns, nested config, link handling, disabled rules, adjacent scopes, unmatched directives, and suppressions that cross blank lines or end at EOF. Compiler and input errors must remain visible. |
| CLI and JSON | Check the ENT-106 threshold and exit matrix, stdout/stderr separation, usage and file errors, and legacy versus v3 output. Validate v3 structure with the schema and source-dependent invariants separately. |
| Determinism | Run the same logical inputs twice and reverse explicit input order. Include tied primary keys with distinct related spans and suggestions. Compare exact JSON Lines and exit status across runs. |
| Fix safety | Run the pure planner tests. When ENT-10 adds an apply path, check stale bytes, overlap, validation failure, failed replacement and unchanged originals. Check the success path, then verify a second application has no work. |
| Dogfooding | Review unsuppressed findings on the pinned compiler's `lib/std` and zovlint's own `src/`. Record the rule, location, classification, and rationale for each confirmed false positive or intentional construct. Revisit defaults when a rule is consistently noisy. |

## Benchmark protocol

Record exact linter and compiler commits, build mode, executable hashes,
OS and architecture, CPU model, runner type, filesystem, input bytes and
file count, rule settings, and the complete invocation. Use stable relative
input paths and publish a hash of the ordered input manifest with per-file
content hashes. Encode the manifest as UTF-8 JSON Lines, one `[path, sha256]`
array per input in invocation order, with forward-slash paths relative to
recorded corpus roots and lowercase hexadecimal digests. Serialize without
extra whitespace and terminate each record with LF. Measure the executable from the release archive when
evaluating a release.

Use two workloads:

- **Interactive:** One representative standard library file. Measure command
  startup, parse, and reporting.
- **Batch:** The pinned `lib/std` and zovlint sources, then a deterministic
  larger corpus made by copying complete valid inputs under distinct paths.
  Include a versioned, diagnostic-heavy fixture so output costs do not go
  unmeasured. Verify output count and hash for every timed run.

Measure wall time from process launch to exit with a monotonic clock. Redirect
output consistently and verify its hash outside the measured interval. Report
raw samples, median, and nearest-rank p95.

- **Cold:** Measure the first invocation after a fresh benchmark runner and
  checkout, before warming the workload. Collect at least five independent
  runner starts. Label this first-run timing, not a guarantee that every OS
  cache is empty. Never flush shared system caches.
- **Warm:** Run five untimed warmups followed by 30 measured invocations on
  the same runner. Start a fresh linter process each time. Run baseline and
  candidate in alternating order on the same runner when evaluating a change.
- **Memory:** Record peak resident memory for the linter and its compiler
  children. Use a process-tree or job-level sampler with a recorded interval
  and report whether the result is sampled or exact. A per-process high-water
  mark is useful as a separate metric but must not be reported as aggregate
  tree peak. Normalize to bytes and keep profiler runs separate from timing.

### Bootstrap pilot

On Intel macOS 15.8.3, a locally built bootstrap binary scanned 13 files
(63,549 bytes) from `lib/std` and `src/main.zov`. It produced zero findings,
and all 30 measured runs produced the same JSON Lines output. Warm median was
44.04 ms and nearest-rank p95 was 73.19 ms. Python child max RSS was 3,792,896
bytes on this host. Cold and process-tree measurements were not collected.
The pilot used `zovlint --json` with the 12 top-level `.zov` files from
the compiler checkout at `67363f7`, sorted by path, followed by
`src/main.zov`. The executable SHA-256 was
`11402c35b0bef97190c87836884ef12b26ecc86321c08889b9960fdc7c093bbe`.
The pilot recorded a content-only SHA-256 digest of the concatenated binary
per-file SHA-256 digests. It was
`36aa3b82def3aad2b3aac7d291b9359a0cc92f91878a6c39ddffbd6e55d402da`.
The pilot did not capture a path-and-content manifest. These numbers are a
tooling sanity check before the compiler adapter exists.

## Rollout and release gates

1. **Development:** Require the fixture matrix for implemented features.
   Pin the compiler by full SHA in CI and require an explicit supported
   syntax protocol. At this proposal the build pin is
   `7544cfdf54e14731ff1a0507ff7bf972c5665f4f`. A pin update reruns the
   compatibility corpus and reviews all changed golden output.
2. **Trial:** Run a read-only lint check on stdlib and first-party tool
   repositories with pinned tools. Review findings before making it
   required. Coordinate rollout with ENT-15 and ENT-16. The compiler builds
   before CI installs the pinned tools.
3. **Performance baseline:** After the adapter lands, collect cold, warm, and
   process-tree memory samples on the same runner class across multiple
   sessions. Set per-workload budgets from observed run-to-run variation
   and the maintainer's acceptable regression envelope. Record the measured
   baseline and numeric budgets in the release PR before enforcing them.
   No compiler-backed budget can be inferred from the bootstrap pilot.
4. **Release:** Match zovfmt's CI targets: Linux and macOS x86_64 and ARM64,
   and Windows x86_64. On each runner install via `zov pkg install .`,
   run fixture and dogfood checks, and smoke-test the unpacked binary.
   Pin the installer and any compiler dependencies used by release tests.
   Require all supported targets to pass before publishing. Verify that the
   tag, checked-out package version, and reported binary version agree, and
   that the binary archives and corresponding source match published SHA-256
   checksums.
   Keep distribution tracking under ENT-17 and ENT-31.
5. **Editor integration:** Under ENT-13, pin the linter and protocol version.
   Verify that byte spans map to negotiated editor position units, especially
   across UTF-8 and CRLF. Test invalid protocol output and stale buffers
   before enabling default editor diagnostics.

## Exceptions

Record exceptions in a reviewed issue linked from the release PR. Include
platform or fixture, exact rule or metric, compiler and linter revisions,
evidence, owner, scope, and an expiry date or removal condition. Prefer a
narrow fixture exclusion or temporary rule override over disabling a class
of checks. Revisit exceptions at each release. Do not waive malformed report
handling, source preservation, archive integrity, or a failed supported
platform check. Block publication while any supported target fails. A change
to platform support requires a reviewed update to the documented matrix and
release workflow before tagging.
