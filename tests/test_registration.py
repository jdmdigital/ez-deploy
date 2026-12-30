"""Test generated registration command against fake download and installer (no network)."""
import os
import pathlib
import subprocess
import tempfile
import unittest

HELPER = pathlib.Path(__file__).resolve().parents[1] / 'setup' / 'registration.sh'


class Registration(unittest.TestCase):
    def run_registration(self, failure=''):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            tools = root / 'bin'
            tools.mkdir()
            temp_files = root / 'tmp'
            temp_files.mkdir()
            (tools / 'curl').write_text("""#!/usr/bin/env bash
[[ ${FAILURE:-} != download ]] || exit 22
while [[ $# -gt 0 ]]; do
    if [[ $1 == -o ]]; then
        shift
        cat > "$1" <<'INSTALLER'
#!/usr/bin/env bash
[[ "$*" == *"-version latest"* ]] || exit 86
[[ ${FAILURE:-} != installer ]] || exit 42
INSTALLER
        exit 0
    fi
    shift
done
exit 99
""")
            (tools / 'sudo').write_text('#!/usr/bin/env bash\nexec "$@"\n')
            for path in tools.iterdir():
                path.chmod(0o755)
            env = {**os.environ, 'PATH': f'{tools}:{os.environ["PATH"]}', 'TMPDIR': str(temp_files), 'FAILURE': failure}
            generated = subprocess.check_output(
                ['bash', '-c', 'source "$1"; print_registration us-east-2 fake-id fake-code', 'bash', str(HELPER)],
                text=True, env=env)
            result = subprocess.run(['bash', '-c', generated], env=env, capture_output=True, text=True)
            self.assertEqual(list(temp_files.iterdir()), [], result.stderr)
            return result.returncode

    def test_installer_success(self):
        self.assertEqual(self.run_registration(), 0)

    def test_install_failure_not_hidden_by_cleanup(self):
        self.assertEqual(self.run_registration('installer'), 42)

    def test_download_failure_not_hidden_by_cleanup(self):
        self.assertEqual(self.run_registration('download'), 22)


if __name__ == '__main__':
    unittest.main()
