"""What the Legacy costumes take from the player's Tekken 2 disc (tools/tekken2_disc.py):
the tiger on the back of Heihachi's black gi, his first costume there (the user's choice,
2026-11-30: not an outside picture). Found by its TIM's header in TEKKEN2\\TEKKEN2.BNS and
checked by its hash (the USA and the European disc hold it alike, at other offsets)."""
from __future__ import annotations
import hashlib, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from disc_image import open_disc                                  # noqa: E402
from . import tim as T

BNS = 'TEKKEN2/TEKKEN2.BNS'
# The tiger's TIM: 8-bit, its palette at (0, 1), 64 x 64 texels at (32, 64), 4640 bytes.
TIGER_HEAD = struct.pack('<2I I4H', 0x10, 9, 524, 0, 1, 256, 1)
TIGER_SIZE = 4640
TIGER_SHA = 'dc04c4165639557a1dfa7ec206dbd4d251fead773deca5eaf138209e5e79a7ad'


def tiger_tim(disc: Path) -> bytes:
    with open_disc(disc) as d:
        bns = d.read_file(BNS)
    if not bns: raise ValueError(f'{disc.name}: no {BNS}')
    at = bns.find(TIGER_HEAD)
    while at >= 0:
        tim = bns[at:at + TIGER_SIZE]
        if hashlib.sha256(tim).hexdigest() == TIGER_SHA: return tim
        at = bns.find(TIGER_HEAD, at + 1)
    raise ValueError(f'{disc.name}: Heihachi\'s tiger not found (another version of the disc?)')


