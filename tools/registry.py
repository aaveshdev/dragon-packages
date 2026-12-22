#!/usr/bin/env python3
"""Checks and publishes the packages in this registry. Standard library only.

  validate [name...]                    check package folders against the rules
  pr-check --base DIR --head DIR --index DIR --author LOGIN
                                        everything a pull request must satisfy
  release --index DIR --commit SHA      record new versions in the index
  yank NAME VERSION --index DIR         withdraw a version from new installs
  test NAME... --dragon PATH            run a package's test programs
  sample NAME... --out DIR              write an app that uses the packages (for mobile builds)
  changed --since SHA                   list packages changed since a commit, as JSON
  init --owner LOGIN                    put the registry owner in ADMINS, CODEOWNERS and manifests

pr-check is run from the base branch's copy of this file, so a pull request cannot relax its own checks.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = re.compile(r'[a-z][a-z0-9_]{1,39}\Z')
VERSION = re.compile(r'(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})\Z')
LOGIN = re.compile(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})\Z')
RESERVED = {'dragon', 'std', 'core', 'json', 'math', 'net', 'os', 'file', 'sqlite', 'ui', 'test', 'index', 'registry'}
TOP = {'package.json', 'README.md', 'CHANGELOG.md', 'LICENSE', 'lib', 'native', 'test', 'example', 'assets', 'docs'}
MANIFEST = {'name', 'version', 'description', 'main', 'license', 'maintainers', 'platforms', 'dependencies',
            'repository', 'keywords', 'dragon', 'android', 'ios', 'windows', 'linux'}
PLATFORMS = {'android', 'ios', 'windows', 'linux', 'macos'}
SECTIONS = {'android': {'plugin', 'permissions', 'gradle', 'manifest'}, 'ios': {'plugin', 'infoPlist', 'xcframeworks'},
            'windows': {'plugin', 'nuget'}, 'linux': {'plugin', 'pkgConfig', 'ldflags'}}
SOURCES = {'android': ('kotlin', {'.kt'}), 'ios': ('swift', {'.swift'}), 'windows': ('cs', {'.cs'}), 'linux': ('c', {'.c', '.h'})}
BINARY = {'.so', '.a', '.o', '.obj', '.dll', '.dylib', '.lib', '.exe', '.jar', '.aar', '.class', '.dex', '.apk', '.ipa',
          '.zip', '.tar', '.gz', '.xz', '.7z', '.nupkg', '.wasm', '.bin'}
SCRIPTS = {'.sh', '.bash', '.bat', '.cmd', '.ps1', '.py', '.rb', '.js', '.gradle', '.kts', '.podspec', '.mk', '.cmake', '.pro'}
SAFE_PERMISSIONS = {'android.permission.INTERNET', 'android.permission.ACCESS_NETWORK_STATE', 'android.permission.VIBRATE'}
FILE_LIMIT, PACKAGE_LIMIT = 2 * 1024 * 1024, 10 * 1024 * 1024


class Report:
    def __init__(self):
        self.errors, self.review = [], []

    def error(self, where, text):
        self.errors.append(f'{where}: {text}')

    def note(self, where, text):
        self.review.append(f'{where}: {text}')

    def finish(self):
        lines = []
        if self.errors:
            lines += ['## Failed checks', ''] + [f'- {e}' for e in self.errors] + ['']
        if self.review:
            lines += ['## A reviewer must look at these', ''] + [f'- {e}' for e in self.review] + ['']
        if not lines:
            lines = ['All checks passed.']
        text = '\n'.join(lines)
        print(text)
        summary = os.environ.get('GITHUB_STEP_SUMMARY')
        if summary:
            with open(summary, 'a', encoding='utf-8') as out:
                out.write(text + '\n')
        return 1 if self.errors else 0


def load(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError('not a JSON object')
    return data


def version_key(text):
    return tuple(int(x) for x in text.split('.'))


def index_entry(index, name):
    path = Path(index) / f'{name}.json' if index else None
    return load(path) if path and path.is_file() else None


def files_of(folder):
    """Every file under a package, without following links."""
    for directory, names, filenames in os.walk(folder):
        for item in names[:]:
            if os.path.islink(os.path.join(directory, item)):
                yield Path(directory, item)
                names.remove(item)
        for item in filenames:
            yield Path(directory, item)


def strings(value):
    return isinstance(value, list) and all(isinstance(x, str) for x in value)


def check_native(report, name, folder, manifest):
    for platform, allowed in SECTIONS.items():
        section = manifest.get(platform)
        language, extensions = SOURCES[platform]
        source = folder / 'native' / platform
        if section is None:
            if source.exists():
                report.error(name, f'native/{platform} exists but package.json has no "{platform}" section')
            continue
        if not isinstance(section, dict):
            report.error(name, f'"{platform}" must be an object')
            continue
        for key in section.keys() - allowed:
            report.error(name, f'"{platform}.{key}" is not a supported setting')
        plugin = section.get('plugin')
        if plugin is not None:
            if not isinstance(plugin, str) or not re.fullmatch(r'[A-Za-z_]\w*(\.[A-Za-z_]\w*)*', plugin):
                report.error(name, f'"{platform}.plugin" is not a class name')
            elif not any((source / language).rglob('*' + e) for e in extensions):
                report.error(name, f'"{platform}.plugin" is set but native/{platform}/{language} has no source')
        if source.is_dir():
            for path in files_of(source):
                part = path.relative_to(source).parts
                if part[0] == language and path.suffix in extensions:
                    continue
                if platform == 'android' and (part[0] == 'assets' or part == ('manifest.xml',)):
                    continue
                report.error(name, f'unexpected file native/{platform}/{"/".join(part)}')
    android = manifest.get('android') if isinstance(manifest.get('android'), dict) else {}
    for permission in android.get('permissions', []):
        value = permission.get('name') if isinstance(permission, dict) else permission
        if not isinstance(value, str) or not re.fullmatch(r'[\w.]+', value):
            report.error(name, f'invalid Android permission {value!r}')
        elif value not in SAFE_PERMISSIONS:
            report.note(name, f'asks for Android permission {value}')
    for line in android.get('gradle', []):
        match = re.fullmatch(r'(?:implementation\(")?([\w.-]+:[\w.-]+:[\w.-]+)(?:"\))?', line if isinstance(line, str) else '')
        if not match or match[1].endswith('SNAPSHOT'):
            report.error(name, f'Gradle dependency must be group:artifact:exact-version, got {line!r}')
        else:
            report.note(name, f'adds the Gradle dependency {match[1]}')
    if android.get('manifest') is not None:
        relative = str(android['manifest'])
        path = folder / relative
        if relative != 'native/android/manifest.xml' or not path.is_file():
            report.error(name, '"android.manifest" must be native/android/manifest.xml')
        else:
            text = path.read_text(encoding='utf-8', errors='replace')
            if any(bad in text for bad in ('<!', '<?', '</application', '</manifest')):
                report.error(name, 'the Android manifest fragment may only hold elements placed inside <application>')
            report.note(name, 'adds components to the Android manifest' +
                        (' (at least one is exported to other apps)' if 'exported="true"' in text else ''))
    windows = manifest.get('windows') if isinstance(manifest.get('windows'), dict) else {}
    for reference in windows.get('nuget', []):
        if not isinstance(reference, str) or not re.fullmatch(r'[\w.-]+:\d+(\.\d+){1,3}(-[\w.]+)?', reference):
            report.error(name, f'NuGet reference must be Name:exact-version, got {reference!r}')
        else:
            report.note(name, f'adds the NuGet package {reference}')
    linux = manifest.get('linux') if isinstance(manifest.get('linux'), dict) else {}
    for flag in linux.get('ldflags', []):
        if not isinstance(flag, str) or not re.fullmatch(r'-l[\w+.-]+', flag):
            report.error(name, f'only -l<library> linker flags are allowed, got {flag!r}')
    for item in linux.get('pkgConfig', []):
        if not isinstance(item, str) or not re.fullmatch(r'[A-Za-z0-9][\w+.-]*', item):
            report.error(name, f'invalid pkg-config name {item!r}')


def check_package(report, folder, known):
    """Rules one package folder must satisfy. `known` maps every name to the versions that exist or will exist."""
    name = folder.name
    if folder.is_symlink() or not NAME.match(name):
        report.error(name, 'folder name must be lower case letters, digits and "_", starting with a letter')
        return None
    if name in RESERVED:
        report.error(name, 'this name is reserved')
    try:
        manifest = load(folder / 'package.json')
    except (OSError, ValueError) as problem:
        report.error(name, f'package.json cannot be read: {problem}')
        return None
    links = [p.relative_to(folder) for p in files_of(folder) if p.is_symlink()]
    if links:
        report.error(name, f'symbolic links are not allowed: {links[0]}')
        return None
    total = 0
    for path in files_of(folder):
        relative = path.relative_to(folder)
        size = path.stat().st_size
        total += size
        if size > FILE_LIMIT:
            report.error(name, f'{relative} is larger than 2 MB')
        if path.suffix.lower() in BINARY:
            report.error(name, f'binary or archive files are not allowed: {relative}')
        if path.suffix.lower() in SCRIPTS or path.name in ('Makefile', 'gradlew'):
            report.error(name, f'build scripts are not allowed: {relative}')
        if any(c in str(relative) for c in '"$`%!\n') or any(p.startswith('.') for p in relative.parts):
            report.error(name, f'file name not allowed: {relative}')
        if path.suffix == '.dgn':
            text = path.read_text(encoding='utf-8', errors='replace')
            for pattern, meaning in ((r'\bos\.(system|run_image|run_capture)\b', 'runs other programs'),
                                     (r'^\s*import\s+"?(ffi|c)\b', 'calls native functions directly')):
                if re.search(pattern, text, re.M):
                    report.note(name, f'{relative} {meaning}')
    if total > PACKAGE_LIMIT:
        report.error(name, 'package is larger than 10 MB')
    for item in folder.iterdir():
        if item.name not in TOP:
            report.error(name, f'unexpected entry at the top of the package: {item.name}')
    for key in manifest.keys() - MANIFEST:
        report.error(name, f'unknown package.json field "{key}"')
    if manifest.get('name') != name:
        report.error(name, 'package.json "name" must equal the folder name')
    version = manifest.get('version')
    if not isinstance(version, str) or not VERSION.match(version):
        report.error(name, '"version" must be MAJOR.MINOR.PATCH')
        return None
    description = manifest.get('description')
    if not isinstance(description, str) or not 10 <= len(description) <= 300:
        report.error(name, '"description" must be 10 to 300 characters')
    if not isinstance(manifest.get('license'), str) or not manifest['license'].strip():
        report.error(name, '"license" is required (an SPDX identifier, or UNLICENSED)')
    elif manifest['license'] != 'UNLICENSED' and not (folder / 'LICENSE').is_file():
        report.error(name, 'add a LICENSE file')
    maintainers = manifest.get('maintainers')
    if not strings(maintainers) or not maintainers or not all(LOGIN.match(m) for m in maintainers):
        report.error(name, '"maintainers" must list at least one GitHub user name')
    platforms = manifest.get('platforms')
    if not strings(platforms) or not platforms or not set(platforms) <= PLATFORMS:
        report.error(name, f'"platforms" must list some of {", ".join(sorted(PLATFORMS))}')
    main = manifest.get('main')
    if not isinstance(main, str) or not re.fullmatch(r'lib/[\w/]+\.dgn', main) or not (folder / main).is_file():
        report.error(name, '"main" must name an existing .dgn file under lib/')
    for required in ('README.md', 'CHANGELOG.md'):
        if not (folder / required).is_file():
            report.error(name, f'{required} is missing')
    changelog = folder / 'CHANGELOG.md'
    if changelog.is_file() and not re.search(rf'^## {re.escape(version)}\b', changelog.read_text(encoding='utf-8'), re.M):
        report.error(name, f'CHANGELOG.md needs a "## {version}" section')
    if not list((folder / 'test').glob('*.dgn')):
        report.error(name, 'add at least one test program in test/')
    dependencies = manifest.get('dependencies', {})
    if not isinstance(dependencies, dict):
        report.error(name, '"dependencies" must be an object')
        dependencies = {}
    for other, wanted in dependencies.items():
        if not isinstance(wanted, str) or not VERSION.match(wanted.removeprefix('^')):
            report.error(name, f'dependency {other} needs a version such as "^1.2.0" (path dependencies cannot be published)')
        elif other == name or wanted.removeprefix('^') not in known.get(other, ()):
            report.error(name, f'dependency {other} {wanted} is not in the registry')
    check_native(report, name, folder, manifest)
    return manifest


def known_versions(packages, index):
    known = {}
    if index:
        for path in Path(index).glob('*.json'):
            known[path.stem] = set(load(path)['versions'])
    for folder in Path(packages).iterdir():
        try:
            known.setdefault(folder.name, set()).add(load(folder / 'package.json')['version'])
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return known


def add_fetched_index(known):
    """Without --index, take published versions from the already fetched index branch, if there is one."""
    try:
        for path in git(ROOT, 'ls-tree', '--name-only', 'origin/index', 'index/').splitlines():
            entry = json.loads(git(ROOT, 'show', f'origin/index:{path}'))
            known.setdefault(Path(path).stem, set()).update(entry['versions'])
    except (OSError, subprocess.CalledProcessError):
        pass


def snapshot(folder):
    """Relative path -> (bytes, executable bit) for comparing two checkouts."""
    out = {}
    if folder.is_dir():
        for path in files_of(folder):
            key = path.relative_to(folder).as_posix()
            out[key] = ('link', os.readlink(path)) if path.is_symlink() else (path.read_bytes(), os.access(path, os.X_OK))
    return out


def changed_packages(base, head):
    names = {p.name for side in (base, head) if (side / 'packages').is_dir() for p in (side / 'packages').iterdir()}
    return sorted(n for n in names if snapshot(base / 'packages' / n) != snapshot(head / 'packages' / n))


def outside_changes(base, head):
    def rest(side):
        return {k: v for k, v in snapshot(side).items()
                if k != '.git' and not k.startswith(('packages/', '.git/')) and '__pycache__' not in k}
    a, b = rest(base), rest(head)
    return sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))


def squash(name):
    return name.replace('_', '')


def one_edit_apart(a, b):
    if abs(len(a) - len(b)) > 1 or a == b:
        return False
    i = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))
    swapped = len(a) == len(b) and a[i + 2:] == b[i + 2:] and a[i:i + 2] == b[i:i + 2][::-1]
    return swapped or a[i + (len(a) >= len(b)):] == b[i + (len(b) >= len(a)):]


def pr_check(base, head, index, author):
    report = Report()
    admins_file = base / 'ADMINS'
    admins = {l.strip().lower() for l in admins_file.read_text().splitlines() if l.strip() and not l.startswith('#')} \
        if admins_file.is_file() else set()
    admin = author.lower() in admins
    outside = outside_changes(base, head)
    if outside and not admin:
        report.error('pull request', f'only registry admins may change files outside packages/: {", ".join(outside[:5])}')
    known = known_versions(head / 'packages', index)
    existing = {p.stem for p in Path(index).glob('*.json')} if index else set()
    if (base / 'packages').is_dir():
        existing |= {p.name for p in (base / 'packages').iterdir()}
    for name in changed_packages(base, head):
        folder = head / 'packages' / name
        if not folder.exists():
            if not admin:
                report.error(name, 'only registry admins may remove a package')
            continue
        manifest = check_package(report, folder, known)
        if manifest is None:
            continue
        old = base / 'packages' / name / 'package.json'
        if old.is_file():
            owners = {m.lower() for m in load(old).get('maintainers', [])}
            if author.lower() not in owners and not admin:
                report.error(name, f'@{author} is not a maintainer of this package')
            if {m.lower() for m in manifest.get('maintainers', [])} != owners:
                report.note(name, 'changes the maintainer list')
        elif name not in existing:
            if author.lower() not in {m.lower() for m in manifest.get('maintainers', []) if isinstance(m, str)} and not admin:
                report.error(name, 'the author of a new package must be listed in its maintainers')
            for other in sorted(existing):
                if squash(other) == squash(name) or one_edit_apart(squash(other), squash(name)):
                    report.error(name, f'name is too close to the existing package "{other}"')
            report.note(name, 'is a new package')
        elif not admin:
            report.error(name, 'this name was published before and then removed; only registry admins may bring it back')
        entry = index_entry(index, name)
        if entry:
            latest = max(entry['versions'], key=version_key)
            if manifest['version'] in entry['versions']:
                report.error(name, f'version {manifest["version"]} is already published; published versions never change, so raise it above {latest}')
    return report


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def release(repo, index, commit):
    """Add an index entry for every package version at `commit` that is not there yet."""
    index = Path(index)
    index.mkdir(parents=True, exist_ok=True)
    commit = git(repo, 'rev-parse', '--verify', commit + '^{commit}')
    listing = git(repo, 'ls-tree', '-d', '--name-only', commit, 'packages/')
    released, problems = [], []
    for path in listing.splitlines():
        name = path.split('/', 1)[1]
        manifest = json.loads(git(repo, 'show', f'{commit}:{path}/package.json'))
        version, tree = manifest['version'], git(repo, 'rev-parse', f'{commit}:{path}')
        entry = index_entry(index, name) or {'name': name, 'versions': {}}
        old = entry['versions'].get(version)
        if old:
            if old['tree'] != tree:
                problems.append(f'{name} {version} is published with different contents; raise the version')
            continue
        entry['description'] = manifest.get('description', '')
        entry['versions'][version] = {
            'commit': commit, 'tree': tree, 'dependencies': manifest.get('dependencies', {}),
            'platforms': manifest.get('platforms', []), 'yanked': False}
        (index / f'{name}.json').write_text(json.dumps(entry, indent=2) + '\n', encoding='utf-8')
        released.append(f'{name}-v{version}')
    return released, problems


def make_app(folder, names, main_source):
    """A project that depends on packages of this checkout by path, including what they depend on."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'lib').mkdir(exist_ok=True)
    wanted, queue = [], list(names)
    while queue:
        name = queue.pop(0)
        if name not in wanted:
            wanted.append(name)
            queue += list(load(ROOT / 'packages' / name / 'package.json').get('dependencies', {}))
    for name in wanted:
        shutil.copytree(ROOT / 'packages' / name, folder / 'vendor' / name, dirs_exist_ok=True)
    manifest = {'name': 'registry_sample', 'package': 'dev.dragon.registrysample', 'runtime': 'app', 'main': 'lib/main.dgn',
                'platforms': ['android', 'ios', 'windows', 'linux'], 'androidDir': 'android',
                'abis': ['arm64-v8a', 'x86_64'], 'ios': {'bundleId': 'dev.dragon.registrysample', 'minVersion': '16.0'},
                'dependencies': {n: {'path': f'vendor/{n}'} for n in wanted}}
    (folder / 'package.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    (folder / 'lib' / 'main.dgn').write_text(main_source, encoding='utf-8')


def run_tests(names, dragon):
    dragon = Path(dragon).resolve()
    failed = 0
    for name in names:
        for test in sorted((ROOT / 'packages' / name / 'test').glob('*.dgn')):
            with tempfile.TemporaryDirectory() as tmp:
                app = Path(tmp) / 'app'
                make_app(app, [name], test.read_text(encoding='utf-8'))
                env = dict(os.environ, DRAGON_HOME=os.environ.get('DRAGON_HOME', str(dragon.parent)))
                result = subprocess.run([str(dragon), str(app / 'lib' / 'main.dgn')], cwd=app, env=env,
                                        capture_output=True, text=True, timeout=300)
            good = result.returncode == 0 and 'ok' in result.stdout.split()
            failed += not good
            print(f'{"PASS" if good else "FAIL"} {name}/{test.name}')
            if not good:
                print(result.stdout + result.stderr)
    return failed


def sample(names, out):
    lines = [f'import "package:{n}" as {n}_pkg' for n in names]
    lines = ['import "dragon/ui" as *'] + lines + ['', 'func main() {',
             '    runApp(App(title: "sample", home: Screen(body: Text("ok"))))', '}', '']
    make_app(Path(out), names, '\n'.join(lines))


def initialise(owner):
    if not LOGIN.match(owner):
        raise SystemExit('not a GitHub user name')
    for path in [ROOT / 'ADMINS', ROOT / '.github' / 'CODEOWNERS', *ROOT.glob('packages/*/package.json')]:
        path.write_text(path.read_text(encoding='utf-8').replace('REGISTRY-OWNER', owner), encoding='utf-8')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    validate = commands.add_parser('validate')
    validate.add_argument('names', nargs='*')
    validate.add_argument('--index')
    check = commands.add_parser('pr-check')
    for flag in ('--base', '--head', '--index', '--author'):
        check.add_argument(flag, required=True)
    check.add_argument('--changed-out', help='write the changed package names to this file as JSON')
    publish = commands.add_parser('release')
    publish.add_argument('--index', required=True)
    publish.add_argument('--commit', default='HEAD')
    publish.add_argument('--tags-out')
    yank = commands.add_parser('yank')
    yank.add_argument('name')
    yank.add_argument('version')
    yank.add_argument('--index', required=True)
    test = commands.add_parser('test')
    test.add_argument('names', nargs='*')
    test.add_argument('--dragon', required=True)
    make = commands.add_parser('sample')
    make.add_argument('names', nargs='+')
    make.add_argument('--out', required=True)
    commands.add_parser('changed').add_argument('--since', required=True)
    commands.add_parser('init').add_argument('--owner', required=True)
    args = parser.parse_args(argv)
    packages = ROOT / 'packages'
    if args.command == 'validate':
        report = Report()
        known = known_versions(packages, args.index)
        if not args.index:
            add_fetched_index(known)
        for name in args.names or sorted(p.name for p in packages.iterdir()):
            check_package(report, packages / name, known)
        return report.finish()
    if args.command == 'pr-check':
        base, head = Path(args.base).resolve(), Path(args.head).resolve()
        if args.changed_out:
            names = [n for n in changed_packages(base, head) if NAME.match(n) and (head / 'packages' / n).is_dir()]
            Path(args.changed_out).write_text(json.dumps(names))
        return pr_check(base, head, args.index, args.author).finish()
    if args.command == 'release':
        released, problems = release(ROOT, args.index, args.commit)
        for item in released:
            print('released', item)
        for item in problems:
            print('ERROR:', item)
        if args.tags_out:
            Path(args.tags_out).write_text(''.join(t + '\n' for t in released))
        return 1 if problems else 0
    if args.command == 'yank':
        entry = index_entry(args.index, args.name) if NAME.match(args.name) else None
        if not entry or args.version not in entry['versions']:
            print('no such release')
            return 1
        entry['versions'][args.version]['yanked'] = True
        (Path(args.index) / f'{args.name}.json').write_text(json.dumps(entry, indent=2) + '\n', encoding='utf-8')
        return 0
    if args.command == 'test':
        names = args.names or sorted(p.name for p in packages.iterdir())
        return 1 if run_tests(names, args.dragon) else 0
    if args.command == 'sample':
        sample(args.names, args.out)
        return 0
    if args.command == 'changed':
        paths = git(ROOT, 'diff', '--name-only', f'{args.since}...HEAD').splitlines()
        everything = any(p.startswith('tools/') for p in paths)
        touched = {p.split('/')[1] for p in paths if p.startswith('packages/') and p.count('/') >= 2}
        names = sorted(p.name for p in packages.iterdir() if NAME.match(p.name) and (everything or p.name in touched))
        print(json.dumps(names))
        return 0
    initialise(args.owner)
    return 0


if __name__ == '__main__':
    sys.exit(main())
