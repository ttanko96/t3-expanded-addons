"""A converted TTT1 model's file (<Name>-Native-TTT1-arcade-P<n>.3dm, the Expanded's
tools/ttt1/model: PS1 format) taken apart and put together again: rows of one model with
rows of another (the Legacy costumes' grafts).

The file: a header (24 bytes: rows, ..., at 16 a pointer), 27 records of 14 words (record r:
row r's normals a, prims b, prims c, its bone words 3..11 (offset x y z, parent, rest
angles), at 12 the positions of row r + 1, at 13 a pose table (a hand's: pointers into that
positions block)), then the blocks those words point at. Its relocations (.relocs): the
byte offsets of every pointer word (the header's, the records', the pose tables').

The rows are drawn in order; a row's positions list may borrow slots of the scratch an
earlier row left (g1) and entries of the cache (g2), and its tails weld its own vertices to
them or write them (tools/ttt1/model/simulate.py replays it).
"""
from __future__ import annotations
import struct, sys
from pathlib import Path

EXPANDED = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(EXPANDED / 'tools/ttt1/model'), str(EXPANDED / 'tools/ttt1')]
import fmt as F                                                   # noqa: E402

RECORDS, RECORD_WORDS, HEADER = 27, 14, 24
POINTERS = (0, 1, 2, 12, 13)


def records(m: bytes) -> list[list[int]]:
    return [list(F.row(m, r)) for r in range(RECORDS)]


def block(m: bytes, offset: int) -> bytes:
    return F.block(m, offset) if offset > 2 else b''


class Graft:
    """A model being put together: each pointer word names a (source model, offset) block,
    or new bytes; build() lays the blocks out and writes the relocations."""

    def __init__(self, base: bytes):
        self.header = bytearray(base[:HEADER])
        self.recs = records(base)
        self.src: dict[tuple, object] = {}      # (record, word) -> (model bytes, offset) | bytes
        self.like: dict[tuple, tuple] = {}      # new bytes laid out as a source block (a pose table's targets)
        for r in range(RECORDS):
            for k in POINTERS:
                if self.recs[r][k] > 2:
                    self.src[(r, k)] = (base, self.recs[r][k])

    def take(self, r: int, k: int, model: bytes):
        """Record r's pointer word k as `model` has it (its block, or none)."""
        self.like.pop((r, k), None)
        o = F.row(model, r)[k]
        if o > 2: self.src[(r, k)] = (model, o)
        else: self.src.pop((r, k), None)
        self.recs[r][k] = o if o <= 2 else -1

    def put(self, r: int, k: int, data: bytes | None, like: tuple | None = None):
        """New bytes for record r's word k (like: the (model, offset) block they are laid out as)."""
        self.like.pop((r, k), None)
        if like: self.like[(r, k)] = like
        if data: self.src[(r, k)] = bytes(data)
        else: self.src.pop((r, k), None); self.recs[r][k] = 0

    def build(self) -> tuple[bytes, bytes]:
        out = bytearray(self.header) + bytes(RECORDS * RECORD_WORDS * 4)
        placed: dict[object, int] = {}           # source key -> new offset
        relocs = {16}
        tables = []
        # positions first (as the converter lays them), then the rest
        order = sorted(self.src, key=lambda rk: (rk[1] != 12, rk))
        for rk in order:
            s = self.src[rk]
            key = (id(s[0]), s[1]) if isinstance(s, tuple) else ('new', rk)
            if key not in placed:
                data = block(*s) if isinstance(s, tuple) else s
                while len(out) % 4: out.append(0)
                placed[key] = len(out)
                out += data
            self.recs[rk[0]][rk[1]] = placed[key]
            relocs.add(HEADER + rk[0] * RECORD_WORDS * 4 + rk[1] * 4)
            if rk[1] == 13: tables.append(rk)
        # a pose table's pointers into its positions block (the record's word 12, the next row's)
        for r, _ in tables:
            s, t = self.src[(r, 13)], self.like.get((r, 12), self.src.get((r, 12)))
            at = self.recs[r][13]
            if not (isinstance(s, tuple) and isinstance(t, tuple) and s[0] is t[0]):
                raise ValueError(f'record {r}: a pose table without its own positions block')
            n = len(block(*s)) // 4
            for i in range(n):
                v = struct.unpack_from('<I', out, at + 4 * i)[0]
                struct.pack_into('<I', out, at + 4 * i, v - t[1] + self.recs[r][12])
                relocs.add(at + 4 * i)
        while len(out) % 4: out.append(0)
        for r in range(RECORDS):
            struct.pack_into('<14i', out, HEADER + r * 56, *self.recs[r])
        return bytes(out), b''.join(struct.pack('<I', x) for x in sorted(relocs))
