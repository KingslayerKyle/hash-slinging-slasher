"""Project a sound alias onto a split directory and an independent event filename.

python contrib/legacy_alias_partition.py BLKOPS04 | bin/windows/confirm_list.exe - --game BLKOPS04 --no-fold --label "BO4 alias partition layouts" --script contrib/legacy_alias_partition.py
python contrib/legacy_alias_partition.py BLKOPSCW | bin/windows/confirm_list.exe - --game BLKOPSCW --label "CW alias partition layouts" --script contrib/legacy_alias_partition.py

Reads source-verified tables and held names from the target's merged and local
files. Emits candidates on stdout. Reusable when new alias or event pairs appear.
Evidence is a real alias containing both a non-root folder and the separate
recording stem. Keep the surrounding alias terms fixed, repartition the middle
of its siblings at all token boundaries and retain each witnessed recording tail.
"""
import argparse
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
while ROOT != ROOT.parent and not (ROOT/"scripts/snapshot.py").is_file():
    ROOT = ROOT.parent
sys.path.insert(0,str(ROOT/"scripts"))

# Included for use from the timestamped contribution directory.
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from itertools import islice
import multiprocessing


def batches(items, size):
    source = iter(items)
    while batch := list(islice(source, size)):
        yield batch


def ordered(function, source, workers, *, init=None, args=()):
    """Keep at most two tasks per worker in flight, including finished results."""
    if workers == 1:
        if init:
            init(*args)
        yield from map(function, source)
        return
    if workers != 2:
        raise ValueError("Expected one or two workers")
    source = iter(source)
    with ProcessPoolExecutor(max_workers=workers, initializer=init, initargs=args,
                             mp_context=multiprocessing.get_context("spawn")) as pool:
        pending = deque(pool.submit(function, task) for task in islice(source, workers * 2))
        while pending:
            yield pending.popleft().result()
            for task in source:
                pending.append(pool.submit(function, task))
                break



# Included for use from the timestamped contribution directory.
import hashlib
import json
import os
from pathlib import Path
import tempfile

import snapshot
import settings

GAMES = ("BLKOPS04", "BLKOPSCW")
TABLES = {"sound_asset": "fnv1a_xsounds", "sound_alias": "fnv1a_soundbanks_aliases",
          "xmodel": "fnv1a_xmodels", "xanim": "fnv1a_xanims"}


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def cached(directory, key, build):
    """Use data, never executable objects, and atomically replace bad entries."""
    token = hashlib.sha256(json.dumps(key).encode()).hexdigest()
    path = directory / (token + ".json")
    try:
        header, data = path.read_bytes().split(b"\n", 1)
        if header == hashlib.sha256(token.encode() + data).hexdigest().encode():
            return json.loads(data)
    except (FileNotFoundError, ValueError):
        pass
    value = build()
    data = json.dumps(value, separators=(",", ":")).encode()
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
        tmp.write(hashlib.sha256(token.encode() + data).hexdigest().encode() + b"\n")
        tmp.write(data)
    try:
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    return value


class Inputs:
    """One instance per game per invocation, shared by all parent-side stages."""

    def __init__(self, game):
        if game not in GAMES:
            raise ValueError("Expected BLKOPS04 or BLKOPSCW")
        self.game = game
        self.cache = Path(os.getenv("SLASHER_AUDIO_CACHE", ROOT / "logs/audio-cache"))
        self.capture = Path(settings.path("snapshots", "snapshots")) / (game.lower() + ".ids")
        self.key = [game, digest(self.capture), snapshot.POOLS[game],
                    digest(Path(snapshot.__file__)), digest(Path(__file__))]
        self._pools = None

    def _load(self):
        shot = snapshot.read(self.capture)
        if shot.game != self.game:
            raise ValueError(f"Unexpected game {shot.game} in {self.capture}")
        pools = shot.by_pool()
        return {kind: pools[kind] for kind in TABLES}

    def ids(self, kind):
        if self._pools is None:
            pools = cached(self.cache, self.key + ["ids"], self._load)
            self._pools = {k: frozenset(v) for k, v in pools.items()}
        return self._pools[kind]

    def key_for(self, kind, name):
        fn = (snapshot.fnv1a_nofold if self.game == "BLKOPS04" and kind == "sound_asset"
              else snapshot.fnv1a)
        return fn(name) & snapshot.ID_MASK

    def rows(self, kind, path, *, historical=False):
        ids = self.ids(kind)
        values = set()
        with path.open(encoding="utf8") as source:
            for number, row in enumerate(source, 1):
                if not row.strip():
                    continue
                raw, sep, name = row.strip().partition(",")
                try:
                    key = int(raw, 16)
                except ValueError:
                    key = None
                if not sep or not name or key is None:
                    raise ValueError(f"Malformed row in {path} at {number}")
                if historical and key not in ids:
                    continue  # A merged row can belong to a retired capture.
                if key not in ids or self.key_for(kind, name) != key:
                    raise ValueError(f"Unverified {self.game} {kind} in {path} at {number}")
                values.add(name)
        return values

    def local(self, kind="sound_asset"):
        path = Path(settings.path("findings", "findings")) / self.game.lower() / (kind + ".txt")
        return self.rows(kind, path) if path.is_file() else set()

    def names(self, kind, *, include_local=True):
        table = TABLES[kind]
        db = Path(settings.tables_csv()) / (table + ".csv")
        merged = ROOT / "all_names" / self.game.lower() / (kind + ".txt")
        key = self.key + [kind, table, digest(db), digest(merged) if merged.is_file() else None]

        def build():
            ids = self.ids(kind)
            values = {n for n in snapshot.table_names(table) if self.key_for(kind, n) in ids}
            if merged.is_file():
                values.update(self.rows(kind, merged, historical=True))
            if digest(db) != key[-2] or (digest(merged) if merged.is_file() else None) != key[-1]:
                raise RuntimeError("Input changed during cache build")
            return sorted(values)

        seeds = set(cached(self.cache, key, build))
        if include_local:
            seeds.update(self.local(kind))
        return seeds




