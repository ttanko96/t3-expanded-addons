#!/usr/bin/env python3
"""The BONUS stages' pictures, opened by the player's tekken3.zip.

    python tools/bonus_pictures.py check
    python tools/bonus_pictures.py make [name ...]     (developers)
    python tools/bonus_pictures.py extract             (developers: the plain ones again)

They are the add-on's own pictures (no game data in them), kept out of git
and of the release as plain files (the user's, 2026-12-29), as the Tekken 2
Remake's backgrounds are (tools/t2_remake_patch.py): each is a file,
data/bonus-stages/<name>.t3p, the picture compressed without loss and mixed
with a key stream made from the Tekken 3 arcade's own data. Without
tekken3.zip a file is noise. With it, the stages' tools open each in memory
(picture()), its pixels checked by their SHA-256; no plain picture is written.

make packs the plain pictures of workspace/bonus-pictures/ (never
committed); extract writes that folder again from the packed ones.

The key: SHA-256 of "TMST bonus stages key" and the files of the board's
archive 30 (Ogre's Colosseum's arena, tools/ogres_colosseum.py). It is read
by its content, so the ZIP's own packing does not matter. The key stream:
SHAKE-256 of the key and the picture's name.

A file:
  "T3BPIC01"; 16 bytes the key's check (SHA-256 of "TMST bonus stages check"
  and the key); u32 width, height, the payload's length; 32 bytes the SHA-256
  of its mode, size and pixels; the payload (a WebP's bytes, mixed).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import struct
import sys
from pathlib import Path

ADDON = Path(__file__).resolve().parents[1]
FOLDER = ADDON / 'data/bonus-stages'
PLAIN = ADDON / 'workspace/bonus-pictures'
SUFFIX = '.t3p'
MAGIC = b'T3BPIC01'
HEAD = 8 + 16 + 12 + 32
ARCHIVE = 30
_keys: dict = {}


def path_of(name: str) -> Path:
    return FOLDER / (name + SUFFIX)


def zip_key(tekken3: Path) -> bytes:
    """The key the player's tekken3.zip gives (ValueError: not one that has the archive)."""
    tekken3 = Path(tekken3)
    try:
        st = tekken3.stat()
        which = (str(tekken3), st.st_size, st.st_mtime_ns)
        if which in _keys:
            return _keys[which]
        import t2_remake_stage
        files = t2_remake_stage.decode.Arcade(tekken3, cache=False).archive_files(ARCHIVE)
    except (Exception, SystemExit) as error:    # noqa: BLE001 - whatever the reader says of another ZIP
        raise ValueError(f'{tekken3.name}: {error}') from None
    if not files:
        raise ValueError(f'{tekken3.name}: no archive {ARCHIVE}')
    h = hashlib.sha256(b'TMST bonus stages key')
    for f in files:
        h.update(struct.pack('<I', len(f)))
        h.update(bytes(f))
    _keys[which] = h.digest()
    return _keys[which]


def key() -> bytes:
    """The key of the Expanded setup's tekken3.zip."""
    import t2_remake_stages
    tekken3 = t2_remake_stages.tekken3_zip()
    if tekken3 is None:
        raise ValueError("no tekken3.zip (the Expanded setup's)")
    return zip_key(tekken3)


def check_of(k: bytes) -> bytes:
    return hashlib.sha256(b'TMST bonus stages check' + k).digest()[:16]


def mixed(data: bytes, k: bytes, name: str) -> bytes:
    """data XOR the key stream (both ways)."""
    import numpy as np
    stream = hashlib.shake_256(k + name.encode('utf-8')).digest(len(data))
    return (np.frombuffer(data, np.uint8) ^ np.frombuffer(stream, np.uint8)).tobytes()


def digest(img) -> bytes:
    return hashlib.sha256(img.mode.encode() + struct.pack('<2I', *img.size) + img.tobytes()).digest()


