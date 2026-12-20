"""Devil's Legacy costumes, on the TTT1 models (a guest's; the user's request, 2026-12-18,
docs/handoffs/handoff_legacy_costumes.md).

LEGACY 1, KAZUYA: the user's own costume (the TMST Editor; the TMST-Workspace's Devil-TTT1-arcade-P1-Kazuya-V2):
Devil in Kazuya's trousers (white, a black belt) and gloves (red), made again from the player's TTT1 import,
Devil's P1 and Kazuya's P1 as the cabinet has them (the Jarkins add-on puts another Devil P1 over a build's and
keeps the cabinet's in mods/jarkins-stock: taken from there then):
- the model and the textures: the paint pack's layers "model" and "tim", the differences between SOURCES' files
  (.3dm, .tim, one after the other) and the user's, byte for byte (paint.made): the pack holds what is the
  user's only;
- .relocs from the model's pointers; .face P1's; .acc P1's first four springs, the belt's among them (BELT).
Without the Tekken 2 disc the costume is left out (the pack opens with it).
"""
from __future__ import annotations
import struct
from pathlib import Path

from . import paint as P, yoshimitsu as Y

NAME = 'Devil'
P1 = 'Devil-TTT1-arcade-P1'
SOURCES = (P1, 'Kazuya-TTT1-arcade-P1')
# .acc (ACC1, tools/ttt1/accessories.py): the first bone's entry (none on P1): its number, its twelve words.
BELT = (18, 0, 32, 2, 192, 24, 128, 192, 0, 0, 0, 0, 0, 0)


def source(ttt1: Path, ext: str, stock: Path | None = None) -> bytes:
    """What the layers' differences are from (Devil's file from `stock` when given)."""
    return b''.join(((stock or ttt1) if n == P1 else ttt1).joinpath(f'{n}.{ext}').read_bytes() for n in SOURCES)


def _made(ttt1: Path, ext: str, costume: str, name: str) -> bytes:
    try:
        return P.made(costume, name, source(ttt1, ext))
    except ValueError:
        stock = ttt1.parent / 'jarkins-stock'
        if not (stock / f'{P1}.{ext}').is_file(): raise
        return P.made(costume, name, source(ttt1, ext, stock))


def kazuya(ttt1: Path, t2_disc=None, say=print) -> dict[str, bytes]:
    """LEGACY 1's files (extension -> bytes) from the TTT1 import's folder and the paint pack."""
    costume = f'{NAME}-Legacy-1'
    made = {ext: _made(ttt1, ext, costume, name)
            for ext, name in (('3dm', 'model'), ('tim', 'tim'))}
    acc = bytearray(Y.four_springs((ttt1 / f'{P1}.acc').read_bytes()))
    struct.pack_into('<14H', acc, 8, *BELT)
    return {**made, 'relocs': Y.relocs(made['3dm']), 'face': (ttt1 / f'{P1}.face').read_bytes(), 'acc': bytes(acc)}


COSTUMES = [(1, kazuya, 'KAZUYA')]
