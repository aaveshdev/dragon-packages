# Package format

## package.json

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | Same as the folder. `^[a-z][a-z0-9_]{1,39}$` |
| `version` | yes | `MAJOR.MINOR.PATCH` |
| `description` | yes | 10 to 300 characters |
| `license` | yes | SPDX identifier with a `LICENSE` file, or `UNLICENSED` |
| `maintainers` | yes | GitHub user names |
| `platforms` | yes | `android`, `ios`, `windows`, `linux`, `macos` |
| `main` | yes | A `.dgn` file under `lib/` |
| `dependencies` | no | `{"other": "^1.2.0"}`, packages of this registry only |
| `keywords`, `repository`, `dragon` | no | Information only |
| `android`, `ios`, `windows`, `linux` | no | Native settings, below |

A requirement `^1.2.0` (or `1.2.0`) means at least 1.2.0 and below 2.0.0.

## Native code

| Platform | Sources | Settings |
|---|---|---|
| Android | `native/android/kotlin/**.kt`, `native/android/assets/`, `native/android/manifest.xml` | `plugin`, `permissions`, `gradle`, `manifest` |
| iOS | `native/ios/swift/**.swift` | `plugin`, `infoPlist`, `xcframeworks` |
| Windows | `native/windows/cs/**.cs` | `plugin`, `nuget` |
| Linux | `native/linux/c/**.c, .h` | `plugin`, `pkgConfig`, `ldflags` |

- `plugin` is the class the app host creates.
- `gradle` entries are `group:artifact:exact-version`; `nuget` entries are `Name:exact-version`.
- `ldflags` accepts `-l<library>` only.
- `xcframeworks` names frameworks the application supplies; a package cannot ship them.

## Index (the `index` branch)

`index/<name>.json`, written only by the release workflow:

```json
{
  "name": "mylib",
  "description": "What it does",
  "versions": {
    "1.0.0": {
      "commit": "<40 hex>",
      "tree": "<git tree of packages/mylib at that commit>",
      "dependencies": {},
      "platforms": ["linux"],
      "yanked": false
    }
  }
}
```

## dragon.lock

```json
{
  "lockVersion": 1,
  "registry": "https://github.com/aaveshdev/dragon-packages",
  "packages": { "mylib": { "version": "1.0.0", "commit": "...", "tree": "...", "dependencies": {} } }
}
```
