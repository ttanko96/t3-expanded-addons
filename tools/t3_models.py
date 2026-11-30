"""Tekken 3's own (PS1) models for the Skin Selector's preview (src/skins/tmst_skins.c),
from the player's Tekken 3 disc (the one the Expanded runs): the two stock fighters
TTT1 has none of, Gon and Dr. Bosconovitch (the user's report 2026-11-29: their P1
and P2 rows showed no model), and the costumes the Expanded's seven skins are drawn
over (F5: an EXTRA row's preview, the skin's atlas on the PS1 costume's textures;
their keys as tmst_skins.c names them): workspace/skins/t3-models/
<key>-p<n>.3dm (the model), <key>-p<n>.arc (its textures, the TIMs from byte
48) and <key>-p<n>.t3m (its stance: the motion bank's first clip, F4c), read by
src/skins/tmst_skins_preview.c as a Tekken 3 model of its own, posed by the
game's own routines (src/skins/tmst_mips.c).

Where (measured 2026-11-29, docs/handoffs/handoff_skin_selector.md F4):
TEKKEN3/TEKKEN3.BNS, the entries' table as tools/t3_portraits.py reads it; each
model a group of 4 entries, not packed: the model ('3DMK' at byte 8), a VAB,
the costume's archive (5 files, the first at byte 48), a motion bank (sections'
offsets from byte 4, the clips the seventh). The stance: the clips each fighter
plays standing in a fight, measured 2026-11-30 (actor +0x1880 -> record -> clip,
the clip's bytes found in TEKKEN3.BNS, docs/handoffs test-scripts/skins/t1.py):
STANCES, the bank (by default the model's, its entry + 3; Dr. B's another, 279,
where his records with the flag 0x40000000 point: his crouch, measured in the fight with down held, the user's request) and the clips' offsets in it,
in the order played (Eddy's ginga three: 38 + 76 + 38 frames, as his cabinet's).
A clip: frames (byte 0), 49 channels' kinds (bytes 1..49: how many halfwords
each takes), the halfwords; the .t3m file the clips one after another. Gon's
P1 239 and P2 243, Dr. B's P1 247 and P2 251 (no third costume on the disc for
either); the skins' costumes: Nina's P2 115 (White Satin), Xiaoyu's P1 127 (Cherry
Blossom), Anna's P1 215 (Jessica Rabbit), Kuma's P1 159 (Polar Bear), Eddy's P1 135
(Monochrome), Julia's P1 151 (Blue Turquoise), Heihachi's P2 179 (Tiger Coat).

Supported: Tekken 3 USA (SLUS-00402), as tools/t3_portraits.py.
"""
from __future__ import annotations
import struct
from pathlib import Path
from disc_image import DiscError, open_disc
from t3_portraits import BNS, EXE, find_disc, table

VERSION = 5
OUT = 'addons/tmst/workspace/skins/t3-models'
MODELS = {('gon', 1): 239, ('gon', 2): 243, ('drb', 1): 247, ('drb', 2): 251,
          ('nina', 2): 115, ('xiaoyu', 1): 127, ('anna', 1): 215, ('kuma', 1): 159, ('eddy', 1): 135,
          ('julia', 1): 151, ('heihachi', 2): 179}
ARC_FROM_MODEL, BANK_FROM_MODEL = 2, 3
STANCES = {'gon': (None, [0x136F0]), 'drb': (279, [0x2400E]), 'nina': (None, [0x119DE]), 'xiaoyu': (None, [0x1384E]),
           'anna': (None, [0x23FD0]), 'kuma': (None, [0xC53E]), 'eddy': (None, [0x158EE, 0x15AA8, 0x15DC4]),
           'julia': (None, [0xD74E]), 'heihachi': (None, [0xE866])}

__all__ = ['VERSION', 'OUT', 'MODELS', 'find_disc', 'check_model', 'check_arc', 'convert']


def check_model(data: bytes) -> None:
    if len(data) < 24 + 56 or data[8:12] != b'3DMK':
        raise ValueError('not a Tekken 3 model (no 3DMK)')
    rows, = struct.unpack_from('<I', data, 0)
    if not 0 < rows <= 64 or 24 + rows * 56 > len(data):
        raise ValueError(f'a model of {rows} rows')


def clip_at(bank: bytes, at: int) -> bytes:
    """The clip at `at` in a motion bank, its bytes."""
    if at + 50 > len(bank) or not bank[at]:
        raise ValueError('no clip there')
    size = 50 + 2 * sum(bank[at + 1:at + 50])
    if at + size > len(bank):
        raise ValueError('the clip cut short')
    return bank[at:at + size]


def check_arc(data: bytes) -> None:
    if len(data) < 56 or struct.unpack_from('<2I', data, 0)[1] != 48 or struct.unpack_from('<I', data, 48)[0] != 16:
        raise ValueError('not a costume archive (no TIM at byte 48)')


def convert(disc_path, out: Path, say=print) -> list[str]:
    """The models and their archives into out (written over); their file names."""
    with open_disc(disc_path) as disc:
        exe = disc.read_file(EXE)
        bns = disc.locate(BNS)
        if exe is None or bns is None:
            raise DiscError(f'{Path(disc_path).name} is not Tekken 3 (no {EXE} or {BNS})')
        entries = table(exe)

        def entry(i: int) -> bytes:
            sector, size = entries[i]
            return b''.join(disc.read(bns[0] + sector + k) for k in range(-(-size // 2048)))[:size]

        out.mkdir(parents=True, exist_ok=True)
        names = []
        for (key, n), first in MODELS.items():
            model, arc = entry(first), entry(first + ARC_FROM_MODEL)
            try:
                check_model(model)
                check_arc(arc)
                where, offsets = STANCES[key]
                bank = entry(where if where is not None else first + BANK_FROM_MODEL)
                clip = b''.join(clip_at(bank, o) for o in offsets)
            except ValueError as error:
                say(f'Tekken 3 models: {key} P{n}: {error}; left out')
                continue
            (out / f'{key}-p{n}.3dm').write_bytes(model)
            (out / f'{key}-p{n}.arc').write_bytes(arc)
            (out / f'{key}-p{n}.t3m').write_bytes(clip)
            names += [f'{key}-p{n}.3dm', f'{key}-p{n}.arc', f'{key}-p{n}.t3m']
    say(f'Tekken 3 models: {len(names) // 3} of {len(MODELS)} written')
    return names


if __name__ == '__main__':
    import sys
    root = Path(__file__).resolve().parents[3]
    disc = Path(sys.argv[1]) if len(sys.argv) > 1 else find_disc(root)
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else root / OUT
    if not disc:
        sys.exit('no Tekken 3 disc (game.toml)')
    convert(disc, out)
