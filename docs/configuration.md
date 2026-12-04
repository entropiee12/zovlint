# zovlint configuration and suppressions v1

Status: design complete, pending review (ENT-105). This specifies the compiler-backed linter.
The existing severity-file CLI in [SPEC.md](../SPEC.md) remains the
prototype contract until the new CLI is implemented.

## Project configuration

```toml
version = 1
root = "."
include = ["src/**/*.zov", "tests/**/*.zov"]
exclude = ["tests/generated/**"]
preset = "recommended"

[rules]
ZL006 = "error"
ZL007 = "warning"
```

| Key | Type and default | Meaning |
| --- | --- | --- |
| `version` | Required integer, currently `1` | Config schema version, independent of diagnostic output version |
| `root` | Relative path, `"."` | Directory for project traversal and the base for path filters |
| `include` | Array of path patterns, `["**/*.zov"]` | Files selected for recursive traversal |
| `exclude` | Array of path patterns, `[]` | Files omitted from traversal even if included |
| `preset` | String, `"recommended"` | `recommended` uses the catalog defaults. `none` turns all rules off before overrides. |
| `rules` | Table, empty by default | Stable rule IDs mapped to `"off"`, `"warning"`, or `"error"` |

Use TOML syntax. Resolve `root` relative to the selected config's directory.
Without a config, resolve it relative to the working directory. Use forward
slashes in config paths and patterns. Reject absolute paths, drive prefixes,
backslashes, and `..` components. The resolved root must be a directory. Treat a missing default config as
absent, but report a dangling default config link as an error. Check directory
containment by canonical path components, so a similar prefix is insufficient.
Reject explicit source paths with a symlink or junction component below the
working directory or configured root used to resolve them.
Path matching uses case-sensitive, slash-separated paths relative to the root
on every platform. `*` matches zero or more characters within one component,
`?` matches one Unicode scalar within one component, and a whole-component
`**` matches zero or more components. Thus `**/*.zov` also matches a root-level
file. Reject embedded `**` and unsupported pattern syntax such as character
classes and brace expansion. Empty include lists match nothing.

Recursive discovery skips symlinks, directory junctions, and VCS metadata
directories (`.git`, `.hg`, `.svn`). Path exclusions win over inclusions.
Deduplicate candidate files by filesystem identity where available, otherwise
by canonical path. Sort by the normalized path, using the lexicographically
first selected spelling for aliases. Never follow a link as part of traversal.

## Discovery, workspaces, and precedence

| Invocation or inputs | Resolution |
| --- | --- |
| No `--config` | Use only `zovlint.toml` in the working directory, if present. No search of parent directories. |
| `--config PATH` | Resolve PATH from the working directory. Load exactly that file. A missing or invalid file is an error. |
| Bare `zovlint`, `zovlint .`, or `zovlint ./` | Traverse the configured root using include and exclude patterns. |
| Other explicit directory | Resolve from the working directory. Traverse only that directory using the selected config's filters. It must resolve inside the configured root. |
| Explicit regular `.zov` file | Resolve from the working directory. Lint the named file using the selected rule settings, even if outside the root or excluded from traversal. |
| Nested config under a selected root | Ignore it in this invocation. To use it, run from its directory or pass its path via `--config`. |
| Multiple workspaces | Run separately for each config. A single invocation applies one config to all its inputs. |

A directory traversal that matches no files succeeds. Missing explicit paths
and explicit symlinks are input errors. A config present but unreadable or
malformed is an error.

Apply settings in this order: catalog defaults, effective preset, project
rule overrides, then CLI rule overrides. The proposed CLI overrides are
`--preset NAME` and repeatable `--rule ID=LEVEL`. A CLI preset replaces the
project preset but does not erase project rule overrides. If a CLI rule is
repeated, its last value wins. Validate every supplied config and CLI value
before reading any source, including values later overridden. ENT-106 owns the
final flag names and command exit codes.

