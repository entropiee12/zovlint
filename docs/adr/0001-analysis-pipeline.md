# ADR 0001 · Compiler-backed lint analysis

Status: Proposed for review · ENT-103

## Decision

Keep discovery, rule evaluation, diagnostic collection, and reporting in Zov.
Use the Zov compiler as the authority for syntax. Start with the existing
[compiler syntax view v1](https://github.com/entropiee12/zov/blob/master/docs/syntax-view.md)
behind a replaceable adapter. The scanner in the standalone prototype is a
temporary bootstrap for source-style checks. It cannot establish that the
compiler accepts a file. Replace its grammar-sensitive use when the adapter
lands, and leave whitespace and layout enforcement to zovfmt. ENT-104 owns the
first rule catalog and compatibility policy.

```mermaid
flowchart LR
    Discover["Discover sources"] --> Source["Snapshot source"]
    Source --> Parse["Parse with zov"]
    Parse --> Rules["Run lint rules"]
    Parse --> Collect["Collect diagnostics"]
    Rules --> Collect
    Collect --> Report["Report results"]
```

## Module contracts

These are proposed internal boundaries. They need not have separate source
files until the implementation is large enough to benefit.

| Module | Input and output | Responsibilities |
| --- | --- | --- |
| Discovery | Paths and effective settings → ordered file identities or input errors | Resolve project paths, apply inclusion policy, deduplicate aliases, and sort project-relative paths by byte order. ENT-105 owns selection and config precedence. |
| Source | File identity → owned bytes and line-start index | Read the file once. Preserve original bytes, including CRLF. Represent locations as half-open byte ranges into this immutable snapshot. |
| Frontend | Source snapshot → syntax facts, compiler diagnostic, or analysis failure | Call the compiler and validate its response. Expose token, statement, block, and branch facts with borrowed source slices. |
| Rules | Read-only syntax facts and settings → findings via a sink | Each rule declares its stable ID, default severity, and required facts. Rules neither reread files nor write diagnostics directly to stdout. |
| Collector and reporter | Findings and tool errors → ordered output and invocation result | Apply effective severity and suppressions, deduplicate identical findings, and sort by path, start, end, rule ID, and message. Convert byte offsets to line and column at reporting time. ENT-106 owns the public format and exit codes. |

The boundary types describe data flow. Names and spelling are illustrative
until the implementation lands.

```text
SourceSnapshot = { file_id, bytes, line_starts }
Span = { start_byte, end_byte }
ParseResult = Parsed(SyntaxFacts) | Rejected(CompilerDiagnostic) | Failed(AnalysisError)
RuleContext = { source, syntax, optional_semantic_provider }
QueryResult<T> = Found(T) | NoMatch | Unavailable(reason)
Finding = { rule_id, primary_span, message, optional_related_spans }
```

A rule declares the facts it consumes and takes an immutable `RuleContext`.
It emits zero or more findings to a sink scoped to the current source. The
sink validates ranges and attaches the file identity. The runner skips
disabled rules, and the collector applies effective severity separately.

Process one file at a time initially. The source owner outlives the frontend
facts, rule context, and line mapping. The collector copies any path,
message, and numeric range needed after that source is freed. A suggestion
that depends on source text must carry its own replacement bytes and source
identity. ENT-107 owns the validation protocol for future edits.

## Frontend adapter and recovery

Resolve the compiler from an explicit tool path when supplied, otherwise from
`PATH`. Invoke it directly with the argument vector `syntax --view-v1`. Send
the same bytes the linter owns through stdin. Keep stdout as protocol bytes
and capture stderr separately. The existing `std::proc::run` inherits streams
and returns an exit status, so this requires a small process I/O adapter until
the standard library exposes captured streams. Keep that bridge limited to
transport and platform calls. Use bounded input and output, a deadline,
and child cleanup. Validate exact byte transport on Windows as part of the
adapter work, especially for CRLF and redirected binary streams.

The view starts with `ZOV-SYNTAX 1`. Decode `T`, `S`, `B`, and `I` records
to structured facts. Trivia is a slice between tokens. Validate numeric
fields, range bounds, token order, record shape, and the single terminal
record. The view documents limits of 4 MiB, 250,000 tokens, and 128 nesting
levels. Apply the source-size bound before spawning the child. Only publish
facts after `OK` and successful child exit.

- A terminal `E` discards all provisional facts for that file. Report the
  compiler diagnostic separately and continue with other files. A `LIMIT`
  record is an analysis failure rather than a lint rule finding.
- Unknown versions, malformed or incomplete reports, extra records after a
  terminal record, and nonzero child exits are analysis failures. A requested
  scan with any such failure cannot report a clean result.
- Never rerun the bootstrap scanner as a substitute for a failed parse.
  Skipping lint rules in a malformed file avoids findings on partial syntax.

| Frontend outcome | Run rules for this file? | Result to collect |
| --- | --- | --- |
| Successful child exit and a validated `OK` | Yes | Lint findings, if any |
| Successful child exit and a validated compiler `E` | No | Compiler diagnostic with original code and primary span |
| `LIMIT`, timeout, unsupported version, or invalid response | No | Analysis error |
| Missing compiler, failed child, or unreadable input | No | Tool or input error |

If processing becomes parallel, use the same path identities and sort key
as the serial runner. Report positions in the original source snapshot
even if the file changes after reading it.

## Compiler, linter, and formatter boundaries

The compiler reports language errors. zovlint reports advisory judgments
about accepted syntax or, later, available semantic facts. zovfmt owns layout
and whitespace. Rules cannot suppress compiler diagnostics or tool errors.
The linter remains read-only in the first implementation.

Future semantic rules use a separate optional query provider scoped to the
same source and project snapshot. Queries return facts or explicit
unavailability and never require syntax rules to load imports or run semantic
analysis. If users explicitly enable a rule whose provider is unavailable,
report that the requested analysis could not run rather than silently treating
the file as clean. ENT-8 supplies the semantic contract. ENT-10 and ENT-107
own semantic rules and validated fixes.

## Dependencies and migration

1. Build and install zovlint as its own Zov package. The compiler builds
   without zovlint. Pin a compiler revision in linter CI and probe the syntax
   protocol rather than inferring availability from the compiler version.
2. Add the v1 adapter with real-compiler fixtures for accepted input,
   malformed input, UTF-8 and CRLF byte ranges, and platform transport.
   Replace the prototype's token scan and remove formatting-only rules from
   the proposed first-release catalog.
3. When ENT-7 delivers a stable lossless frontend with explicit recovery and
   lifetime contracts, implement a second provider behind the same interface.
   Compare both providers on the supported fixture corpus before switching
   defaults. Rules should depend on facts rather than the wire format.

### Cutover gate

Before the first release using this pipeline:

- Exercise the adapter with the pinned compiler in the existing five-platform
  CI matrix. Cover valid UTF-8 and CRLF input, malformed syntax, a truncated
  report, and an unknown protocol version. A failing file must not prevent
  a valid sibling from being linted.
- Verify all enabled syntax rules consume frontend facts and retire the
  bootstrap scanner. Reverse file traversal order and confirm that the
  diagnostic stream is byte-for-byte identical.
- Keep bootstrap one-way: build the compiler, build and install zovlint with
  it, then run zovlint. Compiler installation must never depend on linting.

## Representative rule · Empty control-flow body

This is a candidate for ENT-104 review. For the source
`fn sample(flag: bool) void = { if (flag) {}; };` followed by LF, the
current compiler emits `B 41 42 0` and eventually `OK`. The adapter maps the
record to an empty control-flow body whose braces occupy byte range
`[41, 43)`. The rule inspects that body. It can conservatively ignore
an interior containing a comment, which may explain an intentional no-op.
It reports the empty uncommented body to the sink as a warning at line 1,
byte column 42. The collector applies configuration and the reporter
serializes the finding with the same source range. A terminal `E` would
discard the body fact and produce a compiler diagnostic instead. The rule
proposes no automatic edit.
