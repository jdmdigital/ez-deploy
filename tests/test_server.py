"""Runs setup/server.py against a pretend website: python3 tests/test_server.py"""
import hashlib, io, json, os, pathlib, subprocess, sys, tarfile, tempfile, unittest

SERVER = pathlib.Path(__file__).resolve().parents[1] / 'setup/server.py'
# Stands in for the website. It shows whichever theme is live, and crashes if that theme says so.
CURL = '''#!/bin/sh
grep -q CRASH "$LIVE/functions.php" && { printf 'broken\\n500'; exit; }
case "$*" in */about/*) [ -z "$FAIL_ABOUT" ] || { printf 'broken\\n503'; exit; };; esac
v=$(sed -n 's/^[ *]*Version: *//p' "$LIVE/style.css")
printf '<link href="/wp-content/themes/mine/style.css?ver=%s"></html>\\n200' "$v"
'''


class Deploy(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.top = pathlib.Path(self.temp.name)
        self.root, self.site, tools = self.top / 'releases/mine', self.top / 'site', self.top / 'tools'
        for folder in (self.root / 'first', self.site, tools):
            folder.mkdir(parents=True)
        (self.root / 'first/style.css').write_text('Version: 1.0')
        (self.root / 'first/functions.php').write_text('<?php')
        (self.root / 'current').symlink_to(self.root / 'first')
        for name, text in (('curl', CURL), ('php', '#!/bin/sh\ngrep -q UPDATE "$2" && echo theirs > "$SITE/.maintenance"\n! grep -q TYPO "$2"\n'), ('reload', '#!/bin/sh\nif [ -n "$REPLACE_MARKER" ]; then echo theirs > "$SITE/.maintenance"; fi\n')):
            (tools / name).write_text(text)
            (tools / name).chmod(0o755)
        self.env = {**os.environ, 'PATH': f'{tools}:{os.environ["PATH"]}', 'EZ_ROOT': str(self.top / 'releases'), 'EZ_LOCK': str(self.top / 'lock'), 'LIVE': str(self.root / 'current'), 'SITE': str(self.site)}

    def package(self, files):
        path = self.top / 'package.tgz'
        with tarfile.open(path, 'w:gz') as archive:
            for name, text in files.items():
                item = tarfile.TarInfo(name)
                item.size = len(text)
                archive.addfile(item, io.BytesIO(text.encode()))
        return path

    def deploy(self, files, commit='a' * 40, checksum=None, update=False):
        path = self.package(files)
        settings = json.dumps({'wp_folder': str(self.site), 'site_host': 'example.com', 'theme': 'mine', 'pages': '/ /about/', 'reload': 'reload'})
        done = subprocess.run([sys.executable, SERVER, settings, commit, checksum or hashlib.sha256(path.read_bytes()).hexdigest(), path], env=self.env, capture_output=True, text=True)
        self.assertEqual(done.stderr, '')
        # Whatever happened: no maintenance page, no package, and nothing half-finished.
        self.assertEqual([f.name for f in self.site.iterdir()], ['.maintenance'] if update else [])
        self.assertFalse(path.exists())
        self.assertEqual([f for f in self.root.iterdir() if f.name.startswith('.')], [])
        return done.returncode, done.stdout

    def live(self):
        return (self.root / 'current/style.css').read_text()

    def refused(self, why, files, **options):
        code, said = self.deploy(files, **options)
        self.assertEqual(code, 1)
        self.assertIn(why, said)
        self.assertEqual(self.live(), 'Version: 1.0')
        self.assertEqual(len(list(self.root.iterdir())), 2)

    def test_goes_live(self):
        code, said = self.deploy({'style.css': '/*\n * Version: 1.1\n */', 'functions.php': '<?php'})
        self.assertEqual(code, 0, said)
        self.assertIn('LIVE: 1.1', said)
        self.assertIn('not needed', said)

    def test_new_code_uses_the_maintenance_page(self):
        code, said = self.deploy({'style.css': 'Version: 1.1', 'functions.php': '<?php // new'})
        self.assertEqual(code, 0, said)
        self.assertIn('Maintenance mode is off.', said)

    def test_goes_back_if_the_site_breaks(self):
        self.refused('Went back to 1.0. It works.', {'style.css': 'Version: 1.1', 'functions.php': '<?php CRASH'})

    def test_refuses_before_touching_the_site(self):
        good = {'style.css': 'Version: 1.1', 'functions.php': '<?php'}
        self.refused('not the one GitHub built', good, checksum='0' * 64)
        self.refused('something unexpected', {**good, '../outside.php': 'x'})
        self.refused('cannot read functions.php', {**good, 'functions.php': '<?php TYPO'})
        self.refused('no style.css', {'functions.php': '<?php'})
        self.refused('Expected a commit', good, commit='main; reboot')

    def test_leaves_a_wordpress_update_alone(self):
        self.refused('may be updating', {'style.css': 'Version: 1.1', 'functions.php': '<?php UPDATE'}, update=True)  # It starts halfway through ours.
        self.assertEqual((self.site / '.maintenance').read_text(), 'theirs\n')

    def test_refuses_if_any_configured_page_is_unhealthy_before_deployment(self):
        self.env['FAIL_ABOUT'] = '1'
        self.refused('Before this deploy: /about/ answered 503', {'style.css': 'Version: 1.1', 'functions.php': '<?php'})

    def test_does_not_remove_rewritten_marker_or_claim_success(self):
        self.env['REPLACE_MARKER'] = '1'
        code, said = self.deploy({'style.css': 'Version: 1.1', 'functions.php': '<?php // new'}, update=True)
        self.assertEqual(code, 1, said)
        self.assertIn('OUTCOME UNKNOWN', said)
        self.assertEqual((self.site / '.maintenance').read_text(), 'theirs\n')
        self.assertNotIn('LIVE:', said)

    def test_ignores_an_old_maintenance_page(self):
        (self.site / '.maintenance').write_text('old')
        os.utime(self.site / '.maintenance', (1, 1))
        self.assertEqual(self.deploy({'style.css': 'Version: 1.1', 'functions.php': '<?php // new'})[0], 0)

    def test_keeps_ten(self):
        for n in range(12):
            old = self.root / f'{"b" * 40}-202601010000{n:02}'
            old.mkdir()
        self.assertEqual(self.deploy({'style.css': 'Version: 1.1', 'functions.php': '<?php'})[0], 0)
        self.assertEqual(len([f for f in self.root.iterdir() if len(f.name) == 55]), 10)
        self.assertTrue((self.root / 'first').exists())


if __name__ == '__main__':
    unittest.main()
