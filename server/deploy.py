"""Admin-installed, fixed server-side deployer. Linux only; theme code only.

The package is untrusted input. Never extract it as root with extractall().
Test this in disposable infrastructure; the recovery journal is not a DB backup.
"""
import hashlib, html, json, os, pathlib, re, secrets, shutil, signal, subprocess, sys, tarfile, tempfile, time, uuid
from urllib.parse import urlsplit, parse_qs

MAX_BYTES = 50_000_000
RELEASE_RE = re.compile(r'[0-9a-f]{40}-[0-9a-f]{32}')

def require_ids(commit, checksum):
    if not re.fullmatch(r'[0-9a-f]{40}', commit) or not re.fullmatch(r'[0-9a-f]{64}', checksum):
        raise ValueError('Invalid release identifiers')

def version(folder):
    data = (folder / 'style.css').read_text(encoding='utf-8')[:8192]
    match = re.search(r'(?m)^[ \t/*]*Version:[ \t]*(\S+)', data)
    if not match:
        raise ValueError('Theme has no version header')
    return match[1]

def unpack(package, stage, checksum):
    if package.stat().st_size > MAX_BYTES:
        raise ValueError('Compressed package too large')
    with package.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != checksum:
            raise ValueError('Package checksum mismatch')
    total = count = 0
    with tarfile.open(package, 'r:gz') as archive:
        for item in archive:
            count += 1
            path = pathlib.PurePosixPath(item.name)
            if count > 20000 or path.is_absolute() or not path.parts or any(p.startswith('.') for p in path.parts) or '\\' in item.name or not (item.isfile() or item.isdir()):
                raise ValueError('Unsafe archive entry')
            if path.name.lower() in {'wp-config.php', 'credentials.json'} or path.suffix.lower() in {'.sql','.key','.pem','.zip','.tgz','.gz','.bak','.log'}:
                raise ValueError('Unexpected content in theme package')
            target = stage.joinpath(*path.parts)
            if item.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            total += item.size
            if total > MAX_BYTES:
                raise ValueError('Expanded package too large')
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(item) as source, target.open('xb') as dest:
                shutil.copyfileobj(source, dest)
            target.chmod(0o644)
    if not (stage / 'style.css').is_file():
        raise ValueError('Missing style.css')
    stage.chmod(0o755)
    for child in stage.rglob('*'):
        if child.is_dir():
            child.chmod(0o755)

def switch(root, release):
    pending = root / ('.link-' + uuid.uuid4().hex)
    pending.symlink_to(release, target_is_directory=True)
    try:
        os.replace(pending, root / 'current')
    finally:
        pending.unlink(missing_ok=True)

def asset_matches(body, asset_path, wanted):
    for candidate in re.findall(r'''(?:src|href)=["']([^"']+)["']''', body, flags=re.I):
        url = urlsplit(html.unescape(candidate))
        if url.path == asset_path and parse_qs(url.query).get('ver') == [wanted]:
            return True
    return False

def health(config, release, token=''):
    host = config['host']
    pages = config['pages']
    wanted = version(release)
    if not re.fullmatch(r'[A-Za-z0-9.-]+', host) or not 1 <= len(pages) <= 5 or pages[0] != '/':
        raise ValueError('Invalid host or health check configuration')
    for path in pages:
        if not path.startswith('/') or path.startswith('//') or any(c.isspace() for c in path):
            raise ValueError('Invalid health path')
        cmd = ['curl','-fsS','--connect-timeout','3','--max-time','8','--resolve',host+':443:127.0.0.1','-H','Cache-Control: no-cache','-H','X-EZ-Deploy: '+token,'-w','\n%{http_code}','https://'+host+path]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        body, _, status = result.stdout.rpartition('\n')
        if result.returncode or status != '200' or '</html>' not in body.lower() or 'there has been a critical error' in body.lower() or 'fatal error</b>' in body.lower():
            raise RuntimeError('Origin health check failed')
        if path == '/' and not asset_matches(body, config['asset_path'], wanted):
            raise RuntimeError('Homepage does not show expected versioned asset')

