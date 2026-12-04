# zovlint

A standalone, read-only source linter for [Zov](https://github.com/entropiee12/zov).
It reports four source-style rules with stable diagnostic IDs, configurable
severity, and JSON Lines output. See [SPEC.md](SPEC.md) for the current CLI
contract and [ADR 0001](docs/adr/0001-analysis-pipeline.md) for the proposed
compiler-backed architecture.

## Install

With Zov 0.10.0 or newer and a C compiler installed:

```sh
git clone https://github.com/entropiee12/zovlint.git
cd zovlint
zov pkg install . --prefix "$HOME/.local"
zovlint --json path/to/file.zov
```

Add the prefix's `bin` directory to your PATH. Use MSYS2 MinGW64 with GCC
and coreutils to install from source on Windows.

CI builds and smoke-tests the installed and unpacked binaries on Linux and macOS
(x86_64 and ARM64) and Windows (x86_64). Version tags matching `zov.toml` run the
same matrix before publishing archives and SHA-256 checksums.

## License

[GPL-3.0-only](LICENSE). AI assisted with the implementation and tests.
