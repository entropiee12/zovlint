# CLI and diagnostic contract

Status: design complete (ENT-106). This describes the compiler-backed linter.
[SPEC.md](../SPEC.md) documents the current prototype. Project selection and
suppression semantics are defined in [configuration.md](configuration.md).

## Commands

| Invocation | Behavior |
| --- | --- |
| `zovlint`, `zovlint .`, `zovlint ./` | Lint the configured project root recursively. |
| `zovlint FILE...` | Lint explicit `.zov` files. Explicit files bypass traversal filters. |
| `zovlint DIR...` | Lint explicit directories inside the configured root, applying traversal filters. |
| `zovlint --help` / `-h` | Print usage and exit. |
| `zovlint --version` | Print `zovlint VERSION` and exit. |
| `zovlint --list-rules` | Print active rule IDs, names, categories, and catalog default severities, sorted by ID. |

Files and directories may be mixed. Resolve them as specified in ENT-105.
There is no stdin mode in this contract. `--` ends option parsing. A path
starting with a dash must follow it. Help, version, and rule listing are
standalone commands. They skip config discovery and source processing.
List rules without regard to project overrides or suppressions.

The source install remains `zov pkg install .` from a linter checkout.
A future `zov lint` dispatcher should forward arguments, cwd, output streams,
and exit status unchanged to the resolved standalone binary. The dispatcher
and its version selection are separate work.

| Analysis flag | Behavior |
| --- | --- |
| `--config PATH` | Load exactly this config. See ENT-105 for discovery and validation. |
| `--preset NAME` | Override the project's preset. Project rule overrides still apply. |
| `--rule ID=LEVEL` | Override a rule. Repeatable, with the last value for an ID winning. |
| `--fail-on warning\|error\|never` | Exit 1 for surviving findings at or above the selected threshold. Default `error`. `never` disables only lint-based failure. |
| `--format text\|jsonl-v2` | Choose the report format. Default `text`. |

Duplicate single-value flags, missing values, unknown flags, and incompatible
output flags are usage errors. Analyze only after config and CLI validation.
Severity overrides and suppressions apply before the lint failure threshold.
`--fail-on` changes exit status only. Without `--`, a token beginning
with a dash is an option even after a path. Use `./-name.zov` or `-- -name.zov`
for dash-prefixed filenames.

## Output and exit codes

Text findings retain the prototype form. Reports go to stdout. Compiler
diagnostics and tool errors go to stderr in text and legacy modes. Text
escapes control characters in paths and messages to keep one primary finding
per line. Related locations may follow the primary line with indentation.

```text
src/poll.zov:2:15: warning [ZL005] Empty control-flow body.
```

| Exit | Condition |
| --- | --- |
| 0 | Analysis completed with no finding meeting the threshold, or a standalone info command succeeded. |
| 1 | At least one unsuppressed lint finding meets the threshold and analysis completed. |
| 2 | Usage/config error, unreadable source, invalid suppression, compiler rejection, analysis failure, or report write failure. Overrides exit 1. |

For file-level errors, continue analyzing other selected files. Skip rules
for a file without a successful parse or with invalid suppressions.
A directory selection with no matches succeeds. Global usage or config
errors stop before analysis. In `jsonl-v2`, report these errors as records
once the requested format is valid. If option parsing fails before a format
can be selected unambiguously, use stderr. An interrupted or failed output
stream can leave a partial report. Consumers must check the process status.

### Exit-code examples

| Run | Result |
| --- | --- |
| One warning with default settings | Print the warning and exit 0 |
| One warning with `--fail-on warning` | Print the same warning and exit 1 |
| One error-level lint with `--fail-on never` | Print the finding and exit 0 |
| A suppressed error-level lint and no other findings | Emit no findings and exit 0 |
| An error-level lint in one file and a parse failure in another | Report both and exit 2, even with `--fail-on never` |

## JSON Lines v2

Write UTF-8, one object per line, no BOM. A clean run emits no records.
The schema in [diagnostic-v2.schema.json](diagnostic-v2.schema.json) defines
the wire fields and discriminators. Example for the braces in
`fn f(flag: bool) void = {\n    if (flag) {};\n};\n`:

```json
{"version":2,"kind":"lint","id":"ZL005","severity":"warning","message":"Empty control-flow body.","location":{"path":"src/poll.zov","span":{"start":40,"end":42,"line":2,"column":15,"end_line":2,"end_column":17}}}
```

The `kind` is `lint`, `compiler`, or `error`. Compiler diagnostics preserve
the upstream code. Tool errors use a category ID defined in the schema.
Only a lint finding can count toward exit 1. Tool and compiler errors
remain visible regardless of lint configuration. A global config error can
have no location:

```json
{"version":2,"kind":"error","id":"config","severity":"error","message":"Unsupported configuration version."}
```

The schema checks field types and record shape. Producers must also enforce
`0 <= start <= end <= source length` and derive both endpoint positions from
the original byte snapshot. These relationships are not expressible as
independent field constraints in the schema. Consumers that use source ranges
must reject reversed spans before converting positions or displaying ranges.
When a consumer has the source snapshot, it can also reject out-of-bounds
spans and verify endpoint positions.

| Span in a 42-byte snapshot | Expected validation |
| --- | --- |
| `start = 40, end = 42` | Accept if reported positions match the snapshot |
| `start = 42, end = 42` | Accept as a zero-width EOF span |
| `start = 42, end = 40` | Reject even if JSON Schema validation passes |
| `start = 40, end = 43` | Reject as out of bounds |

Apply these cases to the primary location and any related or advisory
location when implementing the producer and consumer validation.

Locations reference the original bytes. Spans are zero-based and half-open,
with one-based byte lines and columns for both endpoints. LF advances the
line, and any preceding CR remains in the byte offsets. The initial line
starts at byte 0. An endpoint after a final LF maps to the next line at
column 1. This position mapping does not add a physical line for ENT-105
suppression matching. A zero-width span has matching start and end positions.
A file-level error may omit its span. A global error may omit its location.

Use slash-separated paths relative to the selected root for files inside it,
and canonical absolute paths for other files. Sort by path (missing first),
start byte (missing first), end byte (missing first), kind, ID, and message.
Compare text keys by UTF-8 byte order. For equal primary keys, compare severity, related entries, and suggestions
in that order. Compare related entries by path, span endpoints, then message.
Compare suggestions by applicability, path, span endpoints, then message.
Sort both arrays with these same keys. Missing values sort first. Compare
arrays lexicographically and put a shorter prefix first. Deduplicate identical
records after sorting. Project aliases use the identity and display spelling
selected by ENT-105.

`related` is optional. `suggestions` may contain advisory text and an optional
location. They never authorize edits. Machine-applicable edits are reserved
for a future contract after ENT-107 defines validation and applicability.
ENT-13 consumers should map these byte offsets to negotiated LSP position
units using the same source snapshot. ENT-8 can map the stable IDs,
severities, and related locations into its future shared schema and SARIF
adapter.

The existing `--json` flag keeps the prototype v1 flat lint record shape
until a documented deprecation. It is mutually exclusive with `--format`.
New integrations should select `--format jsonl-v2`. A v2 consumer may ignore
unknown optional fields, but must reject unsupported versions or record kinds.
Additive optional fields may be introduced within v2. Meaning changes or
required additions need a new version.
