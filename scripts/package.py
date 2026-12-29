"""Package only a reviewable theme directory; never the WordPress installation."""
import pathlib, re, shutil, sys, tarfile, tempfile

MAX_BYTES = 50_000_000

def allowed(path):
    return all(not p.startswith('.') for p in path.parts) and path.name.lower() not in {'wp-config.php', 'credentials.json'} and path.suffix.lower() not in {'.sql', '.pem', '.key', '.zip', '.tgz', '.gz', '.log', '.bak'}

def pack(source, dest, commit):
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Expected full commit SHA')
    if source.is_symlink() or not source.is_dir():
        raise ValueError('Expected a real theme directory')
    total = 0
    with tempfile.TemporaryDirectory() as tmp:
        stage = pathlib.Path(tmp) / 'theme'
        stage.mkdir()
        for p in sorted(source.rglob('*')):
            rel = p.relative_to(source)
            if p.is_symlink() or not allowed(rel) or not (p.is_dir() or p.is_file()):
                raise ValueError('Unexpected theme entry: ' + str(rel))
            if p.is_dir():
                (stage / rel).mkdir(parents=True, exist_ok=True)
            else:
                total += p.stat().st_size
                if total > MAX_BYTES:
                    raise ValueError('Theme too large')
                (stage / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, stage / rel)
        css = stage / 'style.css'
        contents = css.read_text(encoding='utf-8')
        contents, count = re.subn(r'(?m)^(\s*Version:[ \t]*)([^\s]+)[ \t]*$', lambda m: m[1]+m[2]+'-'+commit[:7], contents, count=1)
        if count != 1:
            raise ValueError('Missing Version header in style.css')
        css.write_text(contents, encoding='utf-8')
        with tarfile.open(dest, 'w:gz') as archive:
            for entry in sorted(stage.iterdir()):
                archive.add(entry, arcname=entry.name)

if __name__ == '__main__':
    pack(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
