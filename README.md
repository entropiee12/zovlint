<p align="center">
  <a href="https://zov-lang.pages.dev/about/brand/">
    <img src="https://zov-lang.pages.dev/assets/zovi/black-transparent/zovi-black-transparent-64.png#gh-light-mode-only" alt="Zovi, the Zov mascot" width="48" />
    <img src="https://zov-lang.pages.dev/assets/zovi/white-transparent/zovi-white-transparent-64.png#gh-dark-mode-only" alt="Zovi, the Zov mascot" width="48" />
  </a>
</p>

# zovlint

A source linter written in [Zov](https://github.com/entropiee12/zov).
Check style by default, opt into semantic warnings, or apply a compiler-validated
simplification to a boolean condition.

## Install

Use a C compiler and the [Zov revision pinned in CI](.github/workflows/build.yml).
Keep the Zov executable available at runtime. The semantic checks and fixes
require its checked-reference protocol.

```sh
git clone https://github.com/entropiee12/zovlint.git
zov pkg install ./zovlint --prefix "$HOME/.local"
```

Add the prefix's `bin` directory to your `PATH`. On Windows, run the
source installation from MSYS2 MinGW64 with GCC and coreutils available.
The installed executable is `zovlint.exe` on Windows.

## Build

Build from the checkout with Zov on your PATH.

```sh
make
```

Pass `ZOV` to build with a specific compiler.

```sh
make ZOV=/path/to/zov
```

The executable is `target/zovlint` (`target/zovlint.exe` on Windows).

## Use

```sh
zovlint file.zov
zovlint --semantic --json file.zov
zovlint --config severity.conf --compiler /path/to/zov file.zov
zovlint --fix file.zov
```

Ordinary runs check four style rules without modifying files. Add
`--semantic` to flag self-comparisons, redundant boolean comparisons,
nullable-pointer unwraps and integer-to-pointer casts. The linter asks
the compiler for checked bindings and types. A rejected file produces
compiler diagnostics on stderr and no lint findings.

Only `--fix` writes files. For example, it can reduce `if (ready == true)`
to `if (ready)` after verifying that `ready` is a boolean and checking the
complete candidate again. Use it on standalone files while no other
process is editing them. Files with imports remain advisory. See
[validated fixes](docs/fixes.md) for the write limits and
[the specification](SPEC.md) for flags, byte ranges and exit codes.

## Configuration

The optional flat severity file accepts `off`, `warning` and `error`.
Set additional rules individually or override the warnings enabled by
`--semantic`. An error-level finding sets exit status 1. A tool or input
failure sets status 2.

```text
ZL001 = error
ZL003 = off
ZL008 = error
ZL009 = warning
```

The [rule catalog](docs/rule-catalog.md) distinguishes shipped checks from
proposals. [Project configuration](docs/configuration.md) describes a
future TOML interface.

## Tests

| Check | Command |
| --- | --- |
| Style, semantic, edit-planning and publication tests | `make test` |
| Standard library lint pass | `./target/zovlint --json ../zov/lib/std/*.zov` |

For the library check, clone this repository beside the Zov compiler repository.

Pull requests run the five-platform matrix using a pinned compiler.
Each job exercises the installed linter, checks the standard library and
tests the unpacked binary. The required check also covers installation
through the native package manager.

Version tags matching `zov.toml` run the same matrix before publishing the
archives, matching source, and SHA-256 checksums on the
[releases page](https://github.com/entropiee12/zovlint/releases).

See the [verification and release acceptance plan](docs/verification.md)
for compiler-backed tests, benchmarking, and rollout gates.

## AI usage

AI assisted with the initial design and implementation under maintainer direction.

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution and pull request standards.

## License

The linter is licensed under [GPL-3.0-only](LICENSE). See [LICENSING.md](LICENSING.md) for component scope and third-party notices.

[Zovi brand guide](https://zov-lang.pages.dev/about/brand/)