For example, with the config above, `zovlint --preset none --rule ZL006=warning .`
runs only ZL006 and ZL007, both as warnings. The project enables those rules
after the preset, and the CLI changes ZL006 from error to warning.

| Catalog default | Project preset | Project rule | CLI override | Effective severity |
| --- | --- | --- | --- | --- |
| ZL005 warning | recommended | Absent | Absent | Warning |
| ZL005 warning | none | Absent | Absent | Off |
| ZL006 warning | recommended | Error | Preset none | Error |
| ZL006 warning | recommended | Error | Rule warning, then rule off | Off |
| ZL007 off | none | Warning | Absent | Warning |

## Scoped suppressions

Recognize only standalone `//` line comments identified in compiler trivia
after a successful parse. A marker in a string, block comment, C header import,
or trailing comment attached to code has no effect. Before the marker, the
physical line may contain only indentation. Each directive names one rule by
its exact ID and can include a reason after ` -- `. Require a nonempty reason
if the separator is present. A reason is metadata.

```zov
// zovlint:ignore-next-line ZL005 -- intentional polling loop
while (poll()) {};
// zovlint:off ZL007 -- branches kept separate for a follow-up
if (flag) { return 1; } else { return 1; };
// zovlint:on ZL007
```

| Directive | Scope |
| --- | --- |
| `ignore-next-line ID` | The immediately following physical line, even if blank. |
| `off ID` | From the next physical line until a matching `on ID` line, exclusive. End of file without a match is an error. |
| `on ID` | Closes the currently open range for that ID in the same file. |

A finding is suppressed if the start byte of its primary span falls in a
matching scope. Count lines by LF, treating CRLF as one line ending; the
terminal newline does not create a following physical line. A zero-width
finding at EOF belongs to the final physical line. A multiline finding
belongs to the line containing its start, even if its end crosses a directive.
Treat the three directive names as reserved after the exact `zovlint:`
prefix. Other names under that prefix are malformed directives. A retired ID
uses the same deprecation policy as config, with no suppression effect.
Invalid directives prevent lint evaluation for that file. Settings resolve first, then suppression applies to both
warnings and errors. Scopes for different rules can overlap. Opening the
same rule twice, unmatched `on` or `off`, malformed standalone directives,
and `ignore-next-line` with no next line are source configuration errors.
There is no wildcard and directives cannot affect other files, compiler
diagnostics, or tool errors. Report directive errors on that file and
continue processing other files. When parsing fails, report the compiler
outcome and skip both lint rules and directive processing for that file.

## Validation cases

| Input | Expected outcome |
| --- | --- |
| Missing version in a selected TOML file, `version = "1"`, or `version = 2` | Config error |
| Duplicate key, unknown key, or `include = "src/*.zov"` | Config error |
| `root = "../other"` or pattern `"src/pre**fix.zov"` | Config error |
| `preset = "strict"`, `ZL999 = "off"`, or `ZL005 = "warn"` | Config error |
| Known retired ID `ZL001` after scanner cutover | Deprecation notice, no findings for that rule, as specified in the [catalog](rule-catalog.md) |
| Include and exclude both match a file found during traversal | Excluded |
| Same file named explicitly | Analyzed |
| Nested config has a different preset and invocation uses the outer config | Outer settings apply |
| Suppression followed by a blank line and then a finding | Finding remains visible |
| `off ZL005` followed by `on ZL006`, or an unknown ID in a directive | Source configuration error |
| Unknown directive name, missing ID, or empty reason after the separator | Source configuration error |
| Two different rules have open ranges | Each range closes independently |
| Finding starts before an off range and ends inside it | Finding remains visible |
| Last line is an ignore-next-line directive, with or without a final LF | Source configuration error |
| Marker in a string, block comment, or trailing comment | No lint suppression |
| Valid directive above a compiler error | No suppression of compiler diagnostics |

Release acceptance should cover this matrix, Windows path normalization, and
UTF-8 and CRLF physical-line boundaries. The flat prototype severity file is
a separate legacy format. Do not silently fall back to it when TOML fails.
