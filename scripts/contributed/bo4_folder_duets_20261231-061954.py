"""Transfer two BO4 sound folders and both matching pieces of the filename together.

python contrib/bo4_folder_duets.py | bin/windows/confirm_list.exe - --game BLKOPS04 --no-fold --label "BO4 paired sound directory transfers" --script contrib/bo4_folder_duets.py
python contrib/bo4_folder_duets.py --game BLKOPSCW | bin/windows/confirm_list.exe - --game BLKOPSCW --label "CW paired sound directory transfers" --script contrib/bo4_folder_duets.py

Reads captured BO4 file and alias names from the tables, merged names and findings.
Prints paths to stdout and counts to stderr. Reusable after new folder relations.
Of the first 103 sound recoveries, 35 copied two or more non-root folders into
the filename. Borrow ordered pairs from one real alias, folder chain or basename,
keeping the transfer consistent even across intervening words or reversed roles.
Initial BO4 pass found five sound files from 66,533,117 candidates.
"""
import argparse
from collections import defaultdict
from itertools import combinations
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
while ROOT != ROOT.parent and not (ROOT / "scripts/snapshot.py").is_file():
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




def pairs(text):
    parts = text.split("_")
    for i in range(len(parts)-1):
        for j in range(i+1,min(i+3,len(parts))):
            first = "_".join(parts[i:j])
            for k in range(j,min(j+3,len(parts))):
                for end in range(k+1,min(k+3,len(parts)+1)):
                    second = "_".join(parts[k:end])
                    if first and second and first != second:
                        yield first,second


def whole(word):
    return re.compile(r"(?<![a-z0-9])"+re.escape(word)+r"(?![a-z0-9])")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--game",choices=("BLKOPS04","BLKOPSCW"),default="BLKOPS04")
    game = parser.parse_args().game
    inputs = Inputs(game)
    files = {n.lower().replace("/", "\\") for n in inputs.names("sound_asset")}
    aliases = {n.lower() for n in inputs.names("sound_alias")}
    donors = defaultdict(set)
    frames = defaultdict(lambda:defaultdict(set))
    for alias in aliases:
        category,_,words = alias.partition("_")
        if category != "vox":
            donors[category].update(pairs(words))
    for n in files:
        if n.startswith(("en\\","vox\\")) or "\\" not in n:
            continue
        chunks = n.partition(".")[0].split("\\")
        family = chunks[0]
        stem = re.sub(r"_[0-9]{1,3}$","",chunks[-1])
        donors[family].update(pairs(stem))
        donors[family].update(combinations(chunks[1:-1],2))
        available = [d for d in chunks[1:-1] if len(d)>1 and whole(d).search(stem)]
        for a,b in combinations(available,2):
            if a==b:
                continue
            for left,right in [(a,b),(b,a)]:
                partial = whole(left).sub("\x01",n)
                frame = whole(right).sub("\x02",partial)
                if frame.count("\x02")<2:
                    continue
                frames[family][(frame+"\n").encode()].add((left.encode(),right.encode()))
    controls = emitted = 0
    for family,shapes in sorted(frames.items()):
        options = sorted({(a.encode(),b.encode()) for a,b in donors[family] if a and b and a!=b})
        for frame, originals in sorted(shapes.items()):
            lefts = {a for a,b in originals}
            rights = {b for a,b in originals}
            controls += len(originals.intersection(options))
            if game=="BLKOPSCW":
                frame = frame.replace(b"\\",b"/")
            batch = [frame.replace(b"\x01",a).replace(b"\x02",b) for a,b in options
                     if a not in lefts and b not in rights]
            emitted += len(batch)
            sys.stdout.buffer.write(b"".join(batch))
    print("paired shapes",sum(map(len,frames.values())),"controls",controls,
          "emitted",emitted,file=sys.stderr)


if __name__ == "__main__":
    main()
