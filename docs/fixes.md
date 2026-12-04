# Conservative fixes and semantic lint boundaries

Status: ENT-107 design with an in-memory planning implementation.
The linter remains read-only. Semantic queries and the validated fix runner
are tracked by [ENT-10](https://linear.app/entropiee/issue/ENT-10).

## Applicability

Advisory suggestions can explain a possible change or point at a related
location. The JSON Lines v2 contract carries advisory text only. It neither
represents machine edits nor grants permission to modify source. A future
machine-edit contract must attach an exact source revision, rule ID, ordered
byte ranges, and replacement bytes.

A rule can offer an applicable edit only when it can explain why the
replacement preserves behavior and satisfies the supported compiler contract.
Compile success alone does not prove equivalence. Missing facts, unstable
compiler behavior, or an ambiguous choice makes the suggestion advisory.
Keep the first writer limited to single-file fixes. Multi-file changes and
changes to generated or external source stay advisory.

The future CLI must require an explicit apply flag. The editor equivalent
requires the user to select a code action against a versioned document.
Severity overrides and suppressions never grant permission to write.

## Planning and validation

1. Capture the immutable source snapshot and analysis context. Resolve the
   target identity and gather applicable edits from enabled, unsuppressed rules.
2. Compare current bytes with the snapshot. Sort by start offset before
   planning. Reject the entire file batch for stale bytes, invalid byte
   ranges, UTF-8 boundary splits, unsorted or overlapping ranges, or ambiguous
   insertions. Adjacent nonempty ranges are allowed. An insertion at another
   edit's boundary, including another insertion at the same offset, is rejected.
3. Create candidate bytes in memory. Parse the full candidate through the
   authoritative frontend. For a semantic edit, check the same project
   configuration, dependencies, and compiler revision in an isolated overlay.
   Require a clean applicable baseline and candidate. Reject on missing
   context, a compiler error, or validation timeout. Do not run project code
   or use formatter rewrites as part of validation.
4. Reanalyze the candidate with the same settings. Require the targeted
   finding to disappear and no unrelated lint finding to be introduced. Compare
   finding identities after mapping original locations through the edits.
   If that mapping is ambiguous, reject the batch.
5. Recheck the source identity, bytes, and validation context just before
   publication. An editor must apply through its version-checked document
   API. For a disk writer, reject links, reparse points, non-regular files,
   and unsupported replacement environments. Write and flush a temporary file
   in the destination directory, preserve supported permissions, then replace
   the destination atomically. Never truncate the original. A prepublication
   failure discards the candidate and removes the temporary file.

The final byte comparison and rename are not an atomic compare-and-swap on
ordinary filesystems. A disk writer requires an exclusive editing session
with no concurrent writers. If the host cannot establish that contract, it
must return the candidate for manual application instead. Report committed
files if a later file fails. Publication is atomic per file, with no
cross-file rollback guarantee. Do not attempt automatic rollback over a
possibly newer edit.

## What is implemented

[`candidate`](../src/edit_plan.zov) is a pure Zov function taking the snapshot,
current source, and an ordered list of edits. It makes no filesystem or
compiler calls. The caller must provide valid UTF-8 input and replacements,
and enforce any transport or file-size limits. The planner checks byte equality,
range shape, UTF-8 boundaries, conflicting or empty edits, and output size
arithmetic. It returns owned candidate bytes or a typed error. Parsing,
applicability, and publication remain requirements on the caller.

| Case | Expected outcome |
| --- | --- |
| Adjacent, nonempty replacements and an independent EOF insertion | Build the candidate and pass it to validation |
| A captured buffer has changed, even outside the edit range | Reject and request fresh analysis |
| Reversed or out-of-range span, or a boundary inside a multibyte character | Reject |
| Two insertions at one offset, or an insertion touching a replacement | Reject the batch rather than infer ordering |
| Candidate introduces invalid syntax or new diagnostics | Reject before writing |
| Removing identical branches would drop a condition with unknown effects | Advisory only |
| Versioned editor document changes after validation | Editor rejects the edit |
| Temporary write, permission copy, or atomic replacement fails | Return an error and leave original bytes intact |

## Semantic provider

Extend the [frontend boundary](adr/0001-analysis-pipeline.md) with compiler facts
from ENT-8. Queries are tied to the compiler version, project configuration,
and source snapshot. Distinguish a negative query result from unavailable
analysis. Never fill missing facts using the bootstrap scanner.

| Query | Facts needed before offering a finding or edit |
| --- | --- |
| Scope | Resolved symbol identity, binding scope, references, and shadowing |
| Type | Resolved type, overload or builtin identity, and any required conversion |
| Ownership | Provenance, moves, borrows, lifetime boundaries, and applicable control-flow facts |
| Foreign calls | Resolved declaration and ABI, documented ownership and nullability, and compiler-supported provenance |

FFI warnings need evidence from the compiler or a documented foreign API
contract. A foreign pointer alone does not establish a leak, dangling borrow,
or ownership transfer. Do not invent allocation, cleanup or memory-model
guarantees where Zov has not defined them. Compiler errors remain compiler
diagnostics. Rules may explain an additional risk when they have independent
evidence.
