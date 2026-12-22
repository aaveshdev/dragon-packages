# Security

Please report a vulnerable or malicious package privately, using "Report a vulnerability" on this
repository's Security tab, not a public issue.

A confirmed bad version is withdrawn with the `yank` workflow. Yanking stops new installs but does
not change projects that already locked it, so also publish a fixed version and tell users.

## What Dragon checks, and what it doesn't

- `dragon add` and `dragon install` verify that the downloaded files match the Git tree hash in
  `dragon.lock`. Nothing from a package is executed during installation.
- Projects cannot redirect Dragon to another registry, and a lock file is only accepted when the
  registry's index lists the same versions and hashes.
- Builds use the cached copy under `~/.dragon`. They do not re-hash it; `dragon install` does.
- Package code runs with your application's permissions, and native code is compiled into your app.
  Review is by people and can miss things.
- Gradle and NuGet dependencies are pinned by version and downloaded from their own repositories.
  Their contents are not covered by the hashes here.
- Trust in the registry is trust in this repository: keep branch protection on and use two-factor
  authentication on maintainer accounts.
