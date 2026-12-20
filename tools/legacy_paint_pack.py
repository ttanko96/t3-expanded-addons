#!/usr/bin/env python3
"""The Legacy costumes' paint pack (tools/legacy/pack.py: tools/data/legacy-paint.t2l, opened by the
Tekken 2 disc), for developers.

    python tools/legacy_paint_pack.py make    [--src DIR] [--disc FILE]   the plain layers -> the pack
    python tools/legacy_paint_pack.py extract [--out DIR] [--disc FILE]   the pack -> plain layers
    python tools/legacy_paint_pack.py rebase  --old DIR --new DIR [--src DIR] [--disc FILE]
                                              a TTT1 import that changed (two rosters): the user's models' and
                                              textures' differences from the new one, as layers more; then make
    python tools/legacy_paint_pack.py check   [--disc FILE]               its layers listed (opened too, with a disc)

The plain layers: DIR/<Name>-Legacy-<k>/<layer>.png (RGBA; default workspace/dev/legacy-paint, never
committed; the recipes read it when the pack was not opened, tools/legacy/paint.py DEV_PAINT). The disc:
the one the setup knows (workspace/tekken2-disc.json) when not given. make takes the game's own pictures out of the
tiles the user painted over them (tools/legacy/stock.py: the player's TTT1 import has them), extract puts
them back. make keeps the pack as it is when its layers are the same pixels.
"""
from __future__ import annotations
import argparse, inspect, json, sys
from pathlib import Path

ADDON = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADDON / 'tools'))
from legacy import pack, paint, stock                              # noqa: E402


def known_disc() -> Path | None:
    try:
        return Path(json.loads((ADDON / 'workspace/tekken2-disc.json').read_text(encoding='utf-8'))['disc']['path'])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def rebase(src: Path, old: Path, new: Path, disc: Path) -> int:
    """The recipes run on both rosters: what P.made() gives with the old one, from the new one's source."""
    from legacy_costumes import FIGHTERS
    paint.LAYERS, plain = pack.read_folder(src), paint.made

    def run(roster: Path, costumes=None) -> dict:
        seen = {}

        def made(costume, name, source):
            entry = seen.setdefault((costume, name), [source, None])
            entry[1] = plain(costume, name, source)
            return entry[1]
        paint.made = made
        try:
            for fighter in FIGHTERS:
                if 'P.made(' not in inspect.getsource(fighter): continue
                for k, recipe, _ in fighter.COSTUMES:
                    if costumes is not None and f'{fighter.NAME}-Legacy-{k}' not in costumes: continue
                    try: recipe(roster, disc, lambda s: None)
                    except ValueError as error: print(f'{fighter.NAME} LEGACY {k}: {error}')     # its source is seen
        finally:
            paint.made = plain
        return seen

    after = run(new)
    before = run(old, {costume for (costume, _), (_, result) in after.items() if result is None})
    for (costume, name), (source, result) in sorted(after.items()):
        if result is not None: continue
        target = before.get((costume, name), (None, None))[1]
        if target is None: print(f'{costume}/{name}: not made with the old roster either'); return 1
        layer = f'{name}-{2 + len(paint.layers(costume, f"{name}-"))}'
        change = pack.difference(source, target)
        pack.write_folder({f'{costume}/{layer}': pack.as_layer(change)}, src)
        print(f'{costume}/{layer}: {len(change)} B')
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('what', choices=['make', 'extract', 'rebase', 'check'])
    ap.add_argument('--src', type=Path, default=paint.DEV_PAINT)
    ap.add_argument('--out', type=Path, default=paint.DEV_PAINT)
    ap.add_argument('--disc', type=Path)
    ap.add_argument('--old', type=Path, help='rebase: the roster whose costumes come out')
    ap.add_argument('--new', type=Path, help='rebase: the roster they are left out with')
    a = ap.parse_args(argv)
    disc = a.disc or known_disc()
    if a.what == 'check':
        _, layers = pack.header(pack.PACK.read_bytes())
        for p in layers: print(f'{p["name"]:32} {p["size"][0]:4} x {p["size"][1]:<4} {len(p["payload"]):7} B')
        print(f'{len(layers)} layers, {pack.PACK.stat().st_size} B')
        if disc:
            pack.decode(pack.PACK.read_bytes(), pack.disc_key(disc))
            print(f'opened with {disc.name}: every layer\'s pixels as packed')
        return 0
    if not disc:
        print('no Tekken 2 disc (--disc, or the setup\'s workspace/tekken2-disc.json)'); return 1
    key = pack.disc_key(disc)
    from legacy_costumes import find_ttt1
    ttt1 = find_ttt1(ADDON.parents[1])
    if not ttt1: print('no TTT1 import (the Expanded\'s setup with TTT1 makes it)'); return 1
    if a.what == 'extract':
        layers = stock.joined(pack.decode(pack.PACK.read_bytes(), key), ttt1)
        for costume, tiles in stock.REDRAWN.items():                 # the pack's are only close to the user's own: not over them
            for i in tiles:
                if (a.out / f'{costume}/tile{i:02d}.png').is_file(): layers.pop(f'{costume}/tile{i:02d}', None)
        pack.write_folder(layers, a.out)
        print(f'{len(layers)} layers into {a.out}')
        return 0
    if a.what == 'rebase':
        if not a.old or not a.new: ap.error('rebase needs --old and --new')
        return rebase(a.src, a.old, a.new, disc)
    layers = pack.read_folder(a.src)
    if not layers: print(f'no layers in {a.src}'); return 1
    layers = stock.split(layers, ttt1)
    if pack.PACK.is_file():
        try:
            old = pack.decode(pack.PACK.read_bytes(), key)
            if old.keys() == layers.keys() and all((old[n] == layers[n]).all() for n in old if old[n].shape == layers[n].shape) \
                    and all(old[n].shape == layers[n].shape for n in old):
                print(f'{pack.PACK.name}: the same {len(layers)} layers, kept'); return 0
        except ValueError:
            pass
    data = pack.encode(layers, key)
    if pack.decode(data, key).keys() != layers.keys(): raise SystemExit('the pack did not open back')
    pack.PACK.write_bytes(data)
    print(f'{pack.PACK.name}: {len(layers)} layers, {len(data)} B')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
