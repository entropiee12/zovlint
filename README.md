<p align="center">
  <a href="https://zov-lang.pages.dev/about/brand/">
    <img src="https://zov-lang.pages.dev/assets/zovi/black-transparent/zovi-black-transparent-64.png#gh-light-mode-only" alt="Zovi, the Zov mascot" width="48" />
    <img src="https://zov-lang.pages.dev/assets/zovi/white-transparent/zovi-white-transparent-64.png#gh-dark-mode-only" alt="Zovi, the Zov mascot" width="48" />
  </a>
</p>

# zovlint

Early-stage source linter, written in [Zov](https://github.com/entropiee12/zov).
See the [specification](SPEC.md).

## Install

To build and install from a local checkout with Zov 0.10.0 or newer and a C compiler:

```sh
git clone https://github.com/entropiee12/zovlint.git
zov pkg install ./zovlint --prefix "$HOME/.local"
```

Add the prefix's `bin` directory to your `PATH`. On Windows, run the
source installation from MSYS2 MinGW64 with GCC and coreutils available.
The installed executable is `zovlint.exe` on Windows.

## Build

From the checkout, with Zov 0.10.0 or newer installed, run:

```sh
make
```

To select a compiler that is not on `PATH`:

```sh
make ZOV=/path/to/zov
```

The executable is `target/zovlint` (`target/zovlint.exe` on Windows).

## Use

```sh
./target/zovlint file.zov
./target/zovlint --json file.zov
./target/zovlint --config severity.conf file.zov
./target/zovlint --compiler /path/to/zov file.zov
```

| Input or mode | Behavior |
| --- | --- |
| Explicit files | Lint one or more files without changing them. |
| `--json` | Write one JSON object per finding to stdout. |
| `--config PATH` | Read severity overrides from the selected file. |
| `--compiler PATH` | Select the Zov compiler used for syntax analysis. Defaults to `ZOV` or `zov` on `PATH`. |

The linter checks four source-style rules. It uses `zov syntax --view-v2` to tokenize and validate each file before reporting linter findings. Set `ZOV` or pass `--compiler PATH` to select the compiler. A compiler syntax error is reported as an analysis failure, and that file produces no style findings. Warnings alone exit with status 0.
See the [specification](SPEC.md) for rule IDs, diagnostic fields, and exit codes.

## Configuration

All rules default to `warning`. Pass a severity file with `--config PATH`
to set individual rules to `off`, `warning`, or `error`:

```text
ZL001 = error
ZL003 = off
```

The flat severity file is the current interface. See the
[configuration and suppression design](docs/configuration.md) for the planned
`zovlint.toml` format, the [analysis pipeline](docs/adr/0001-analysis-pipeline.md)
for compiler frontend integration, and the [rule catalog](docs/rule-catalog.md)
for the planned compiler-backed rules.

See the [conservative fixes design](docs/fixes.md) for the planned edit
validation and semantic lint boundaries.

## Tests

| Check | Command |
| --- | --- |
| Smoke tests | `make test` |
| Standard library lint pass | `./target/zovlint --json ../zov/lib/std/*.zov` |

For the library check, clone this repository beside the Zov compiler repository.

Pull requests run the five-platform matrix using a pinned compiler.
Each job tests package installation, lints the standard library, and checks
the unpacked binary. The `Linter CI` check passes after all five jobs succeed.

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