def encode(name: str, plain: bytes, k: bytes) -> bytes:
    """The file of a plain picture's bytes: a WebP as it is, any other without loss."""
    from PIL import Image
    img = Image.open(io.BytesIO(plain))
    if img.format != 'WEBP':
        buf = io.BytesIO()
        img.save(buf, 'WEBP', lossless=True, quality=100, method=6, exact=True)
        back = Image.open(io.BytesIO(buf.getvalue()))
        if digest(back) != digest(img):
            raise ValueError(f'{name}: the WebP did not keep the picture')
        plain = buf.getvalue()
    payload = mixed(plain, k, name)
    return MAGIC + check_of(k) + struct.pack('<3I', *img.size, len(payload)) + digest(img) + payload


def header(data: bytes) -> tuple[bytes, tuple[int, int], bytes, bytes]:
    """(key check, size, digest, payload), no key needed (ValueError: not one)."""
    if data[:8] != MAGIC or len(data) < HEAD:
        raise ValueError('not a BONUS picture')
    w, h, length = struct.unpack_from('<3I', data, 24)
    if len(data) != HEAD + length:
        raise ValueError('a damaged BONUS picture')
    return data[8:24], (w, h), data[36:HEAD], data[HEAD:]


def decode(name: str, data: bytes, k: bytes):
    """The picture (ValueError: another ZIP's key, or a damaged file)."""
    from PIL import Image
    check, size, dg, payload = header(data)
    if check != check_of(k):
        raise ValueError(f'{name}: this tekken3.zip does not open it (another version?)')
    try:
        img = Image.open(io.BytesIO(mixed(payload, k, name)))
        img.load()
    except OSError as error:
        raise ValueError(f'{name}: {error}') from None
    if img.size != size or digest(img) != dg:
        raise ValueError(f'{name}: not the picture packed')
    return img


def picture(path: Path):
    """The picture of a data/bonus-stages file, opened with the player's tekken3.zip."""
    path = Path(path)
    return decode(path.stem, path.read_bytes(), key())


def check(paths) -> list[str]:
    """What is wrong with these files of data/bonus-stages, no key needed (tools/check_repo.py)."""
    errors, keys = [], set()
    for path in paths:
        if path.suffix != SUFFIX:
            errors.append(f'{path.name}: a plain file (pack it: python tools/bonus_pictures.py make)')
            continue
        data = path.read_bytes()
        try:
            keys.add(header(data)[0])
        except ValueError as error:
            errors.append(f'{path.name}: {error}')
        if b'WEBPVP8' in data or b'\x89PNG' in data:
            errors.append(f'{path.name}: a picture shows in it (not mixed?)')
    if len(keys) > 1:
        errors.append('the pictures are of more than one key')
    return errors


def make(names=()) -> None:
    k = key()
    plain = {p.stem: p for p in sorted(PLAIN.iterdir()) if p.suffix in ('.webp', '.png')}
    for name in names or plain:
        out = path_of(name)
        out.write_bytes(encode(name, plain[name].read_bytes(), k))
        picture(out)
        print(f'{out.name}: {out.stat().st_size} bytes')


def extract() -> None:
    k = key()
    PLAIN.mkdir(parents=True, exist_ok=True)
    for path in sorted(FOLDER.glob('*' + SUFFIX)):
        out = PLAIN / (path.stem + '.webp')
        if out.exists() or out.with_suffix('.png').exists():
            print(f'{path.stem}: there already')
            continue
        decode(path.stem, path.read_bytes(), k)
        out.write_bytes(mixed(header(path.read_bytes())[3], k, path.stem))
        print(out)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('do', choices=('check', 'make', 'extract'))
    cli.add_argument('names', nargs='*')
    args = cli.parse_args()
    if args.do == 'make':
        make(args.names)
    elif args.do == 'extract':
        extract()
    else:
        wrong = check(sorted(FOLDER.iterdir()))
        print('\n'.join(wrong) or 'OK')
        sys.exit(bool(wrong))
