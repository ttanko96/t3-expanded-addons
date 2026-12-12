#!/usr/bin/env python3
"""The Legacy costumes' paint pack (tools/legacy/pack.py: tools/data/legacy-paint.t2l, opened by the
Tekken 2 disc), for developers.

    python tools/legacy_paint_pack.py make    [--src DIR] [--disc FILE]   the plain layers -> the pack
    python tools/legacy_paint_pack.py extract [--out DIR] [--disc FILE]   the pack -> plain layers
    python tools/legacy_paint_pack.py check   [--disc FILE]               its layers listed (opened too, with a disc)

The plain layers: DIR/<Name>-Legacy-<k>/<layer>.png (RGBA; default workspace/dev/legacy-paint, never
committed; the recipes read it when the pack was not opened, tools/legacy/paint.py DEV_PAINT). The disc:
the one the setup knows (workspace/tekken2-disc.json) when not given. make keeps the pack as it is when
its layers are the same pixels.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

ADDON = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADDON / 'tools'))
from legacy import pack, paint                                     # noqa: E402


def known_disc() -> Path | None:
    try:
        return Path(json.loads((ADDON / 'workspace/tekken2-disc.json').read_text(encoding='utf-8'))['disc']['path'])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('what', choices=['make', 'extract', 'check'])
    ap.add_argument('--src', type=Path, default=paint.DEV_PAINT)
    ap.add_argument('--out', type=Path, default=paint.DEV_PAINT)
    ap.add_argument('--disc', type=Path)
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
    if a.what == 'extract':
        layers = pack.decode(pack.PACK.read_bytes(), key)
        pack.write_folder(layers, a.out)
        print(f'{len(layers)} layers into {a.out}')
        return 0
    layers = pack.read_folder(a.src)
    if not layers: print(f'no layers in {a.src}'); return 1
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
