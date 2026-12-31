"""Extend newly confirmed BO4 paths with observed recording tails and related events.

python contrib/bo4_recording_neighbors.py findings/blkops04/sound_asset.txt | bin/windows/confirm_list.exe - --game BLKOPS04 --no-fold --label "BO4 recording neighbors" --script contrib/bo4_recording_neighbors.py

Reads a verified seed file and captured BO4 sound names from merged names,
local findings and source-verified tables. Emits candidate paths to stdout.
Reusable only for new seeds. Infer an event phrase from each relative recording
position in a sibling folder, including the replacement of a folder in the
basename. Offer each new path the takes and encoding of that event and family.
"""
from pathlib import Path
from collections import defaultdict
import sys
import re

ROOT = Path(__file__).resolve().parent
while ROOT != ROOT.parent and not (ROOT / "scripts/snapshot.py").is_file():
    ROOT = ROOT.parent
sys.path.insert(0, str(ROOT / "scripts"))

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




def parse(name):
    head, dot, ext = name.partition(".")
    body, _, file = head.rpartition("\\")
    m = re.search(r"_[0-9]{1,3}$", file)
    i = m.start() if m else len(file)
    return body, file[:i], file[i:]+dot+ext


def main():
    inputs = Inputs("BLKOPS04")
    seeds = inputs.rows("sound_asset", Path(sys.argv[1]))
    known = {n for n in inputs.names("sound_asset") | seeds
             if "\\" in n and not n.startswith("en\\")}
    seeds &= known
    tails = defaultdict(set)
    siblings = defaultdict(set)
    events = defaultdict(set)
    for name in known:
        folder, stem, tail = parse(name)
        parts = folder.split("\\")
        tails[parts[0]].add(tail)
        for i in range(1, len(parts)):
            branch = "\\".join(parts[:i])
            rel = "\\".join(parts[i+1:]+[stem])
            siblings[branch].add((parts[i],rel,tail))
        for i,ch in enumerate(stem):
            if ch == "_":
                events[parts[0],stem[:i]].add(stem[i:]+tail)
    candidates = set()
    for name in seeds:
        folder, stem, _ = parse(name)
        parts = folder.split("\\")
        candidates.update(folder+"\\"+stem+t for t in tails[parts[0]])
        for i in range(1, len(parts)):
            branch = "\\".join(parts[:i])
            for old,rel,tail in siblings[branch]:
                if not old or old == parts[i]:
                    continue
                changed = re.sub(r"(?<![a-z0-9])"+re.escape(old)+r"(?![a-z0-9])",parts[i],rel)
                candidates.add("\\".join([branch,parts[i],changed])+tail)
        for i,ch in enumerate(stem):
            if ch != "_":
                continue
            for event in events[parts[0],stem[:i]]:
                candidates.add(folder+"\\"+stem[:i]+event)
        for term in parts[1:]:
            if len(term)>2 and term in stem:
                for event in events[parts[0],term]:
                    candidates.add(folder+"\\"+stem.split(term,1)[0]+term+event)
    print("seeds",len(seeds),"known controls",len(candidates & known),
          "novel",len(candidates-known),file=sys.stderr)
    for name in sorted(candidates-known):
        print(name)


if __name__ == "__main__":
    main()
