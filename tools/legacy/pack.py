"""The Legacy costumes' paint pack (the user's, 2026-12-12: "ezek a png-k legyenek titkosítottak"):
the user's own paint the recipes lay over theirs (per costume its touch-up layers, tileNN, and King's
LEGACY 1 materials: denim, cream, tie, watch; Yoshimitsu's, Armor King's, Anna's, Kazuya's, Devil's and Wang's models' changes, "model"; Devil's and Wang's textures', "tim"), one file, tools/data/legacy-paint.t2l, opened by the
player's Tekken 2 disc, as the Remake's picture patches (tools/t2_remake_patch.py) are.

Each layer is an RGBA picture at texel size (alpha 0: the recipe's paint stays), kept as a lossless
PNG mixed with a key stream (a tile painted over one of the game's holds no picture of it: "stockNN",
tools/legacy/stock.py); without the disc a layer is noise. With it, the pack opens in memory
(no plain picture is written), each layer's pixels checked by their SHA-256.

The key: SHA-256 of "TMST legacy paint key" and the bytes of two TIMs the recipes already find on
the disc (tools/legacy/tekken2.py: Heihachi's tiger, Law's vest's front; found by header and SHA-256,
the European and the USA disc alike, so one key opens both). The repository holds those TIMs'
SHA-256 only, which does not give the key. The key stream: SHAKE-256 of the key and the layer's name.

A pack:
  "T2LEGP01"; u32 layers; 16 bytes the key's check (SHA-256 of "TMST legacy paint check" and the key);
  per layer: u16 its name's length, the name (UTF-8, "<Name>-Legacy-<k>/<layer>"), padded to 4;
  u32 width, height, the payload's length; 32 bytes the pixels' SHA-256; the payload (the PNG, mixed),
  padded to 4.
"""
from __future__ import annotations
import hashlib, io, struct
from pathlib import Path

import numpy as np

MAGIC = b'T2LEGP01'
PACK = Path(__file__).resolve().parents[1] / 'data' / 'legacy-paint.t2l'
_keys: dict = {}


def disc_key(disc: Path) -> bytes:
    """The key the player's Tekken 2 disc gives (ValueError: not a disc that has them)."""
    disc = Path(disc)
    if disc in _keys: return _keys[disc]
    from . import tekken2 as T2
    from disc_image import DiscError
    try:
        with T2.open_disc(disc) as d:
            bns = d.read_file(T2.BNS)
    except (DiscError, OSError) as error:
        raise ValueError(f'{disc.name}: {error}') from None
    if not bns: raise ValueError(f'{disc.name}: no {T2.BNS}')
    tiger = T2._find(bns, T2.TIGER_HEAD, T2.TIGER_SIZE, T2.TIGER_SHA)
    vest = T2._find(bns, *T2.LAW_FRONT)
    if tiger is None or vest is None:
        raise ValueError(f'{disc.name}: not the Tekken 2 disc the paint pack opens with (another version?)')
    h = hashlib.sha256(b'TMST legacy paint key')
    h.update(tiger); h.update(vest)
    _keys[disc] = h.digest()
    return _keys[disc]


def check_of(key: bytes) -> bytes:
    return hashlib.sha256(b'TMST legacy paint check' + key).digest()[:16]


def mixed(data: bytes, key: bytes, name: str) -> bytes:
    """data XOR the key stream (both ways)."""
    stream = hashlib.shake_256(key + name.encode('utf-8')).digest(len(data))
    return (np.frombuffer(data, np.uint8) ^ np.frombuffer(stream, np.uint8)).tobytes()


def digest(img: np.ndarray) -> bytes:
    return hashlib.sha256(struct.pack('<2I', img.shape[1], img.shape[0]) + np.ascontiguousarray(img).tobytes()).digest()


def _png(img: np.ndarray) -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.fromarray(img, 'RGBA').save(buf, 'PNG', optimize=True)
    return buf.getvalue()


def _unpng(data: bytes) -> np.ndarray:
    from PIL import Image
    return np.asarray(Image.open(io.BytesIO(data)).convert('RGBA'))


def encode(layers: dict, key: bytes) -> bytes:
    """The pack of layers ({name: RGBA uint8 array}), opened by key."""
    out = bytearray(MAGIC + struct.pack('<I', len(layers)) + check_of(key))
    for name in sorted(layers):
        img = np.ascontiguousarray(layers[name], np.uint8)
        if img.ndim != 3 or img.shape[2] != 4: raise ValueError(f'{name}: not an RGBA picture')
        png = _png(img)
        if not (_unpng(png) == img).all(): raise ValueError(f'{name}: PNG did not keep the picture')
        raw = name.encode('utf-8')
        out += struct.pack('<H', len(raw)) + raw + bytes(-(2 + len(raw)) % 4)
        payload = mixed(png, key, name)
        out += struct.pack('<3I', img.shape[1], img.shape[0], len(payload)) + digest(img) + payload
        out += bytes(-len(payload) % 4)
    return bytes(out)


