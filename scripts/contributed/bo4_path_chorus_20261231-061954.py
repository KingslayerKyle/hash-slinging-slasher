"""Find BO4 sound siblings by changing a repeated folder and filename phrase together.

python contrib/bo4_path_chorus.py | bin/windows/confirm_list.exe - --game BLKOPS04 --no-fold --label "BO4 coupled sound path phrases and family takes" --script contrib/bo4_path_chorus.py
python contrib/bo4_path_chorus.py --game BLKOPSCW | bin/windows/confirm_list.exe - --game BLKOPSCW --label "CW coupled sound path phrases and family takes" --script contrib/bo4_path_chorus.py

Reusable. Reads captured non-dialogue files and aliases from source-verified tables,
merged BO4 names and local findings. Emits candidates to stdout and metrics to stderr.
The first alias pass found 53 of 56 paths contained recurring words. This expands
those links to phrases observed anywhere in the same sound family, with recording
tails learned from the source and donor. Pass --delta FILE to use just new origins.
BO4 found 16 names from 35,527,942 candidates and 12 from 48,075,351 with
--aliases, which selects only terms seen in aliases but absent from family files.
--linked joins a directory prefix and its corresponding recording prefix to
other observed subdirectories and event suffixes within that sound family.
Add --transfer to try only out-of-title suffix pairs translated through
matching recordings. Add --transfer-heads instead to borrow prefix pairs.
--detached transfers observed filename endings when the directory and the
recording share no significant word. Each directory owns its output set.
"""
import argparse
import collections
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
while ROOT != ROOT.parent and not (ROOT / "scripts/snapshot.py").is_file():
    ROOT = ROOT.parent
sys.path.insert(0, str(ROOT / "scripts"))
from functools import lru_cache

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




def split(n):
    m = re.fullmatch(r"(.+?)(_[0-9]{1,3})?(\..+)", n)
    return (m[1], (m[2] or "")+m[3]) if m else (n, "")


def phrases(part):
    words = part.split("_")
    for i in range(len(words)):
        for j in range(i+1, min(len(words), i+3)+1):
            x = "_".join(words[i:j])
            if x and not x.isdigit() and len(x) >= 2:
                yield x


def layouts(attached, origins=None):
    """Aggregate every source tail before deduplicating a family/layout pair."""
    groups = {}
    selected = set()
    for head, endings in sorted(attached.items()):
        fields = head.split("\\")
        base = set(phrases(fields[-1]))
        repeated = base.intersection(p for part in fields[:-1] for p in phrases(part))
        for old in sorted(repeated):
            pattern = re.compile(r"(?<![a-z0-9])" + re.escape(old) + r"(?![a-z0-9])")
            frame = pattern.sub("{}", head)
            if frame.count("{}") < 2:
                continue
            key = fields[0], frame
            terms, tails = groups.setdefault(key, (set(), set()))
            terms.add(old)
            tails.update(endings)
            if origins is None or head in origins:
                selected.add(key)
    for family, frame in sorted(selected):
        terms, tails = groups[family, frame]
        # A donor can be the original word of one head but a new word for
        # another. Reject identity only if all contributors used that word.
        yield family, frame, next(iter(terms)) if len(terms)==1 else None, tuple(sorted(tails))


@lru_cache(maxsize=4096)
def merge_tails(source, donor):
    return tuple(sorted(set(source).union(donor))) if donor else source


def init_worker(vocabulary, files, game):
    global _vocabulary, _files, _game
    _vocabulary, _files, _game = vocabulary, files, game


def expand(task):
    family, frame, skip, source = task
    batch = []
    known = 0
    for new, tails in _vocabulary[family]:
        if new == skip:
            continue
        base = frame.replace("{}", new)
        for ending in merge_tails(source, tails):
            name = base + ending
            if name in _files:
                known += 1
            else:
                batch.append(name)
    if not batch:
        return known, 0, b""
    data = "\n".join(batch) + "\n"
    if _game=="BLKOPSCW":
        data = data.replace("\\", "/")
    return known, len(batch), data.encode()


def linked_groups(attached):
    """Learn paired cuts at a shared folder term, preserving both sides of each cut."""
    groups = collections.defaultdict(lambda: collections.defaultdict(set))
    for head, endings in sorted(attached.items()):
        root, *folders, stem = head.split("\\")
        words = stem.split("_")
        for i, folder in enumerate(folders):
            tokens = set(folder.split("_"))
            for j, token in enumerate(words):
                if token not in tokens or len(token) < 2 or token.isdigit():
                    continue
                path = "\\".join([root] + folders[:i+1])
                prefix = "_".join(words[:j+1])
                branch = "".join("\\" + d for d in folders[i+1:])
                event = "".join("_" + w for w in words[j+1:])
                groups[root][path, prefix].update((branch, event+t) for t in endings)
    return groups


def linked_block(task):
    root, path, prefixes = task
    fresh = set()
    for branch, suffix in _vocabulary[root]:
        base = path + branch + "\\"
        for prefix in prefixes:
            candidate = base + prefix + suffix
            if candidate not in _files:
                fresh.add(candidate)
    data = "".join(n+"\n" for n in sorted(fresh))
    if _game == "BLKOPSCW":
        data = data.replace("\\", "/")
    return len(fresh), data.encode()


