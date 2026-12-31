"""Borrow complete repeated BO4 sound directory names from outside their audio category.

python contrib/bo4_borrowed_folders.py --donor files | bin/windows/confirm_list.exe - --game BLKOPS04 --no-fold --script contrib/bo4_borrowed_folders.py --label "BO4 borrowed sound folder terms"
python contrib/bo4_borrowed_folders.py --game BLKOPSCW --donor aliases | bin/windows/confirm_list.exe - --game BLKOPSCW --script contrib/bo4_borrowed_folders.py --label "CW borrowed alias terms"

Reads BO4 captured names from verified tables, merged names and local findings.
Writes paths to stdout and measurements to stderr. Reusable after new sound
structures or new donor words appear. 94 of 98 initial finds required both a
new directory and a new basename. Keep the rest of the recording path fixed,
fill the directory and its basename occurrence together and exclude same-family
donors already reachable by the family-specific phrase search.
BO4 measured 4 additions from 80,972,168 file candidates, 1 from 341,904,288
visual candidates and 30 from 183,432,897 alias-only candidates.
"""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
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




def terms(s, width=3):
    words = s.split("_")
    for i in range(len(words)):
        for j in range(i+1,min(i+width,len(words))+1):
            term = "_".join(words[i:j])
            if re.fullmatch(r"[a-z0-9][a-z0-9_]+",term) and not term.isdigit():
                yield term


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--donor",choices=["files","aliases","visual"],required=True)
    parser.add_argument("--game",choices=["BLKOPS04","BLKOPSCW"],default="BLKOPS04")
    opt = parser.parse_args()
    inputs = Inputs(opt.game)
    sounds = {n.lower().replace("/", "\\") for n in inputs.names("sound_asset")}
    aliases = {n.lower() for n in inputs.names("sound_alias")}
    audio = defaultdict(set)
    speech = defaultdict(set)
    frames = defaultdict(set)
    for name in sounds:
        if name.startswith(("en\\","vox\\")) or "\\" not in name:
            continue
        head = re.sub(r"_[0-9]{1,3}$","",name.partition(".")[0])
        fields = head.split("\\")
        family = fields[0]
        for part in fields[1:]:
            audio[family].update(terms(part))
        for d in fields[1:-1]:
            if len(d)<2 or d.isdigit():
                continue
            pat = re.compile(r"(?<![a-z0-9])"+re.escape(d)+r"(?![a-z0-9])")
            if not pat.search(fields[-1]):
                continue
            frame = pat.sub("\0",name)
            if frame.count("\0")>=2:
                frames[family].add(frame.encode()+b"\n")
    for a in aliases:
        family, _, rest = a.partition("_")
        if family != "vox":
            speech[family].update(terms(rest))
    file_terms = set().union(*audio.values())
    alias_terms = set().union(*speech.values())
    donors = file_terms
    if opt.donor == "aliases":
        donors = alias_terms-file_terms
    if opt.donor == "visual":
        counts = Counter()
        for kind in ("xmodel","xanim"):
            for name in inputs.names(kind):
                n = name.lower().replace("/", chr(92))
                counts.update(set(terms(n.rpartition("\\")[2],2)))
        donors = {x for x,count in counts.items() if count>=2}-file_terms-alias_terms
    total = 0
    for family in sorted(frames):
        words = [w.encode() for w in sorted(donors-audio[family]-speech[family])]
        total += len(frames[family])*len(words)
        for frame in sorted(frames[family]):
            if opt.game=="BLKOPSCW":
                frame = frame.replace(b"\\",b"/")
            for i in range(0,len(words),4096):
                sys.stdout.buffer.write(b"".join(frame.replace(b"\0",w) for w in words[i:i+4096]))
    print(opt.donor,"donors",len(donors),"frames",sum(map(len,frames.values())),
          "emitted",total,file=sys.stderr)


if __name__ == "__main__":
    main()
