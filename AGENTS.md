# zovlint agent guide

- Read [SPEC.md](SPEC.md) for current behavior. The documents under
  [docs/](docs/) describe planned compiler-backed behavior. Keep the
  documentation clear about which features are available.
- Keep lint rules and reporting in Zov. Use the compiler as the syntax
  authority when moving beyond the bootstrap scanner. Keep any platform
  adapters narrow.
- Preserve published rule IDs, diagnostic byte ranges, and exit codes.
  Keep linting read-only. Add regression coverage when a behavior change
  could otherwise go undetected.
- Follow [CONTRIBUTING.md](CONTRIBUTING.md) for the pinned compiler, smoke
  tests, and shared `pr_ready.py`. Record the checks that ran and keep
  generated files out of commits.
- Target `main` through a pull request and credit material AI assistance.

## AI co-author trailers

When Claude Code, Codex, or ChatGPT Work materially contributes to a new commit, include that platform’s official `Co-authored-by` trailer exactly once. For Codex, including work through ChatGPT Work, use `Co-authored-by: Codex <noreply@openai.com>`. For Claude Code, use its built-in trailer. Use another platform’s trailer only when its official identity is verified; otherwise omit it. Never invent a trailer or backfill an earlier commit. This does not replace the required pull request disclosure of material AI assistance and human verification.
