# Dragon packages

Packages for the Dragon language. The source of every package is in this repository, native Kotlin,
Swift, C# and C included, and changes come in through pull requests.

## Use a package

```sh
dragon search
dragon add dragon_game            # newest release
dragon add dragon_web@1.0.0       # a specific minimum version
dragon install                    # after cloning a project
dragon install --frozen           # in CI: fail if dragon.lock is out of date
dragon update                     # newest compatible releases
dragon remove dragon_web
```

This registry is built into Dragon, so there is nothing to configure. To test against a copy, set
`DRAGON_REGISTRY`; Dragon prints a warning while it is set.

```dragon
import "package:dragon_game" as *
```

Git must be installed. Commit both `package.json` and `dragon.lock`.

## Packages

| Package | Platforms | Native code |
|---|---|---|
| dragon_audio | Android, iOS, Windows | Kotlin, Swift, C# |
| dragon_web | Android, iOS, Windows | Kotlin, Swift, C# |
| dragon_game | Android, iOS, Windows, Linux, macOS | none |
| dragon_sketch | Android, iOS, Windows, Linux | none |
| dragon_sqlite | iOS, Windows, Linux, macOS | none |
| dragon_net | Linux, Windows, macOS | none |

## Add or change a package

Open a pull request. See [CONTRIBUTING.md](CONTRIBUTING.md). The format is described in
[docs/format.md](docs/format.md).

## How it works

```
pull request -> rules check, tests, Android and iOS builds -> review -> merge
merge        -> release: the `index` branch gets name, version, commit and tree hash
dragon add   -> reads `index`, fetches that commit, verifies the tree hash, writes dragon.lock
```

Versions are chosen by minimal version selection: you get the lowest version that satisfies every
requirement, so a new release never enters your build until you ask for it.

## Setting up the registry

Once, by the repository owner:

1. Create the GitHub repository `aaveshdev/dragon-packages`.
2. Commit these files and push them to `main`.
3. Settings, Secrets and variables, Actions, Variables: set `DRAGON_COMPILER_REPOSITORY`
   (for example `you/dragon`) and `DRAGON_COMPILER_REF` (a tag or commit). That repository must be
   public and hold the compiler tree with its `dragon` and `dragon.exe` binaries.
4. Settings, Rules: protect `main`. Require a pull request, review from code owners, and the checks
   `registry rules` and `packages build and pass`, with branches up to date before merging. Block force pushes and deletion.
5. Protect the `index` branch so that only GitHub Actions can push to it, and block force pushes.
6. Settings, Actions: require approval before workflows from first-time contributors run.
7. Run the `release` workflow once from the Actions tab to publish the initial packages.