def header(data: bytes) -> tuple[bytes, list[dict]]:
    """The pack's key check and its layers' fields (no key needed)."""
    if data[:8] != MAGIC: raise ValueError('not a Legacy paint pack')
    n, = struct.unpack_from('<I', data, 8)
    check, o, layers = data[12:28], 28, []
    for _ in range(n):
        size, = struct.unpack_from('<H', data, o)
        name = data[o + 2:o + 2 + size].decode('utf-8')
        o += 2 + size + (-(2 + size) % 4)
        w, h, length = struct.unpack_from('<3I', data, o)
        dg, payload = data[o + 12:o + 44], data[o + 44:o + 44 + length]
        if len(payload) != length: raise ValueError(f'{name}: a damaged pack')
        o += 44 + length + (-length % 4)
        layers.append(dict(name=name, size=(w, h), digest=dg, payload=payload))
    if o != len(data): raise ValueError('a damaged pack (bytes past its last layer)')
    return check, layers


def decode(data: bytes, key: bytes) -> dict:
    """{name: RGBA array} (ValueError: another disc's key, or a damaged layer)."""
    check, layers = header(data)
    if check != check_of(key): raise ValueError('this Tekken 2 disc does not open the paint pack (another version?)')
    out = {}
    for p in layers:
        try:
            img = _unpng(mixed(p['payload'], key, p['name']))
        except OSError as error:
            raise ValueError(f'{p["name"]}: {error}') from None
        if (img.shape[1], img.shape[0]) != p['size'] or digest(img) != p['digest']:
            raise ValueError(f'{p["name"]}: not the picture packed')
        out[p['name']] = img
    return out


# --- bytes as a layer (a costume's hand-made model: Yoshimitsu's, Armor King's, Anna's "model"): the difference from the model the
# recipe makes of the player's own files, so the pack holds no model

PATCH = b'T2LEGD01'
SHORTEST = 8                             # bytes of the source worth a copy


def difference(source: bytes, target: bytes) -> bytes:
    """What turns source into target: PATCH; both SHA-256s; u32 steps; per step u32 the source's place,
    u32 bytes copied from it, u32 new bytes after them, the new bytes."""
    places: dict[bytes, list[int]] = {}
    for i in range(len(source) - SHORTEST + 1): places.setdefault(source[i:i + SHORTEST], []).append(i)
    steps, copy, new, i = [], (0, 0), bytearray(), 0
    while i < len(target):
        best = (0, 0)
        for at in places.get(target[i:i + SHORTEST], ())[:256]:
            n = SHORTEST
            while i + n < len(target) and at + n < len(source) and source[at + n] == target[i + n]: n += 1
            if n > best[1]: best = (at, n)
        if best[1]:
            steps.append((*copy, bytes(new)))
            copy, new, i = best, bytearray(), i + best[1]
        else:
            new.append(target[i]); i += 1
    steps.append((*copy, bytes(new)))
    return PATCH + hashlib.sha256(source).digest() + hashlib.sha256(target).digest() + struct.pack('<I', len(steps)) \
        + b''.join(struct.pack('<3I', at, n, len(b)) + b for at, n, b in steps)


def patched(source: bytes, *changes: bytes) -> bytes:
    """The target of the difference() made from this source, among `changes` (one per TTT1 import that
    gives another source; ValueError: none is this one's, or a damaged one)."""
    if any(c[:8] != PATCH for c in changes): raise ValueError('not a Legacy model\'s difference')
    mine = hashlib.sha256(source).digest()
    change = next((c for c in changes if c[8:40] == mine), None)
    if change is None:
        raise ValueError('the model is not the one the difference was made from (another TTT1 import or disc?)')
    out, o = bytearray(), 76
    for _ in range(struct.unpack_from('<I', change, 72)[0]):
        at, n, size = struct.unpack_from('<3I', change, o)
        out += source[at:at + n] + change[o + 12:o + 12 + size]
        o += 12 + size
    if hashlib.sha256(out).digest() != change[40:72]: raise ValueError('a damaged model difference')
    return bytes(out)


def as_layer(data: bytes, width: int = 64) -> np.ndarray:
    """Bytes as an RGBA picture: u32 their length, the bytes, zeros to the last row's end."""
    raw = struct.pack('<I', len(data)) + data
    raw += bytes(-len(raw) % (4 * width))
    return np.frombuffer(raw, np.uint8).reshape(-1, width, 4).copy()


def from_layer(img: np.ndarray) -> bytes:
    raw = np.ascontiguousarray(img, np.uint8).tobytes()
    n, = struct.unpack_from('<I', raw)
    return raw[4:4 + n]


def read_folder(folder: Path) -> dict:
    """Plain layers from a folder (<Name>-Legacy-<k>/<layer>.png): the developers' sources."""
    from PIL import Image
    return {f'{f.parent.name}/{f.stem}': np.asarray(Image.open(f).convert('RGBA'))
            for f in sorted(Path(folder).glob('*/*.png'))}


def write_folder(layers: dict, folder: Path) -> None:
    from PIL import Image
    for name, img in layers.items():
        f = Path(folder) / f'{name}.png'
        f.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(img, 'RGBA').save(f)
