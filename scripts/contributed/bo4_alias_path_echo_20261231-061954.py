"""Transfer BO4 and Cold War alias-family changes to repeated and split sound paths.

python contrib/bo4_alias_path_echo.py | bin/windows/confirm_list.exe - --game BLKOPS04 --no-fold --label "BO4 alias changes across path components" --script contrib/bo4_alias_path_echo.py
python contrib/bo4_alias_path_echo.py --game BLKOPSCW | bin/windows/confirm_list.exe - --game BLKOPSCW --label "CW alias changes across path components" --script contrib/bo4_alias_path_echo.py

Reads source-verified tables, local findings and merged target names, retaining only captured keys
in each pool. Writes novel candidate paths to stdout and control counts to stderr.
Reusable as new non-dialogue aliases or files supply new family relations.
An alias pair supplies a variable phrase of 1-3 words. Transfer the same change
to its matching path, including copies on both sides of a directory boundary.
Keep the original path delimiters for aligned words. No free token grid.
Initial BO4 run rebuilt 3,808 controls and added 56 from 2,312,923 candidates.
With --delta, apply the rules only to the specified target-game findings file.
With --borrow-rules, use only alias substitutions learned in the other game
that are absent from the target's corresponding family and source phrase.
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




def rules(aliases):
    frames = collections.defaultdict(set)
    for alias in aliases:
        parts = tuple(alias.split("_"))
        for i in range(1, len(parts)):
            for j in range(i + 1, min(i + 3, len(parts)) + 1):
                if len(parts) - j + i >= 2:
                    frames[parts[:i], parts[j:]].add(parts[i:j])
    index = collections.defaultdict(lambda: collections.defaultdict(set))
    for (head, tail), group in frames.items():
        if not 2 <= len(group) <= 150:
            continue
        for old in group:
            if not all(old) or (len(old) == 1 and old[0].isdigit()):
                continue
            index[old][head[0]].update(group - {old})
    return index


def derive(name, index):
    base, dot, tail = name.partition(".")
    path = re.split(r"([_\\])", base)
    words = tuple(path[::2])
    for width in (1, 2, 3):
        for pos in range(len(words) - width + 1):
            old = words[pos:pos+width]
            if old not in index or words.index(old[0]) < pos and width == 1:
                continue
            places = [k for k in range(len(words)-width+1) if words[k:k+width] == old]
            if places[0] != pos or any(b-a < width for a,b in zip(places,places[1:])):
                continue
            by_family = index[old]
            families = set(by_family) if width > 1 or len(places)>1 else set(words) & by_family.keys()
            for new in set().union(*(by_family[f] for f in families)):
                if not all(new):
                    continue
                changed = path.copy()
                for k in reversed(places):
                    start, stop = 2*k, 2*(k+width)-1
                    if len(new) == width:
                        changed[start:stop:2] = new
                    elif "\\" not in path[start:stop]:
                        changed[start:stop] = ["_".join(new)]
                    else:
                        break
                else:
                    yield "".join(changed) + dot + tail


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", choices=("BLKOPS04", "BLKOPSCW"), default="BLKOPS04")
    parser.add_argument("--delta", type=Path)
    parser.add_argument("--borrow-rules", action="store_true")
    args = parser.parse_args()
    game = args.game
    inputs = Inputs(game)
    aliases = {a.lower() for a in inputs.names("sound_alias")}
    sounds = {n.lower().replace("/", "\\") for n in inputs.names("sound_asset")}
    origins = sounds
    if args.delta:
        origins = {n.lower().replace("/", "\\") for n in inputs.rows("sound_asset", args.delta)}
        sounds.update(origins)
    index = rules(a for a in aliases if not a.startswith("vox_"))
    if args.borrow_rules:
        other = "BLKOPSCW" if game=="BLKOPS04" else "BLKOPS04"
        extra = {a.lower() for a in Inputs(other).names("sound_alias")}
        alternate = rules(a for a in extra if not a.startswith("vox_"))
        for old, families in alternate.items():
            for family, destinations in families.items():
                destinations.difference_update(index.get(old,{}).get(family,()))
        index = {k:v for k,v in alternate.items() if any(v.values())}
    results = set()
    for name in origins:
        if not name.startswith(("en\\","vox\\")) and "\\" in name:
            results.update(derive(name, index))
    print("aliases", len(aliases), "files", len(sounds), "source phrases", len(index),
          "known paths rebuilt", len(results & sounds), "novel paths", len(results-sounds),
          file=sys.stderr)
    for candidate in sorted(results-sounds):
        print(candidate if game=="BLKOPS04" else candidate.replace("\\","/"))


if __name__ == "__main__":
    main()
