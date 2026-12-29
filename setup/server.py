"""EZ Deploy, on the server. setup.sh stores this in an AWS command that GitHub may run but not change.
Usage: server.py SETTINGS COMMIT CHECKSUM PACKAGE. Switches to the new theme, tests the site, and goes back if it fails."""
import fcntl, hashlib, json, os, pathlib, re, secrets, shlex, shutil, subprocess, sys, tarfile, tempfile, time

settings, commit, checksum, package = sys.argv[1:]
settings = json.loads(settings)
package = pathlib.Path(package)
SITE = pathlib.Path(settings['wp_folder'])
HOST = settings['site_host']
THEME = settings['theme']
PAGES = settings['pages'].split()
RELOAD = shlex.split(settings['reload'])
ROOT = pathlib.Path(os.environ.get('EZ_ROOT', '/srv/ez-deploy')) / THEME
KEEP = 10
UPDATING = 'WordPress is in maintenance mode, so it may be updating. Try again in a few minutes.'
MAINTENANCE = SITE / '.maintenance'
LOADED = re.compile(rb'/themes/' + re.escape(THEME).encode() + rb'/[^"\'?\s]+\?(?:[^"\'\s]*?[&;])?ver=([^"\'&\s]+)')  # The versions of the theme's files on a page.
key = secrets.token_hex(16)  # Lets our own test past the maintenance page.
os.environ['PATH'] += ':/opt/bitnami/php/bin'


class Stop(Exception):
    pass


class Uncertain(Exception):
    pass


def say(text):
    print(text, flush=True)


def version(folder):
    found = re.search(r'^[ \t/*#@]*Version:[ \t]*(\S+)', (folder / 'style.css').read_text(errors='replace')[:8192], re.M | re.I)
    return found[1] if found else 'unknown'


def fetch(path):
    # Asks this server directly, so a CDN can't answer for it. The extra query keeps page caches from answering either.
    url = 'https://' + HOST + path + ('&' if '?' in path else '?') + 'ez-deploy=' + secrets.token_hex(4)
    done = subprocess.run(['curl', '-sk', '-m', '15', '--resolve', HOST + ':443:127.0.0.1', '-H', 'X-EZ-Deploy: ' + key,
                           '-w', '\n%{http_code}', url], capture_output=True)
    body, _, status = done.stdout.rpartition(b'\n')
    return status.decode(), body


def unpack(stage):
    if hashlib.sha256(package.read_bytes()).hexdigest() != checksum:
        raise Stop('The package is not the one GitHub built.')
    total = 0
    with tarfile.open(package, 'r:gz') as archive:
        for item in archive:
            path = pathlib.PurePosixPath(item.name)
            if path.is_absolute() or '..' in path.parts or not (item.isdir() or item.isfile()):
                raise Stop('The package holds something unexpected: ' + item.name)
            target = stage.joinpath(*path.parts)
            if item.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            total += item.size
            if total > 100_000_000:
                raise Stop('The package is too large.')
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(item) as source, target.open('xb') as output:
                shutil.copyfileobj(source, output)
    stage.chmod(0o755)
    if not (stage / 'style.css').is_file():
        raise Stop('The package has no style.css.')
    for file in stage.rglob('*.php'):
        lint = subprocess.run(['php', '-l', str(file)], capture_output=True, text=True)
        if lint.returncode:
            raise Stop('PHP on the server cannot read ' + str(file.relative_to(stage)) + '.')


def files(folder):
    return {str(f.relative_to(folder)): hashlib.sha256(f.read_bytes()).digest() for f in folder.rglob('*') if f.is_file()}


def switch(release):
    link = ROOT / ('.link-' + key)
    link.symlink_to(release)
    os.replace(link, ROOT / 'current')
    subprocess.run(RELOAD, check=True, capture_output=True)  # Otherwise PHP can keep running the old theme from memory.


def page_problem(path, status, body):
    if status != '200':
        return path + ' answered ' + status + ' instead of 200.'
    if b'There has been a critical error' in body or b'Fatal error</b>' in body:
        return path + ' shows a PHP error.'
    if b'</html>' not in body:
        return path + ' stops partway.'
    return None


def test(pages, versions=None):
    """The reason it failed, or None. The web server needs a moment after a reload, so ask for up to 8 seconds."""
    until = time.time() + 8
    while True:
        problem = None
        for path in pages:
            status, body = fetch(path)
            found = LOADED.findall(body)
            problem = page_problem(path, status, body)
            if problem:
                break
            if versions and versions[0] != versions[1] and versions[0] in found:
                problem = path + ' still loads the old styles or scripts.'
            elif versions and path == '/' and versions[1] not in found:
                problem = 'The homepage does not load the new styles or scripts.'
            if problem:
                break
        if not problem or time.time() > until:
            return problem
        time.sleep(1)


def updating():
    try:
        return time.time() - MAINTENANCE.stat().st_mtime < 600
    except FileNotFoundError:
        return False