def init_worker(family, files, game):
    global _family, _files, _game
    _family, _files, _game = family, files, game
    donor_options.cache_clear()


@lru_cache(maxsize=8)
def donor_options(key):
    root, *context = key
    return options(_family[root], *context)


def expand(task):
    """All frames for a given option set share one sorted donor list."""
    key, templates = task
    root = key[0]
    output = []
    for first, second in donor_options(key):
        for frame in templates:
            path = frame.replace("\x01", first).replace("\x02", second)
            if path not in _files:
                if _game == "BLKOPS04":
                    path = path.replace("/", "\\")
                output.append(path.encode())
    return root, b"\n".join(output)


def options(aliases, pre, gap, post, reverse):
    pairs = set()
    for words in aliases:
        if words[:len(pre)] != pre or (post and words[-len(post):] != post):
            continue
        middle = words[len(pre):len(words)-len(post)]
        for i in range(1, len(middle)-len(gap)):
            if middle[i:i+len(gap)] == gap:
                a, b = "_".join(middle[:i]), "_".join(middle[i+len(gap):])
                if a and b:
                    pairs.add((b, a) if reverse else (a, b))
    return sorted(pairs)


def unique_batches(results):
    # The root is literal in every template. Ordered tasks keep its batches
    # contiguous, so exact duplicate suppression needs only one family's set.
    seen = set()
    active = None
    for root, data in results:
        if root != active:
            seen.clear()
            active = root
        lines = data.splitlines()
        fresh = []
        for line in lines:
            if line not in seen:
                seen.add(line)
                fresh.append(line)
        if fresh:
            yield len(fresh), b"\n".join(fresh) + b"\n"


def spans(s):
    words = s.split("_")
    for i in range(len(words)):
        for j in range(i+1,min(i+4,len(words))+1):
            yield tuple(words[:i]), "_".join(words[i:j]), tuple(words[j:])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("game", choices=GAMES)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    inputs = Inputs(args.game)
    files = {n.lower().replace("\\","/") for n in inputs.names("sound_asset")}
    aliases = {n.lower() for n in inputs.names("sound_alias")}
    family = defaultdict(list)
    by_folder = defaultdict(set)
    for alias in sorted(aliases):
        root,_,rest = alias.partition("_")
        if root=="vox" or not rest:
            continue
        family[root].append(tuple(rest.split("_")))
        for left,folder,right in spans(rest):
            by_folder[root,folder].add((left,right))
    layouts = defaultdict(set)
    controls = set()
    for n in sorted(files):
        if "/" not in n or n.startswith(("vox/","en/")):
            continue
        head = re.split(r"(?:_[0-9]{1,3})?\.",n,1)[0]
        fields = head.split("/")
        root,base = fields[0],fields[-1]
        for pos,folder in enumerate(fields[1:-1],1):
            if len(folder)<2 or folder.isdigit() or "_"+folder+"_" in "_"+base+"_":
                continue
            for event in {base,base.removeprefix(root+"_")}:
                if len(event)<2:
                    continue
                prefix = base[:-len(event)]
                template = fields.copy()
                template[pos] = "\x01"
                template[-1] = prefix+"\x02"
                frame = "/".join(template)+n[len(head):]
                for left,right in by_folder[root,folder]:
                    for reverse,words in [(False,right),(True,left)]:
                        size = len(event.split("_"))
                        for index in range(len(words)-size+1):
                            if "_".join(words[index:index+size])!=event:
                                continue
                            if reverse:
                                pre,gap,post = left[:index],left[index+size:],right
                            else:
                                pre,gap,post = left,right[:index],right[index+size:]
                            layouts[root,pre,gap,post,reverse].add(frame)
                            controls.add(n)
    emitted = 0
    jobs = ((key, block) for key, frames in sorted(layouts.items())
            for block in batches(sorted(frames), 8))
    results = ordered(expand, jobs, args.workers, init=init_worker,
                      args=(dict(family), files, args.game))
    for count, block in unique_batches(results):
        sys.stdout.buffer.write(block)
        emitted += count
    print("controls",len(controls),"layouts",sum(map(len,layouts.values())),"emitted",emitted,file=sys.stderr)


if __name__=="__main__":
    main()
