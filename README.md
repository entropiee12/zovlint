# zovlint

[![CI](https://github.com/entropiee12/zovlint/actions/workflows/linter.yml/badge.svg?branch=main)](https://github.com/entropiee12/zovlint/actions/workflows/linter.yml)

An experimental, read-only source linter written in [Zov](https://github.com/entropiee12/zov).
The current prototype ships four source-style checks with stable rule IDs,
configurable severity, and JSON Lines diagnostics.

## Install

With Zov 0.10.0 or newer and a C compiler installed:

```sh
git clone https://github.com/entropiee12/zovlint.git
cd zovlint
zov pkg install . --prefix "$HOME/.local"
```

Add the prefix's `bin` directory to your PATH. Use MSYS2 MinGW64 with GCC
and coreutils to install from source on Windows.

## Use

```sh
zovlint path/to/file.zov
zovlint --json path/to/file.zov
zovlint --config severity.conf path/to/file.zov
```

The current CLI takes explicit files. To make an indentation finding fail
the command, put `ZL001 = error` in `severity.conf`. Warnings alone exit
with status 0. See [SPEC.md](SPEC.md) for the current rules, config file
format, output fields, and exit codes.

## Build and test

```sh
make
make test
```

Use `make ZOV=/path/to/zov` to select a local compiler. The executable is
`target/zovlint` (`target/zovlint.exe` on Windows). See
[CONTRIBUTING.md](CONTRIBUTING.md) for the compiler pin and PR checks.

## CI and releases

CI checks source installation, the standard library lint pass, and the
unpacked binary on Linux and macOS (x86_64 and ARM64) and Windows
(x86_64). Version tags matching `zov.toml` run that matrix before publishing
archives and SHA-256 checksums on the [releases page](https://github.com/entropiee12/zovlint/releases).

## Design

- [Compiler-backed analysis](docs/adr/0001-analysis-pipeline.md)
- [Proposed rule catalog](docs/rule-catalog.md)
- [Project configuration and suppressions](docs/configuration.md)

These designs are follow-up work. The current linter uses its bootstrap
scanner and severity file.

## License

[GPL-3.0-only](LICENSE). See [LICENSING.md](LICENSING.md) for scope.
AI assisted with the implementation and tests.
