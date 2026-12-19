"""File verified local media under its assigned name without overwriting."""
import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def file_media(source, root, relative, apply):
    source = source.expanduser().resolve(strict=True)
    root = root.expanduser().resolve()
    if not source.is_file() or not source.stat().st_size:
        raise ValueError("source must be a nonempty regular file")
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        raise ValueError("expected a path relative to the media root")
    target = root / relative
    if any(p.is_symlink() for p in [target, *target.parents] if root in p.parents):
        raise ValueError("symlink in target path")
    checksum = digest(source)

    def existing():
        if target.is_symlink() or not target.is_file() or digest(target) != checksum:
            raise ValueError("name conflict, destination left unchanged")
        return "already_present"

    if target.exists():
        state = existing()
    elif not apply:
        state = "would_copy"
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".filing-") as tmp:
            with source.open("rb") as original:
                shutil.copyfileobj(original, tmp)
            tmp.flush()
            os.fsync(tmp.fileno())
            if digest(Path(tmp.name)) != checksum:
                raise ValueError("source changed or copy verification failed")
            try:
                os.link(tmp.name, target)
                state = "copied"
            except FileExistsError:
                state = existing()
    return dict(status=state, path=str(target), sha256=checksum)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("media_root", type=Path)
    p.add_argument("relative_path", type=Path)
    p.add_argument("--apply", action="store_true")
    args = p.parse_args()
    try:
        result = file_media(args.source, args.media_root, args.relative_path, args.apply)
    except (ValueError, OSError) as err:
        print(str(err), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
