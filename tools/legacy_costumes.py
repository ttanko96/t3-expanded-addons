"""The Legacy Costume Pack's costumes (src/legacy/tmst_legacy.h): the sample's skins
(C:/Games/UltimateTekken3/skin, painted on the PS1 models) made again on the fighters' TTT1
models, from the player's own TTT1 import (and Tekken 2 and Tekken 1 discs, for what a costume takes from
them), by the setup's legacy_costumes step (setup/tmst_setup.py).

    python tools/legacy_costumes.py [--out DIR] [--ttt1 DIR] [--t2-disc FILE] [--t1-disc FILE]

Output: <Name>-Legacy-<k>.{tim,3dm,relocs,face,acc} in addons/tmst/workspace/legacy (never
in git: made of the games' data), which the build stages beside the game
(addon.cmake TMST_STAGED). The TTT1 import: the Expanded's workspace/ttt1-import/roster,
else the mods/ttt1 a build of it holds.
"""
from __future__ import annotations
import argparse, hashlib, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from legacy import anna, armorking, devil, ganryu, heihachi, jack2, kazuya, king, law, michelle, nina, pjack, wang, yoshimitsu, paint, pack

VERSION = 48
OUT = 'addons/tmst/workspace/legacy'          # under the Expanded's folder
FIGHTERS = [heihachi, pjack, jack2, michelle, law, king, ganryu, nina, yoshimitsu, armorking, anna, kazuya, devil, wang]


def find_ttt1(root: Path) -> Path | None:
    """The folder of the natives' TTT1 models (Heihachi's P3 there)."""
    for d in [root / 'workspace/ttt1-import/roster', *sorted(root.glob('build*/mods/ttt1'))]:
        if (d / 'Heihachi-Native-TTT1-arcade-P3.tim').is_file():
            return d
    return None


def paint_stamp() -> str | None:
    """The paint pack's SHA-256 (the setup's stamp: a new pack, the costumes again); None without it."""
    try:
        return hashlib.sha256(pack.PACK.read_bytes()).hexdigest()
    except OSError:
        return None


def inputs(ttt1: Path) -> list[Path]:
    """The TTT1 import's files the recipes read (the setup's stamp)."""
    return sorted([*ttt1.glob('*-TTT1-arcade-P*.tim'), *ttt1.glob('*-TTT1-arcade-P*.3dm'), *ttt1.glob('*-TTT1-idle.poses')])


def tidy(out: Path, names: list[str]) -> list[str]:
    """The folder is the setup's: every costume file it holds that this run did not make goes (a costume
    left out now, the TMST Editor's .bak / .texedit-bak copies, a hand-copied file). Returns their names."""
    made, gone = set(names), []
    for f in sorted(out.glob('*-Legacy-*')):
        if f.is_file() and f.name not in made:
            f.unlink()
            gone.append(f.name)
    return gone


def convert(root: Path, out: Path, t2_disc: Path | None = None, ttt1: Path | None = None, say=print,
            t1_disc: Path | None = None) -> list[str]:
    """Every costume's files into `out`; returns their names. A costume whose inputs are not
    there is left out (said). The user's paint (the paint pack, tools/legacy/pack.py) opens with the
    Tekken 2 disc; without it the touch-ups are left out (said), and King's LEGACY 1 and 2 (their materials), Yoshimitsu's,
    Armor King's, Anna's, Kazuya's, Devil's and Wang's. Without the Tekken 1 disc Wang's keeps his Tekken Tag dragon (said)."""
    ttt1 = ttt1 or find_ttt1(root)
    if not ttt1:
        raise OSError('no TTT1 import (the natives\' TTT1 models): run the Expanded\'s setup with TTT1 first')
    paint.open_layers(t2_disc, say)
    out.mkdir(parents=True, exist_ok=True)
    names = []
    for fighter in FIGHTERS:
        for k, recipe, label in fighter.COSTUMES:
            try:
                files = recipe(ttt1, t2_disc, say, **({'t1_disc': t1_disc} if getattr(fighter, 'TEKKEN1', False) else {}))
            except (OSError, ValueError) as error:
                say(f'Legacy costumes: {fighter.NAME} LEGACY {k} ({label}) left out: {error}')
                continue
            for ext, data in files.items():
                name = f'{fighter.NAME}-Legacy-{k}.{ext}'
                (out / name).write_bytes(data)
                names.append(name)
            say(f'Legacy costumes: {fighter.NAME} LEGACY {k}: {label}')
    return names


def main() -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', type=Path, default=root / OUT)
    ap.add_argument('--ttt1', type=Path, help='the TTT1 models\' folder (default: found)')
    ap.add_argument('--t2-disc', type=Path, help='the Tekken 2 disc (.cue, .bin or .chd)')
    ap.add_argument('--t1-disc', type=Path, help='the Tekken 1 disc (.cue, .bin or .chd): Wang\'s dragon')
    a = ap.parse_args()
    names = convert(root, a.out, a.t2_disc, a.ttt1, t1_disc=a.t1_disc)
    print(f'{len(names)} files in {a.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
