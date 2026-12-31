"""Check related takes and cross-game counterparts of fresh BO4 or Cold War recordings.

python contrib/legacy_recording_bridge.py BLKOPSCW | bin/windows/confirm_list.exe - --game BLKOPSCW --script contrib/legacy_recording_bridge.py --label "Cold War recording counterparts"
python contrib/legacy_recording_bridge.py BLKOPS04 | bin/windows/confirm_list.exe - --game BLKOPS04 --no-fold --script contrib/legacy_recording_bridge.py --label "BO4 recording counterparts"

Reads verified local sound findings from both games. Learns take and encoding
suffixes separately per category from target-held tables and merged names.
Only emits novel candidates to stdout. Reusable when the source findings grow.
"""
import argparse
from collections import defaultdict
from pathlib import Path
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




def load_inputs(game, selection=None):
    """Read each capture once and validate optional selectors by key and spelling."""
    inputs = {g: Inputs(g) for g in GAMES}
    local = {g: obj.local() for g, obj in inputs.items()}
    target = inputs[game].names("sound_asset", include_local=False) | local[game]
    sources = set.union(*local.values())
    if selection:
        verified = {(inputs[g].key_for("sound_asset", n), n)
                    for g, names in local.items() for n in names}
        selected = set()
        for line in selection.read_text(encoding="utf8").splitlines():
            key, _, name = line.strip().partition(",")
            if (int(key, 16), name) not in verified:
                raise ValueError(f"Unverified recording in {selection}")
            selected.add(name)
        sources &= selected
    return ({n.replace(chr(92), "/") for n in target},
            {n.replace(chr(92), "/") for n in sources})


def parts(n):
    core = re.split(r"(?:_[0-9]{1,3})?\.",n,maxsplit=1)[0]
    return core, n[len(core):]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("game",choices=GAMES)
    parser.add_argument("--new-only",type=Path,help="only these verified source rows")
    args = parser.parse_args()
    target, sources = load_inputs(args.game, args.new_only)
    tails = defaultdict(set)
    by_event = defaultdict(set)
    for n in target:
        if n.startswith(("vox/","en/")) or "/" not in n:
            continue
        core, suffix = parts(n)
        tails[core.partition("/")[0]].add(suffix)
        by_event[core.rpartition("/")[2].split("_")[-1]].add(suffix)
    out = set()
    for n in sources:
        core, _ = parts(n)
        for suffix in tails[core.partition("/")[0]] | by_event[core.rpartition("/")[2].split("_")[-1]]:
            out.add(core+suffix)
    print("sources",len(sources),"controls",len(out&target),"novel",len(out-target),file=sys.stderr)
    for n in sorted(out-target):
        print(n.replace("/","\\") if args.game=="BLKOPS04" else n)


if __name__ == "__main__":
    main()
