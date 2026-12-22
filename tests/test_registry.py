import json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
import registry


def package(root, pkg, **changes):
    folder = root / 'packages' / pkg
    (folder / 'lib').mkdir(parents=True, exist_ok=True)
    (folder / 'test').mkdir(exist_ok=True)
    manifest = {'name': pkg, 'version': '1.0.0', 'description': 'A package used by the tests.',
                'license': 'UNLICENSED', 'maintainers': ['alice'], 'platforms': ['linux'], 'main': f'lib/{pkg}.dgn'}
    manifest.update(changes)
    (folder / 'package.json').write_text(json.dumps(manifest))
    (folder / 'lib' / f'{pkg}.dgn').write_text('func one() { return 1 }\n')
    (folder / 'test' / 'a_test.dgn').write_text('showln("ok")\n')
    (folder / 'README.md').write_text('readme\n')
    (folder / 'CHANGELOG.md').write_text(f'## {manifest["version"]}\n')
    return folder


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def errors(self, folder, known=None):
        report = registry.Report()
        registry.check_package(report, folder, known or {})
        return '\n'.join(report.errors)


class Rules(Case):
    def test_good_package(self):
        self.assertEqual(self.errors(package(self.tmp, 'good')), '')

    def test_seed_packages(self):
        packages = registry.ROOT / 'packages'
        for folder in packages.iterdir():
            self.assertEqual(self.errors(folder, registry.known_versions(packages, None)), '', folder.name)

    def test_bad_manifest_values(self):
        cases = [({'name': 'other'}, 'folder name'), ({'version': '1.0'}, 'MAJOR.MINOR.PATCH'),
                 ({'maintainers': []}, 'maintainers'), ({'license': 'MIT'}, 'LICENSE file'),
                 ({'main': '../x.dgn'}, '"main"'), ({'scripts': {}}, 'unknown'),
                 ({'dependencies': {'x': {'path': '../x'}}}, 'dependency x'),
                 ({'linux': {'ldflags': ['-lm; rm -rf /']}}, 'linker flags'),
                 ({'linux': {'pkgConfig': ['$(id)']}}, 'pkg-config'),
                 ({'android': {'gradle': ['a:b:1.+']}}, 'Gradle'),
                 ({'windows': {'nuget': ['A:*']}}, 'NuGet'),
                 ({'android': {'surprise': 1}}, 'not a supported setting')]
        for number, (change, expected) in enumerate(cases):
            with self.subTest(change=change):
                self.assertIn(expected, self.errors(package(self.tmp / str(number), 'good', **change)))

    def test_forbidden_files(self):
        for number, name in enumerate(['lib/x.so', 'native/linux/c/build.sh', '.env']):
            folder = package(self.tmp / str(number), 'good', linux={})
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text('x')
            with self.subTest(name=name):
                self.assertNotEqual(self.errors(folder), '')

    @unittest.skipIf(sys.platform == 'win32', 'needs symlinks')
    def test_symlink(self):
        folder = package(self.tmp, 'good')
        (folder / 'lib' / 'leak.dgn').symlink_to('/etc/hostname')
        self.assertIn('symbolic links', self.errors(folder))

    def test_manifest_escape(self):
        folder = package(self.tmp, 'good', android={'manifest': 'native/android/manifest.xml'})
        (folder / 'native' / 'android').mkdir(parents=True)
        (folder / 'native' / 'android' / 'manifest.xml').write_text('</application><uses-permission/>')
        self.assertIn('inside <application>', self.errors(folder))


class PullRequest(Case):
    def setUp(self):
        super().setUp()
        self.base, self.head, self.index = self.tmp / 'base', self.tmp / 'head', self.tmp / 'index'
        package(self.base, 'mylib')
        (self.base / 'ADMINS').write_text('root\n')
        shutil.copytree(self.base, self.head)
        self.index.mkdir()
        (self.index / 'mylib.json').write_text(json.dumps({'versions': {'1.0.0': {}}}))

    def run_check(self, author):
        return '\n'.join(registry.pr_check(self.base, self.head, self.index, author).errors)

    def test_update_by_maintainer(self):
        package(self.head, 'mylib', version='1.0.1')
        self.assertEqual(self.run_check('alice'), '')

    def test_stranger_cannot_take_over(self):
        package(self.head, 'mylib', version='1.0.1', maintainers=['mallory'])
        self.assertIn('not a maintainer', self.run_check('mallory'))

    def test_published_version_is_immutable(self):
        (self.head / 'packages' / 'mylib' / 'lib' / 'mylib.dgn').write_text('func one() { return 2 }\n')
        self.assertIn('already published', self.run_check('alice'))

    def test_only_admins_touch_tooling_or_remove(self):
        (self.head / 'ADMINS').write_text('mallory\n')
        shutil.rmtree(self.head / 'packages' / 'mylib')
        found = self.run_check('mallory')
        self.assertIn('outside packages', found)
        self.assertIn('remove', found)
        self.assertEqual(self.run_check('root'), '')

    def test_removed_name_cannot_be_claimed(self):
        shutil.rmtree(self.base / 'packages' / 'mylib')
        package(self.head, 'mylib', version='2.0.0', maintainers=['mallory'])
        self.assertIn('published before', self.run_check('mallory'))
        self.assertEqual(self.run_check('root'), '')

    def test_look_alike_name(self):
        for number, name in enumerate(['my_lib', 'mylid', 'myilb', 'mylibs']):
            package(self.head, name)
            with self.subTest(name=name):
                self.assertIn('too close', self.run_check('alice'))
            shutil.rmtree(self.head / 'packages' / name)


class Release(Case):
    def git(self, *args):
        subprocess.run(['git', '-C', str(self.tmp), '-c', 'user.name=t', '-c', 'user.email=t@invalid', *args],
                       check=True, capture_output=True)

    def commit(self):
        self.git('add', '-A')
        self.git('commit', '-qm', 'c')

    def test_release_is_repeatable_and_immutable(self):
        index = self.tmp.parent / (self.tmp.name + '-index')
        self.addCleanup(shutil.rmtree, index, ignore_errors=True)
        self.git('init', '-q')
        package(self.tmp, 'mylib')
        self.commit()
        self.assertEqual(registry.release(self.tmp, index, 'HEAD'), (['mylib-v1.0.0'], []))
        self.assertEqual(registry.release(self.tmp, index, 'HEAD'), ([], []))
        (self.tmp / 'packages' / 'mylib' / 'README.md').write_text('changed\n')
        self.commit()
        self.assertIn('different contents', registry.release(self.tmp, index, 'HEAD')[1][0])


if __name__ == '__main__':
    unittest.main()