def tiger(disc: Path) -> np.ndarray:
    """The tiger, its black cloth around it cut away (RGBA, its own box)."""
    tim = tiger_tim(disc)
    t = T.parse(tim)[0]
    img = T.decode(tim, t).copy()
    c = img[..., :3].astype(int)
    m = ((c.max(-1) - c.min(-1)) > 40) | (c.max(-1) > 120)
    m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
                   .filter(ImageFilter.MinFilter(5))) > 0
    img[..., 3] = np.where(m, 255, 0)
    ys, xs = np.nonzero(m)
    return img[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


# Law's second costume's orange cloth (his T2 P2: the user's choice, 2026-12-01): two 4-bit TIMs of the
# trousers, whose blotches the LEGACY 1's orange takes (tools/legacy/law.py). Found like the tiger.
LAW_CLOTH = [  # (head: magic, flag, clut block length, clut x/y: 20 bytes), size, sha256
    (bytes.fromhex('10000000080000002c000000b000020010000100'), 1600,
     'ed2ec44521e58222eef91bbf6d9175bf647243b5040d9090e3e121e6b27aa1b6'),
    (bytes.fromhex('10000000080000002c000000d000020010000100'), 1088,
     '2483146c8a06a6486fb55d829b575be620ee72437b4a0e5924322fcad5662749'),
]


def _find(bns: bytes, head: bytes, size: int, sha: str) -> bytes | None:
    at = bns.find(head)
    while at >= 0:
        tim = bns[at:at + size]
        if hashlib.sha256(tim).hexdigest() == sha: return tim
        at = bns.find(head, at + 1)
    return None


def law_cloth(disc: Path) -> list[np.ndarray]:
    """Law's T2 orange trousers' TIMs (the vest's cloth, the trousers' cloth), decoded (RGBA)."""
    with open_disc(disc) as d:
        bns = d.read_file(BNS)
    if not bns: raise ValueError(f'{disc.name}: no {BNS}')
    out = []
    for head, size, sha in LAW_CLOTH:
        tim = _find(bns, head, size, sha)
        if tim is None: raise ValueError(f'{disc.name}: Law\'s Tekken 2 cloth not found (another version of the disc?)')
        out.append(T.decode(tim, T.parse(tim)[0]))
    return out

# Law's second costume's vest, its front (0x5a1000 on the European disc): the LEGACY 1's chest takes its upper
# half (tools/legacy/law.py; the user's choice, 2026-12-01).
LAW_FRONT = (bytes.fromhex('10000000090000000c0200000000000000010100'), 4640,
             '482fdeb12505dc351ec3a7b372ecce7512c71c8d7a9aaa09dd145e34a015be4c')


def law_front(disc: Path) -> np.ndarray:
    """Law's T2 vest's front (64 x 64, RGBA): both halves, the body's middle at column 32."""
    with open_disc(disc) as d:
        bns = d.read_file(BNS)
    if not bns: raise ValueError(f'{disc.name}: no {BNS}')
    tim = _find(bns, *LAW_FRONT)
    if tim is None: raise ValueError(f'{disc.name}: Law\'s Tekken 2 vest not found (another version of the disc?)')
    return T.decode(tim, T.parse(tim)[0])


# King's first costume (the user's choice, 2026-12-11: LEGACY 3, TEKKEN 2, tools/legacy/king.py): his TIMs in
# TEKKEN2.BNS (0x930000.. on the European disc), each found like the tiger: (head, size, sha256) by name.
def _tim(head: str, size: int, sha: str) -> tuple:
    return bytes.fromhex(head), size, sha


_K8 = '10000000090000000c020000000000000001010'   # 8-bit, 64 x 64, its palette at (0, 0) / (0, 1): + the last digit
KING = {
    'chest': _tim(_K8 + '0', 4640, '6f6792ae707e032a095511e51339b963373e00b4bb8bba4abdd37a08be8fd88c'),
    'glove': _tim('10000000080000002c0000004000020010000100', 576,
                  '32e23179a32bdc0e08571577b7f61e0e3fcd8b41f46e59ac9ff71c92a7c6e845'),
    'palm': _tim('10000000080000002c0000005000020010000100', 576,
                 'ab71a28f01cf03764941d4d45a32ca7b1a2a9a8156231286c83a992c0393e4c0'),
    'trunks': _tim('10000000080000002c0000006000020010000100', 576,
                   '951c698db9c0cd213716f1075a391951419e57be16564c26531f10337c3c5a4f'),
    'trunks_back': _tim('10000000080000002c0000007000020010000100', 576,
                        '718e4556aa861485c788ce6c46725bb2ce8baa3de70e8ae1b69d0c3b86475a8b'),
    'trousers': _tim('10000000090000000c0200000000010000010100', 4640,
                     '9348ba12af24c6e36a75ed1d5ed40df6d1af487509664c139eaeccfd49c48fc7'),
    'knee': _tim('10000000090000000c0200000000010000010100', 2592,
                 '64077431178ae168dde0c7394723386d5f61059a9501bec3ae8a1d7a082122d8'),
    'boot': _tim('10000000080000002c0000008000020010000100', 576,
                 'fdcda8bfd4a36494c16fc9ba64a831743005f7cf12b5f84b8cc179852cff5485'),
    'boot_top': _tim('10000000080000002c0000009000020010000100', 320,
                     '9db10f02a3592879f9a350ac9d07349154c888bf366fa7950e5977bcf8c3cc82'),
}


def king_tiles(disc: Path) -> dict[str, np.ndarray]:
    """King's Tekken 2 first costume's TIMs (KING), decoded (RGBA, the TIM's own size)."""
    with open_disc(disc) as d:
        bns = d.read_file(BNS)
    if not bns: raise ValueError(f'{disc.name}: no {BNS}')
    out = {}
    for name, (head, size, sha) in KING.items():
        tim = _find(bns, head, size, sha)
        if tim is None: raise ValueError(f'{disc.name}: King\'s Tekken 2 {name} not found (another version of the disc?)')
        out[name] = T.decode(tim, T.parse(tim)[0])
    return out


# Yoshimitsu's first costume (the user's, 2026-12-17: LEGACY 1, TEKKEN 2, tools/legacy/yoshimitsu.py): his model
# and his textures, two entries of TEKKEN2.BNS (122 and 125 of the European disc), each found like the tiger.
YOSHIMITSU_MODEL = (bytes.fromhex('030000001c0000004c6d0000686d0000a80b00001079000068010000'), 31352, 'f686c7421ae37cebdeb0afd312e2fbb7db5b99fb3bb5cf786ad88116bc597fbf')
YOSHIMITSU_TEXTURES = (bytes.fromhex('10000000090000000c0200000000000000010100'), 29128, '232638898e361292708075b671822ccb47ae39212967082f70c74cfcbffb078c')
MODEL_BONES, HEAD_BONE, MESH_BONES = 0x1c, 2, range(1, 18)   # the bone records' place; the head's; those with a mesh


def _bone_faces(m: bytes, bone: int) -> list[tuple]:
    """A bone's faces: [(corners (vertex, u, v), normal, (texture page, palette))]. The model: 25 bone
    records of 32 bytes (vertices, faces, UVs: offsets from the records, 0 none); u32 1, u32 n,
    n * 4 s16; u32 triangles, (3 corners, 0, normal), u32 quads, (4 corners, normal); u32 1, then alike
    3 and 4 (u, v, field) a face, the palette on the first corner, the texture page on the second."""
    vtx, fc, uv = struct.unpack_from('<3i', m, MODEL_BONES + 32 * bone)
    if not vtx: return []
    a, f, u = MODEL_BONES + vtx, MODEL_BONES + fc, MODEL_BONES + uv + 4
    verts = [struct.unpack_from('<3h', m, a + 8 + 8 * k) for k in range(struct.unpack_from('<i', m, a + 4)[0])]
    out = []
    for corners in (3, 4):
        n, = struct.unpack_from('<i', m, f)
        f, u = f + 4, u + 4
        for _ in range(n):
            uvs = [struct.unpack_from('<2BH', m, u + 4 * j) for j in range(corners)]
            out.append(([(verts[m[f + j]], *uvs[j][:2]) for j in range(corners)], struct.unpack_from('<3h', m, f + 4),
                        (uvs[1][2], uvs[0][2])))
            f, u = f + 12, u + 4 * corners
    return out


def _page(textures: bytes, tpage: int, clut: int) -> np.ndarray:
    """256 x 128 texels of a texture page with one palette (RGBA). The images and the palettes lie in a
    VRAM each: their places are relative to where the game loads them, and overlap as they are."""
    image, colours = np.zeros((512, 1024), np.uint16), np.zeros((512, 1024), np.uint16)
    for t in T.parse(textures):
        x, y, w, h = t.rect
        image[y:y + h, x:x + w] = np.frombuffer(textures, '<u2', w * h, t.image_at).reshape(h, w)
        cx, cy = t.clut_xy
        colours[cy, cx:cx + t.clut_w] = T.palette(textures, t)
    x, y, eight = (tpage & 15) * 64, (tpage >> 4 & 1) * 256, tpage >> 7 & 3
    words = image[y:y + 128, x:x + (128 if eight else 64)]
    index = np.stack([words & 255, words >> 8], -1) if eight else np.stack([words >> s & 15 for s in (0, 4, 8, 12)], -1)
    c = colours[clut >> 6, (clut & 63) * 16:][:256 if eight else 16][index.reshape(128, 256)].astype(int)
    rgb = np.stack([c >> s & 31 for s in (0, 5, 10)], -1) << 3
    return np.concatenate([rgb | rgb >> 5, np.where(c == 0, 0, 255)[..., None]], -1).astype(np.uint8)


def yoshimitsu_head(disc: Path) -> tuple[list, dict[int, np.ndarray]]:
    """His Tekken 2 head: its triangles [(corners (vertex, u, v), page)], wound as their normals point, and
    the pages they draw {page: RGBA}. A page's number: its place among all the model's."""
    with open_disc(disc) as d:
        bns = d.read_file(BNS)
    if not bns: raise ValueError(f'{disc.name}: no {BNS}')
    model, textures = _find(bns, *YOSHIMITSU_MODEL), _find(bns, *YOSHIMITSU_TEXTURES)
    if model is None or textures is None:
        raise ValueError(f'{disc.name}: Yoshimitsu\'s Tekken 2 model not found (another version of the disc?)')
    mats = sorted({mat for b in MESH_BONES for _, _, mat in _bone_faces(model, b)})
    faces = []
    for corners, normal, mat in _bone_faces(model, HEAD_BONE):
        for tri in ((0, 1, 2), (1, 3, 2))[:len(corners) - 2]:
            t = [corners[j] for j in tri]
            a, b, c = (np.array(p[0], int) for p in t)
            if np.dot(np.cross(b - a, c - a), normal) > 0: t = [t[0], t[2], t[1]]    # (the bone's frame is mirrored)
            faces.append((t, mats.index(mat)))
    return faces, {k: _page(textures, *mats[k]) for k in sorted({k for _, k in faces})}
