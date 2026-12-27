# Initial zovlint rule catalog

ZL001–ZL004 and ZL008–ZL011 are available. ZL005–ZL007 are the
[ENT-104 proposal](https://linear.app/entropiee/issue/ENT-104).
[SPEC.md](../SPEC.md) lists the available IDs, defaults and output contract.

## Checked rules

Enable these rules individually in a severity file or together with
`--semantic`. Each uses the [frontend adapter](adr/0001-analysis-pipeline.md)
to match compiler facts to exact source tokens. Repeated identical facts
contribute one finding. The linter skips a reference if generic instances
disagree on its type, binding, mutability or ownership.

| ID | Category | Report | Skip |
| --- | --- | --- | --- |
| ZL008 | Suspicious comparison | `if (n == n)`, `while (flag != flag)` | Different declarations or spellings, floats, fields, calls, compound conditions |
| ZL009 | Idiom | `if (ready == true)`, `while (ready != false)` | Inverted comparisons, non-booleans and subexpressions |
| ZL010 | Safety boundary | `let value = p!` for a nullable pointer binding | Prefix negation, union unwraps and recognized direct guards |
| ZL011 | Safety boundary | `address as *u8`, `address as nullable *u8` for an integer binding | Pointer-to-integer casts and other target types |

ZL008 and ZL009 require copyable scalar bindings in a complete `if` or
`while` condition. Only ZL009 supports an [automatic edit](fixes.md).
ZL010 recognizes an immediate `if (p == null) { return …; };` and simple
uses within `if (p != null)` or `while (p != null)`. Both operand orders
work. The guard must resolve to the same binding. The check looks back
at most 64 tokens and stops at calls, borrows, nested blocks and completed
assignments. It can flag code protected by a more distant guard.
ZL011 prompts the reader to verify the address. The compiler facts do
not establish validity, lifetime, ownership transfer or a leak.

## Taxonomy and defaults

| Category | What belongs here | Default policy |
| --- | --- | --- |
| Correctness | Evidence that code cannot do what its structure suggests | Warning for narrow, reliable findings |
| Suspicious constructs | Valid code that resembles an omission or copy/paste mistake | Warning with a conservative trigger |
| Idioms | Equivalent patterns with a clearer conventional expression | Off until the convention and equivalence are established |
| Maintainability | Repetition or complexity worth surfacing during review | Off for findings that commonly reflect deliberate choices |
| Safety boundaries | Risks at FFI, ownership, or other boundaries where compiler facts support a warning | Introduce case by case after semantic queries are available |

No initial rule defaults to error. Projects can configure severity per rule.
A compiler diagnostic takes precedence when it already reports the same
problem. Whitespace, indentation, and layout belong to zovfmt.

## Proposed syntax rules

All three consume validated facts from `zov syntax --view-v1` after a
terminal `OK`. They require no imports, type resolution, or ownership facts.
A compiler syntax rejection or an unavailable analysis produces no lint
findings for that file. These rules offer no automatic edits.

The implementation must use the original byte slices. For trivia checks,
whitespace means ASCII space, tab, CR, LF, vertical tab, or form feed.
Any other byte in a token gap makes the rule skip that candidate where
indicated. Compare and report half-open ranges. Deduplicate identical
findings before reporting.

| Rule | Primary range | Findings per construct |
| --- | --- | --- |
| ZL005 | Opening brace through closing brace, inclusive | One per qualifying body |
| ZL006 | First token of the first unreachable sibling | One per owning block |
| ZL007 | The four bytes of the `else` keyword | One per qualifying branch pair |

### ZL005 · Empty control-flow body

**Category:** Suspicious constructs. **Default:** Warning. Empty branches or
loops can signal a missing implementation. A comment inside the braces is
enough to document an intentional no-op for this rule.

**Trigger:** A `B` record for an if, else, while, or for body has zero
statements and only whitespace between its braces. Report the brace range.
The rule does not apply to an empty function or a match arm without a
corresponding control-flow body record.

| Case | Example |
| --- | --- |
| Reports | `if (flag) {};` |
| Clean | `if (flag) { return; };` |
| Clean, intentional | `while (poll()) { /* wait for completion */ };` |

**False positives:** A deliberate empty loop or a temporary stub without a
comment can still trigger. The check makes no claim that the condition is
side-effect-free or that the body can be removed.

### ZL006 · Statement after direct return

**Category:** Correctness. **Default:** Warning. A direct return makes
subsequent statements in that same block unreachable.

**Trigger:** Group `S` records by their owning block's opening byte and sort
each group by statement start. After the first direct-return record, report
the first later sibling only, on its leading token. Do not propagate
unreachability from nested returns or infer it from calls. If the compiler
already reports this unreachable statement, suppress the matching lint to
avoid duplicate output when those diagnostics are available to the runner.
A syntax-only run has no semantic diagnostics to deduplicate against. If
Zov's syntax view starts reporting this case itself, retire this lint or
narrow it before accepting the new compiler pin.

| Case | Example |
| --- | --- |
| Reports | `fn f() void = { return; let later = 1; };` |
| Clean | `fn f(flag: bool) void = { if (flag) { return; }; let later = 1; };` |

**False positives:** Intentionally retained dead code, such as generated code
or temporary debugging statements, may still warn. Calls that never return
and conditionally terminating branches need richer analysis and are outside
this rule.

### ZL007 · Identical braced if/else bodies

**Category:** Maintainability. **Default:** Off. Repeated bodies may be a
copy/paste error or a deliberate placeholder for separate behavior later.

**Trigger:** Use an `I` record to locate the two bodies. Compare their
nonempty sequences of interior `T` token bytes. Report the `else` keyword
when they match exactly. Skip pairs with comments inside either body because
the comments may document why the branches are distinct. Use token gaps to
detect that the gap contains more than whitespace. Empty bodies are handled
by ZL005. Else-if chains are outside this rule unless a nested if has its own
braced else with an `I` record.

| Case | Example |
| --- | --- |
| Reports when enabled | `if (flag) { return 1; } else { return 1; };` |
| Clean | `if (flag) { return 1; } else { return 2; };` |

**False positives:** Two cases can intentionally share an implementation.
The rule does not recommend dropping the condition or consolidating the
branches automatically, because evaluating the condition can have effects.

## Acceptance fixtures for the proposed rules

| Case | Expected findings |
| --- | --- |
| Empty body in each of if, braced else, while, and for | ZL005 on each body |
| Comment-only control-flow body, empty function, and nonempty body | No ZL005 |
| Two statements after a direct return | One ZL006 on the first unreachable sibling |
| A nested return followed by a statement in its parent block | No ZL006 in the parent |
| Identical nonempty braced branches with different whitespace | ZL007 when enabled |
| Different tokens, comment-bearing branches, or an outer else-if pair | No ZL007 for that pair |
| Identical empty braced branches with ZL007 enabled | ZL005 only |
| Terminal parse error after provisional block or statement records | No lint findings for that file |

Run fixtures with default severity and explicit overrides. Include a
UTF-8 comment and CRLF before a diagnostic to verify that ranges count
original bytes, and compare the final diagnostics across repeated runs.

## Later semantic rules

These ideas still need additional compiler facts. They have no assigned
IDs or defaults.

| Candidate | Required facts |
| --- | --- |
| Local shadows a nearby binding | Scope and symbol identity |
| Discarded result that is meaningful to callers | Resolved types, builtin or API intent, and existing compiler diagnostics |
| FFI ownership or lifetime boundary deserves review | Resolved foreign call, pointer provenance, and ownership facts |

ENT-10 and ENT-107 cover semantic rules and validated fixes. Prefer a compiler
error when the language already forbids the construct.

## ID compatibility

- IDs use `ZL` and a three-digit number. Categories are metadata, so changing
  a category does not change an ID. Assign a new ID if the rule starts
  describing a materially different problem.
- Reserve `ZL001`–`ZL004` permanently for the prototype's formatting rules.
  Keep these checks available for compatibility. Never give their IDs new meanings.
- After the first stable catalog, document changes to a rule's scope, severity,
  and defaults in release notes. Announce deprecations for at least one
  release before removal. Accept retired IDs during config migration with a
  deprecation notice and no lint findings. Truly unknown IDs remain config
  errors, subject to ENT-105's configuration contract.