def linked(attached, files, opt):
    groups = linked_groups(attached)
    vocab = {root: sorted(set().union(*pairs.values())) for root, pairs in groups.items()}
    if opt.transfer or opt.transfer_heads:
        other = next(g for g in GAMES if g != opt.game)
        source = collections.defaultdict(set)
        for name in Inputs(other).names("sound_asset"):
            n = name.lower().replace("/", "\\")
            if not n.startswith(("en\\","vox\\")) and "\\" in n:
                head, tail = split(n)
                source[head].add(tail)
        imported = linked_groups(source)
        if opt.transfer_heads:
            for root in list(groups):
                groups[root] = {pair: None for pair in imported[root] if pair not in groups[root]}
        else:
            codecs = collections.defaultdict(collections.Counter)
            for head in sorted(source.keys() & attached.keys()):
                for tail in source[head]:
                    codecs[tail.partition(".")[2]].update(sorted(
                        {end.partition(".")[2] for end in attached[head]}))
            for root in vocab:
                options = set()
                for values in imported[root].values():
                    for branch, end in values:
                        body, _, codec = end.partition(".")
                        for new, count in codecs[codec].most_common(3):
                            if count >= 2 and new:
                                options.add((branch, body+"."+new))
                vocab[root] = sorted(options.difference(vocab[root]))
    paths = collections.defaultdict(set)
    for root, pairs in groups.items():
        for path, prefix in pairs:
            paths[root, path].add(prefix)
    tasks = ((root, path, sorted(prefixes)) for (root, path), prefixes in sorted(paths.items()))
    count = 0
    for n, block in ordered(linked_block, tasks, opt.workers, init=init_worker,
                            args=(vocab, files, opt.game)):
        sys.stdout.buffer.write(block)
        count += n
    print("paired directory cuts", len(paths), "emitted", count, file=sys.stderr)


def detached_block(task):
    root, path, prefixes = task
    used = {w for d in path.split("\\")[1:] for w in d.split("_")
            if len(w) > 1 and not w.isdigit()}
    fresh = set()
    for width, prefix in prefixes:
        for words, suffix in _vocabulary[root, width]:
            if used.isdisjoint(words):
                candidate = path + "\\" + prefix + suffix
                if candidate not in _files:
                    fresh.add(candidate)
    data = "".join(n+"\n" for n in sorted(fresh))
    if _game == "BLKOPSCW":
        data = data.replace("\\", "/")
    return len(fresh), data.encode()


def detached(attached, files, opt):
    endings = collections.defaultdict(set)
    prefixes = collections.defaultdict(set)
    for head, tails in attached.items():
        path, _, stem = head.rpartition("\\")
        root, *dirs = path.split("\\")
        if not dirs:
            continue
        words = stem.split("_")
        used = {w for d in dirs for w in d.split("_") if len(w) > 1 and not w.isdigit()}
        for i in range(1, min(len(words), 4)):
            if used.isdisjoint(words[:i]):
                prefixes[root, path].add((i, "_".join(words[:i])))
            suffix = "_" + "_".join(words[i:])
            endings[root, i].update((tuple(words[i:]), suffix+t) for t in tails)
    tasks = ((r, p, sorted(v)) for (r, p), v in sorted(prefixes.items()))
    count = 0
    for n, block in ordered(detached_block, tasks, opt.workers, init=init_worker,
                            args=(dict(endings), files, opt.game)):
        sys.stdout.buffer.write(block)
        count += n
    print("detached folders", len(prefixes), "emitted", count, file=sys.stderr)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--delta", type=Path)
    parser.add_argument("--aliases", action="store_true")
    parser.add_argument("--linked", action="store_true")
    transfer = parser.add_mutually_exclusive_group()
    transfer.add_argument("--transfer", action="store_true")
    transfer.add_argument("--transfer-heads", action="store_true")
    parser.add_argument("--detached", action="store_true")
    parser.add_argument("--game", choices=GAMES, default="BLKOPS04")
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    opt = parser.parse_args()
    if (opt.transfer or opt.transfer_heads) and not opt.linked:
        parser.error("transfer requires --linked")
    if sum([opt.linked, opt.detached, bool(opt.aliases or opt.delta)]) > 1:
        parser.error("choose one mode for recording pairs")
    inputs = Inputs(opt.game)
    files = {n.lower().replace("/", "\\") for n in inputs.names("sound_asset")}
    attached = collections.defaultdict(set)
    vocab = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for n in sorted(files):
        if n.startswith(("en\\","vox\\")) or "\\" not in n:
            continue
        head, tail = split(n)
        fields = head.split("\\")
        attached[head].add(tail)
        if opt.linked or opt.detached:
            continue
        for part in fields[1:]:
            for phrase in phrases(part):
                vocab[fields[0]][phrase][tail] += 1
    if opt.linked:
        return linked(attached, files, opt)
    if opt.detached:
        return detached(attached, files, opt)
    if opt.aliases:
        for alias in sorted(inputs.names("sound_alias")):
            root, _, text = alias.lower().partition("_")
            if root in vocab:
                for phrase in phrases(text):
                    vocab[root].setdefault(phrase, collections.Counter())
    origins = None
    if opt.delta:
        origins = {split(n.lower().replace("/", "\\"))[0]
                   for n in inputs.rows("sound_asset", opt.delta)}
    donors = {family: [(phrase, tuple(sorted(t for t, _ in tails.most_common(5))))
                       for phrase, tails in mapping.items() if bool(tails)!=opt.aliases]
              for family, mapping in vocab.items()}
    built = known = emitted = 0
    results = ordered(expand, layouts(attached, origins), opt.workers,
                      init=init_worker, args=(donors, files, opt.game))
    for hits, count, data in results:
        built += 1
        known += hits
        emitted += count
        sys.stdout.buffer.write(data)
    print("frames",built,"control rebuilds",known,"emitted",emitted,file=sys.stderr)


if __name__ == "__main__":
    main()
