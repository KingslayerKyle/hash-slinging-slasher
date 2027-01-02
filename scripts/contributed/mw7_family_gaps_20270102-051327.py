"""Fill short gaps in the last numeric field of known MODWAR7 families.
Run from the repository root with --game MODWAR7 --kind image --prefix <literal>.
Use --measure for counts only. Optional --cache is a local, disposable index.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import hashlib
import os
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path.cwd() / "scripts"))
import snapshot
from generator_inputs import TABLES

GAME = "MODWAR7"
NUMBER = re.compile(r"^(.*?)([0-9]{1,5})([^0-9]*)$")


def known(kind, cache):
    shot = Path("snapshots/modwar7.ids")
    table = Path(snapshot.settings.tables_csv()) / (TABLES[kind] + ".csv")
    sources = [table] + sorted(Path("submissions").glob("*_MODWAR7_*/" + kind + "_*.txt"))
    local = Path("findings/modwar7") / (kind + ".txt")
    if local.exists():
        sources.append(local)
    # Only reuse an index for identical source bytes. No pickle or executable data.
    digest = hashlib.sha256(kind.encode())
    for path in [shot, shot.with_suffix(".pools.txt"), Path(__file__), Path(snapshot.__file__), *sources]:
        with path.open("rb") as f:
            digest.update(hashlib.file_digest(f, "sha256").digest())
    if cache:
        index = cache / (digest.hexdigest() + ".txt")
        if index.exists():
            signature, data = index.read_bytes().split(b"\n", 1)
            if hashlib.sha256(data).hexdigest().encode() != signature:
                raise ValueError("damaged seed index")
            return data.decode().splitlines()
    capture = snapshot.read(shot)
    if capture.game != GAME:
        raise ValueError("incorrect capture")
    held = {k & snapshot.ID_MASK for k in capture.by_pool()[kind]}
    del capture
    names = set()
    for path in sources:
        with path.open(encoding="utf8") as rows:
            for row in rows:
                key, sep, display = row.partition(",")
                if not sep:
                    continue
                try:
                    key = int(key, 16)
                except ValueError:
                    continue
                if key & snapshot.ID_MASK not in held:
                    continue
                if path == table:
                    restored = snapshot.verified_database_row(table.stem, key, display)
                    if not restored:
                        continue
                    display = restored[1]
                name = display.strip().lower().replace("\\", "/")
                if snapshot.fnv1a(name, GAME, kind) & snapshot.ID_MASK == key & snapshot.ID_MASK:
                    names.add(name)
    result = sorted(names)
    if cache:
        cache.mkdir(parents=True, exist_ok=True)
        data = "".join(n + "\n" for n in result).encode()
        with tempfile.NamedTemporaryFile(dir=cache, delete=False) as f:
            f.write(hashlib.sha256(data).hexdigest().encode() + b"\n" + data)
        os.replace(f.name, index)
    return result


def gaps(chunk):
    for (head, width, tail), values in chunk:
        ordered = sorted(values)
        for lo, hi in zip(ordered, ordered[1:]):
            if 1 < hi - lo <= 5:
                for n in range(lo + 1, hi):
                    yield head + str(n).zfill(width) + tail


def expand(chunk):
    return list(gaps(chunk))


def families(names, prefix):
    groups = defaultdict(set)
    for name in names:
        if name.startswith(prefix):
            match = NUMBER.fullmatch(name)
            if match:
                head, digits, tail = match.groups()
                if head.startswith(prefix) and not head[-1:].isdigit():
                    groups[head, len(digits), tail].add(int(digits))
    return [(key, vals) for key, vals in groups.items() if len(vals) > 1]


def candidates(groups):
    with ProcessPoolExecutor(max_workers=2) as pool:
        # Bounded work, deterministic order and one stdout writer.
        for offset in range(0, len(groups), 1024):
            slices = [groups[i:i+256] for i in range(offset, min(offset+1024, len(groups)), 256)]
            for rows in pool.map(expand, slices):
                yield from rows


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--game", required=True, choices=[GAME])
    parser.add_argument("--kind", required=True, choices=sorted(TABLES))
    parser.add_argument("--prefix", required=True)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--measure", action="store_true")
    args = parser.parse_args()
    names = known(args.kind, args.cache)
    groups = families(names, args.prefix)
    if args.measure:
        print("known", len(names), "families", len(groups), "gaps", sum(1 for _ in gaps(groups)))
        return
    for name in candidates(groups):
        print(name)


if __name__ == "__main__":
    main()
