# zovlint 0.1

Run `zovlint [--json] [--semantic] [--fix] [--config PATH] [--compiler PATH] FILE ...`.
Pass explicit files and use `--` before filenames that start with a dash.
Default linting is read-only. Only `--fix` requests writes.

## Compiler

Use the [compiler revision in CI](.github/workflows/build.yml) for all features.
Choose it with `--compiler PATH`, the `ZOV` environment variable, or `zov` on
`PATH`, in that order. The compiler runs in the caller's working directory
with its existing environment. Supply any include paths required by the
source. The linter never installs dependencies or executes the input program.

All files go through `zov syntax --view-v3 --input FILE`. Enabling any
semantic rule also runs `zov --check --test --analysis-v1 FILE`. Test mode
allows standalone modules without an entry point. Syntax-only runs need
no semantic provider. A missing provider, invalid report, changed source
or compiler failure stops analysis of that file. Compiler errors stay on
stderr and the file produces no lint findings.

Each input is limited to 4 MiB and 250,000 tokens. The compiler enforces
the nesting limit. The linter allows 30 seconds and 64 MiB of report data
per compiler process.

## Rules

| ID | Default | Trigger and range |
| --- | --- | --- |
| ZL001 | warning | First tab in a line's indentation |
| ZL002 | warning | Trailing spaces and tabs before LF, CRLF or EOF |
| ZL003 | warning | Missing final newline in a nonempty file, at EOF |
| ZL004 | warning | Missing space between `if`, `while`, `for` or `match` and `(`, at the parenthesis |
| ZL008 | off | A boolean or integer binding compared with itself in a direct condition, on `==` or `!=` |
| ZL009 | off | A boolean binding compared with `== true` or `!= false` in a direct condition, on the operator |
| ZL010 | off | Explicit unwrap of a named nullable pointer, on the postfix `!` |
| ZL011 | off | Explicit cast of a named integer to a raw or nullable pointer, on `as` |

The first three rules inspect physical lines, including comments. ZL004
uses compiler tokens and skips quoted text, comments and C header names.
ZL005–ZL007 remain reserved for the proposed syntax rules.

A direct condition is the entire expression between the parentheses of
an `if` or `while`. ZL008 excludes floating-point comparisons because NaN
can compare unequal to itself. ZL010 recognizes the first direct use after
a matching null guard with a single return, or a short straight-line use
inside `if (p != null)` or `while (p != null)`.
The two pointer rules flag sites for review. They cannot prove a null value,
invalid address or ownership violation. See the [rule catalog](docs/rule-catalog.md).

## Configuration

`--semantic` and `--fix` enable ZL008–ZL011 at warning level. Overrides in
`--config PATH` take precedence in any argument order. To check one extra
rule, enable it in the file without passing either flag. A severity alone
never grants permission to write.

```text
# Fail on self-comparisons and keep boolean suggestions advisory.
ZL008 = error
ZL009 = warning
ZL010 = off
```

Use one `off`, `warning` or `error` assignment per ID. Blank lines and
full-line comments beginning with `#` are allowed. Unknown IDs, duplicate
assignments and invalid values fail before any input is processed.

## Validated fixes

Use `--fix` only on files you own in an exclusive editing session. Keep the
compiler and its environment stable throughout the operation. ZL009 can
remove a positive comparison from a standalone `.zov` file, leaving the
same checked boolean variable. Only spaces or tabs may separate the three
tokens. Comments or newlines inside the removal keep it advisory.

Files with imports, recognized generated headers or dependency paths keep
their findings and are left alone. Links, multiple hard links, nonregular
files, invalid UTF-8 and unsupported write conditions cannot be published.
The complete candidate must parse, type-check, pass borrow checking, retain
the unaffected token and binding facts, and reproduce all unrelated findings
at the mapped positions. See [validation and publication](docs/fixes.md).

Publication is atomic per file. Earlier successful files stay committed if
a later file fails. Successful edits are summarized on stderr. Findings and
exit status describe the final bytes of each successfully processed file.

## Output and status

Human-readable findings go to stdout. With `--json`, each line is one JSON
object containing `version` (1), `path`, `id`, `severity`, `message`,
one-based `line` and byte `column`, and a half-open zero-based byte range
`start` to `end`. Missing whitespace uses a zero-width range. Byte offsets
include CRLF and preserve the original encoding. Errors go to stderr.

| Exit | Meaning |
| --- | --- |
| 0 | No error-level findings |
| 1 | At least one remaining error-level finding |
| 2 | Usage, configuration, input, compiler, validation or publication failure |

File failures take precedence over findings and do not stop later files.
Run `make test ZOV=/path/to/zov` to exercise all three modes.
