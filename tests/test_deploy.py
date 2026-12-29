import hashlib, importlib.util, io, pathlib, tarfile, tempfile, unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
def load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / file)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module
deploy = load('deployer', 'server/deploy.py')
package = load('packager', 'scripts/package.py')

class StarterTests(unittest.TestCase):
    def test_package_and_unpack(self):
        with tempfile.TemporaryDirectory() as temp:
            path = pathlib.Path(temp); dest = path/'release.tgz'; stage = path/'stage'; stage.mkdir()
            package.pack(ROOT/'theme', dest, 'a'*40)
            deploy.unpack(dest, stage, hashlib.sha256(dest.read_bytes()).hexdigest())
            self.assertEqual(deploy.version(stage), '0.0.1-aaaaaaa')
            self.assertTrue((stage/'index.php').exists())

    def test_checksum(self):
        with tempfile.TemporaryDirectory() as temp:
            path = pathlib.Path(temp); dest = path/'release.tgz'; dest.write_bytes(b'bad')
            with self.assertRaisesRegex(ValueError, 'checksum'):
                deploy.unpack(dest, path, '0'*64)

    def test_reject_traversal_and_symlink(self):
        for name, symlink in [('../outside', False), ('link', True)]:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                path = pathlib.Path(temp); dest = path/'test.tgz'; stage = path/'stage'; stage.mkdir()
                with tarfile.open(dest,'w:gz') as archive:
                    item = tarfile.TarInfo(name)
                    if symlink:
                        item.type = tarfile.SYMTYPE; item.linkname = '/etc/passwd'; archive.addfile(item)
                    else:
                        item.size = 1; archive.addfile(item, io.BytesIO(b'x'))
                with self.assertRaisesRegex(ValueError,'Unsafe'):
                    deploy.unpack(dest,stage,hashlib.sha256(dest.read_bytes()).hexdigest())
                self.assertFalse((path/'outside').exists())

    def test_versioned_asset(self):
        html = '<link href="https://example.com/wp-content/themes/test/style.css?ver=0.0.1-abc&amp;foo=1">'
        self.assertTrue(deploy.asset_matches(html,'/wp-content/themes/test/style.css','0.0.1-abc'))
        self.assertFalse(deploy.asset_matches(html,'/wp-content/themes/test/style.css','stale'))

    def test_failed_candidate_rolls_back(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp); old = root/'old'; new = root/'new'
            with patch.object(deploy,'health',side_effect=[None,RuntimeError('candidate'),None]) as health, patch.object(deploy,'switch') as switch, patch.object(deploy,'reload_server'):
                with self.assertRaisesRegex(RuntimeError,'restored'):
                    deploy.activate({'wordpress_root':str(root)}, root, old, new)
                self.assertEqual([call.args[1] for call in switch.call_args_list], [new,old])
                self.assertEqual(health.call_count,3)
                self.assertFalse((root/'.maintenance').exists())
                self.assertFalse((root/'pending.json').exists())

    def test_rollback_failure_leaves_journal(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            with patch.object(deploy,'health',side_effect=[None,RuntimeError('candidate'),RuntimeError('rollback')]), patch.object(deploy,'switch'), patch.object(deploy,'reload_server'):
                with self.assertRaises(RuntimeError):
                    deploy.activate({'wordpress_root':str(root)}, root, root/'old', root/'new')
                self.assertTrue((root/'pending.json').exists())
                self.assertFalse((root/'.maintenance').exists())

if __name__ == '__main__': unittest.main()
