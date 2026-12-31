"""Fill repeated folder shapes absent in one Treyarch title with its own audio terms.

python contrib/legacy_audio_frames.py BLKOPS04 | bin/windows/confirm_list.exe - --game BLKOPS04 --no-fold --label "BO4 unseen Cold War audio layouts" --script contrib/legacy_audio_frames.py
python contrib/legacy_audio_frames.py BLKOPSCW | bin/windows/confirm_list.exe - --game BLKOPSCW --label "Cold War unseen BO4 audio layouts" --script contrib/legacy_audio_frames.py

Reads captured sound files and aliases via the verified database and per-game
merged and local names. Emits candidates on stdout and head counts on stderr.
The two games shared 5,049 recording heads in the initial measurement. Learn
encoding correspondences from those heads, then take only path layouts from
the other game that no recording in the target game already supplies.
Use --native-layouts to do the reverse, retaining target layouts and encoding
while borrowing only phrases absent from the target category's files and aliases.
Reusable after new file layouts or alias vocabulary have been recovered.
"""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import re
import sys

ROOT = Path(__file__).resolve().parent
while ROOT != ROOT.parent and not (ROOT/"scripts/snapshot.py").is_file():
    ROOT = ROOT.parent
sys.path.insert(0,str(ROOT/"scripts"))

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




def terms(part):
    tokens = part.split("_")
    for i in range(len(tokens)):
        for j in range(i+1,min(i+3,len(tokens))+1):
            t = "_".join(tokens[i:j])
            if len(t)>1 and not t.isdigit():
                yield t


def frames(head):
    fields = head.split("/")
    stem = re.sub(r"_\d{1,3}$","",fields[-1])
    shared = set(terms(stem)).intersection(t for d in fields[1:-1] for t in terms(d))
    for t in shared:
        frame = re.sub(r"(?<![a-z0-9])"+re.escape(t)+r"(?![a-z0-9])","\0",head)
        if frame.count("\0") >= 2:
            yield frame


def by_head(files):
    d = defaultdict(set)
    for n in files:
        head,sep,tail = n.partition(".")
        if "/" in head and sep and not head.startswith(("vox/","en/")):
            d[head].add(tail)
    return d


def main():
    parser = argparse.ArgumentParser()
    games = ["BLKOPSCW","BLKOPS04"]
    parser.add_argument("game",choices=games)
    parser.add_argument("--native-layouts",action="store_true")
    args = parser.parse_args()
    game = args.game
    other = next(g for g in games if g!=game)
    inputs = {g: Inputs(g) for g in games}
    files = {g: by_head(n.lower().replace("\\", "/") for n in inputs[g].names("sound_asset"))
             for g in games}
    aliases = {a.lower() for a in inputs[game].names("sound_alias")}
    source, target = files[other], files[game]
    conversions = defaultdict(Counter)
    for head in (() if args.native_layouts else sorted(source.keys() & target.keys())):
        for tail in source[head]:
            conversions[tail].update(sorted(target[head]))
    vocabulary = defaultdict(set)
    extra = defaultdict(set)
    for alias in aliases:
        root, _, rest = alias.partition("_")
        if root!="vox":
            vocabulary[root].update(terms(rest))
    for data,store in [(target,vocabulary),(source,extra)]:
        for head in data:
            root,*rest = re.sub(r"_\d{1,3}$","",head).split("/")
            for word in rest:
                store[root].update(terms(word))
    target_frames = set() if args.native_layouts else {frame for head in target for frame in frames(head)}
    borrowed = defaultdict(set)
    for head,tails in (target if args.native_layouts else source).items():
        for frame in frames(head):
            if args.native_layouts:
                target_frames.add(frame)
                borrowed[frame.partition("/")[0]].update(frame+"."+t for t in tails)
                continue
            if frame in target_frames:
                continue
            for tail in tails:
                for new,count in conversions[tail].most_common(3):
                    if count>=2:
                        borrowed[frame.partition("/")[0]].add(frame+"."+new)
    count = 0
    for family,templates in sorted(borrowed.items()):
        donors = extra[family]-vocabulary[family] if args.native_layouts else vocabulary[family]
        terms_bytes = [w.encode() for w in sorted(donors)]
        for template in sorted(templates):
            if game=="BLKOPS04":
                template = template.replace("/","\\")
            encoded = template.encode()+b"\n"
            sys.stdout.buffer.write(b"".join(encoded.replace(b"\0",term) for term in terms_bytes))
            count += len(terms_bytes)
    print("shared heads",len(source.keys() & target.keys()),"target shapes",len(target_frames),
          "borrowed with encoding",sum(map(len,borrowed.values())),"emitted",count,file=sys.stderr)


if __name__ == "__main__":
    main()
