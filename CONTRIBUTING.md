# Contributing to zovlint

Read the [README](README.md) for setup. Create a topic branch from `main`
and send changes through a pull request. Keep each change focused and add a
regression case when changing lint behavior.

## Verification

- Run `make test` with the compiler revision pinned in
  [build.yml](.github/workflows/build.yml). Set `ZOV=/path/to/zov` if needed.
- For installer or archive changes, follow the platform workflow and run
  [check-platform.sh](tools/check-platform.sh) against a compiler checkout
  at `compiler/`.
- Before opening or updating a pull request, run the compiler checkout's
  shared `pr_ready.py`. If the CI pin predates the script, use a current
  compiler checkout for that check and record both revisions.

In the PR, link the relevant issue and record the checks you ran, the
compiler revision, the platforms tested, and any failures or gaps. Disclose
material AI assistance. Keep local paths, build output, and credentials out
of commits.
## GitHub releases

Use this order for each GitHub release description: link to the full version changelog in `entropiee12/zov-docs` first; list the included commits next, each as a shortened linked hash and commit subject only; finish with a `Thanks` list of contributor GitHub usernames only. Do not describe individual contributions or repeat the changelog. Keep the full release breakdown in the documentation changelog.

## Optional Codex support

Codex agent roles and skills are optional and do not replace this repository's normal build or review process. See the [ZOV Codex setup guide](https://github.com/entropiee12/zov/blob/master/docs/codex/README.md)
for setup and usage.