def close(start):
    """Puts up the maintenance page, unless WordPress just put up its own."""
    if MAINTENANCE.exists() and not updating():
        MAINTENANCE.unlink()  # Left over. WordPress already ignores it.
    note = MAINTENANCE.with_name('.maintenance-' + key)
    # WordPress ignores this file once it is 10 minutes old, so even a crash here can't keep the site closed.
    note.write_text(f"<?php $upgrading = ( $_SERVER['HTTP_X_EZ_DEPLOY'] ?? '' ) === '{key}' ? 0 : {int(start)};")
    note.chmod(0o644)
    try:
        receipt = note.stat()
        os.link(note, MAINTENANCE)  # Unlike a rename, this can't replace a file that's already there.
        return receipt.st_dev, receipt.st_ino
    except FileExistsError:
        return None
    finally:
        note.unlink()


def reopen(receipt):
    # WordPress may have replaced or rewritten the marker during deployment.
    # Check the original inode and our unique marker before removing anything.
    # WordPress does not share our lock, so this is best effort, not a transaction.
    try:
        current = MAINTENANCE.stat()
        if (current.st_dev, current.st_ino) == receipt and key.encode() in MAINTENANCE.read_bytes():
            MAINTENANCE.unlink()
            return True
    except FileNotFoundError:
        return True
    return False


def main():
    if not re.fullmatch('[0-9a-f]{40}', commit) or not re.fullmatch('[0-9a-f]{64}', checksum):
        raise Stop('Expected a commit and a checksum.')
    if not (ROOT / 'current').is_symlink():
        raise Stop('The theme is not set up for EZ Deploy yet. Run setup.sh convert first.')
    old = (ROOT / 'current').resolve(strict=True)
    if updating():
        raise Stop(UPDATING)
    if not package.is_file():
        raise Stop('The package did not arrive from AWS.')
    release = None
    stage = pathlib.Path(tempfile.mkdtemp(prefix='.new-', dir=ROOT))
    try:
        unpack(stage)
        before, after = files(old), files(stage)
        changed = sorted(f for f in before.keys() | after.keys() if before.get(f) != after.get(f))
        say(f'From {version(old)} to {version(stage)}. Files that differ: {len(changed)}.')
        release = ROOT / f'{commit}-{time.strftime("%Y%m%d%H%M%S", time.gmtime())}'
        stage.rename(release)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    # Every configured page is an acceptance test. Do not silently omit a failed one.
    first = {path: fetch(path) for path in PAGES}
    pages = PAGES
    for path, (status, body) in first.items():
        problem = page_problem(path, status, body)
        if problem:
            shutil.rmtree(release)
            raise Stop('Before this deploy: ' + problem + ' Fix that first.')
    # If the live theme puts its version on its styles, the new one has to as well.
    versions = (version(old).encode(), version(release).encode())
    if versions[0] not in LOADED.findall(first['/'][1]):
        versions = None
        say('The theme does not put its version on its styles, so visitors may keep seeing old ones. The README shows the fix.')
    # New styles, scripts and pictures can't break a page halfway, so only code needs the maintenance page.
    closed = any(f.endswith(('.php', '.html', '.json')) for f in changed)
    start = time.time()
    receipt = close(start) if closed else None
    if (closed and receipt is None) or (not closed and updating()):
        shutil.rmtree(release)
        raise Stop(UPDATING)
    try:
        if closed:
            say('Maintenance mode is on.')
        try:
            switch(release)
            problem = test(pages, versions)
        except Exception as error:
            problem = f'The switch failed: {error}'
        if problem:
            say('FAILED: ' + problem)
            switch(old)
            again = test(pages, versions and versions[::-1])
            say('Went back to ' + version(old) + '.' + (' BUT IT ALSO FAILS: ' + again if again else ' It works.'))
            shutil.rmtree(release)
            raise Stop(problem)
        say('Tested ' + ', '.join(pages) + '.')
    finally:
        if closed:
            if reopen(receipt):
                say(f'Maintenance mode is off. It was on for {time.time() - start:.1f} seconds.')
            else:
                say('WARNING: the maintenance marker changed. Left it alone; check the site.')
        else:
            say('Maintenance mode was not needed.')
    if closed and updating():
        # Do not report success while another process has put the site in maintenance.
        raise Uncertain('Maintenance is still active; inspect the site before retrying.')
    # Failed releases are already gone, so these are ten that worked.
    mine = sorted((f for f in ROOT.iterdir() if re.fullmatch(r'[0-9a-f]{40}-\d{14}', f.name)), key=lambda f: f.name[-14:])
    for extra in mine[:-KEEP]:
        if extra not in (release, old):
            shutil.rmtree(extra)
    say('LIVE: ' + version(release))


os.umask(0o022)
with open(os.environ.get('EZ_LOCK', '/run/lock/ez-deploy.lock'), 'a') as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)  # One deploy at a time.
    try:
        main()
    except Uncertain as reason:
        say('OUTCOME UNKNOWN: ' + str(reason))
        sys.exit(1)
    except Stop as reason:
        say('STOPPED: ' + str(reason))
        sys.exit(1)
    finally:
        package.unlink(missing_ok=True)