def reload_server(config):
    subprocess.run(config['reload_command'], check=True, timeout=20, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def activate(config, root, old, release):
    # Fail closed on incomplete transaction. The human recovery runbook handles abrupt host loss.
    journal = root / 'pending.json'
    maintenance = pathlib.Path(config['wordpress_root']) / '.maintenance'
    token = secrets.token_hex(24)
    if maintenance.exists() or journal.exists():
        raise RuntimeError('Existing maintenance or unresolved deployment; investigate before retrying')
    health(config, old)
    with journal.open('x', encoding='utf-8') as f:
        json.dump({'previous': str(old), 'candidate': str(release)}, f)
        f.flush(); os.fsync(f.fileno())
    temporary = maintenance.with_name('.ez-maintenance-' + uuid.uuid4().hex)
    owned = False
    recovered = False
    try:
        temporary.write_text("<?php $upgrading = (($_SERVER['HTTP_X_EZ_DEPLOY'] ?? '') === '" + token + "') ? 0 : " + str(int(time.time())) + ';', encoding='utf-8')
        temporary.chmod(0o644)
        os.link(temporary, maintenance)  # Atomic exclusive create; never overwrite WP's maintenance file.
        owned = True
        try:
            switch(root, release)
            reload_server(config)
            health(config, release, token)
        except Exception:
            print('Candidate did not pass; restoring previous code.', flush=True)
            switch(root, old)
            reload_server(config)
            health(config, old, token)
            recovered = True
            raise RuntimeError('Candidate failed; previous code restored and checked') from None
        recovered = True
    finally:
        temporary.unlink(missing_ok=True)
        if owned:
            # Do not remove a file replaced by another process.
            if maintenance.is_file() and not maintenance.is_symlink() and token in maintenance.read_text(encoding='utf-8', errors='replace'):
                maintenance.unlink()
            else:
                recovered = False
        if recovered:
            journal.unlink()

def main(commit, checksum, package):
    import fcntl
    require_ids(commit, checksum)
    os.umask(0o022)
    config = json.loads(pathlib.Path('/etc/ez-deploy/theme.json').read_text(encoding='utf-8'))
    root = pathlib.Path(config['releases_root']).resolve(strict=True)
    live = pathlib.Path(config['theme_path'])
    if not live.is_symlink() or not (root / 'current').is_symlink() or live.resolve(strict=True) != (root / 'current').resolve(strict=True):
        raise RuntimeError('Live theme is not wired to managed current release')
    old = (root / 'current').resolve(strict=True)
    if old.parent != root or not RELEASE_RE.fullmatch(old.name):
        raise RuntimeError('Previous release outside managed layout')
    with (root / '.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        # Re-read after taking the server-side lock.
        old = (root / 'current').resolve(strict=True)
        if old.parent != root or not RELEASE_RE.fullmatch(old.name) or (root / 'pending.json').exists():
            raise RuntimeError('Unsafe or unresolved release state')
        stage = pathlib.Path(tempfile.mkdtemp(prefix='.stage-', dir=root))
        try:
            unpack(package, stage, checksum)
            if not version(stage).endswith('-' + commit[:7]):
                raise RuntimeError('Version does not match candidate commit')
            for php in stage.rglob('*.php'):
                subprocess.run(['php','-l',str(php)], check=True, timeout=10, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            release = root / (commit+'-'+uuid.uuid4().hex)
            stage.rename(release)
            activate(config, root, old, release)
            print('Candidate live and origin checks passed.', flush=True)
            # Retain ten releases, never delete current or last known previous.
            releases = sorted((p for p in root.iterdir() if RELEASE_RE.fullmatch(p.name) and p.is_dir() and not p.is_symlink()), key=lambda p: p.stat().st_mtime, reverse=True)
            for extra in releases[10:]:
                if extra not in (old, release):
                    shutil.rmtree(extra)
        finally:
            if stage.exists():
                shutil.rmtree(stage)

if __name__ == '__main__':
    # Give a normal termination a chance to execute rollback/finally; hard kill or host loss needs manual recovery.
    def interrupted(signum, frame):
        raise RuntimeError('Deployment interrupted')
    signal.signal(signal.SIGTERM, interrupted)
    try:
        commit, checksum, package = sys.argv[1:]
        main(commit, checksum, pathlib.Path(package))
    except Exception as exc:
        # Server details belong in private SSM/admin diagnostics, never public Actions output.
        print('Deployment unsuccessful: '+type(exc).__name__, file=sys.stderr)
        sys.exit(1)
