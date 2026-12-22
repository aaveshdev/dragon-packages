# Contributing a package

## New package

1. Fork and create `packages/<name>/`:

   ```
   packages/<name>/
     package.json
     README.md
     CHANGELOG.md
     lib/<name>.dgn
     test/<something>_test.dgn
     native/...            only if needed
   ```

2. Write at least one test. A test is a Dragon program that imports the package and prints `ok` as
   its last step only when everything it checked worked.

   ```dragon
   import "package:mylib" as mylib

   func main() {
       if mylib.double(2) == 4 {
           showln("ok")
       }
   }
   main()
   ```

3. Check it locally:

   ```sh
   python3 tools/registry.py validate <name>
   python3 tools/registry.py test <name> --dragon /path/to/dragon
   ```

4. Open a pull request. Put your GitHub name in `maintainers`.

## New version

Change the code, raise `version` in `package.json`, add a `## <version>` section to `CHANGELOG.md`.
A published version is never changed. Only the package's maintainers (or registry admins) may
update it.

- Patch (1.0.x): fixes only.
- Minor (1.x.0): additions that keep existing code working.
- Major (x.0.0): anything that can break existing code. While the major number is 0, a minor bump counts as breaking.

## Review

Automated checks catch format and packaging mistakes. They do not prove that code is safe. A
reviewer reads every change, with extra care for native code, permissions, third-party
dependencies and anything that starts programs or talks to the network.

## Not accepted

Binaries, archives, build scripts, symbolic links, unpinned dependencies, code you do not have the
right to publish, and names that imitate existing packages.
