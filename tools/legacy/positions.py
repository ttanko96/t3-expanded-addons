"""A row's positions block (the converted model's PS1 format, tools/ttt1/model/fmt.py
parse_d): a header word (2 + 2 x the borrowed slots), the scratch slots it borrows (g1,
bytes 2 x (slot + 1)), the cache entries it borrows (g2, bytes 2 x entry), its own vertices
(4 halfwords), then six tail groups (five of 9-bit fields: byte 2 x entry, 0x100 the weld's
flag; one of 2-bit fields). A hand's block holds several such lists one after another."""
from __future__ import annotations
import struct, sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[4] / 'tools/ttt1/model')]
import simulate as SM                                            # noqa: E402


def parse(b: bytes) -> list[dict]:
    return SM.variants(b, False)


def _fields(vals, bits):
    per = 3 if bits == 9 else 16
    out = struct.pack('<I', len(vals))
    for i in range(0, len(vals), per):
        w = 0
        for k, v in enumerate(vals[i:i + per]): w |= (v & ((1 << bits) - 1)) << (bits * k)
        out += struct.pack('<I', w)
    return out


def _pad(b: bytes) -> bytes:
    return b + bytes(-len(b) % 4)


def pack(a: dict) -> bytes:
    out = struct.pack('<I', 2 + 2 * (len(a['g1']) + len(a['g2'])))
    for g in (a['g1'], a['g2']):
        out += struct.pack('<I', len(g)) + _pad(bytes(g))
    out += struct.pack('<I', len(a['verts'])) + b''.join(struct.pack('<4h', *v[:3], 0) for v in a['verts'])
    for g in range(5): out += _fields(a['tails'][g], 9)
    return out + _fields(a['tails'][5], 2)


def pack_all(lists: list[dict]) -> bytes:
    return b''.join(pack(a) for a in lists)
