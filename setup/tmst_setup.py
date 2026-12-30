"""The TMST add-on's setup: runs after the Expanded's (never inside it) and
makes, on the player's machine and from the player's own discs, what the
add-on's mods need. Nothing it makes is ever committed.

Each step is a function in STEPS: it checks whether its output is current
(a version stamp under addons/tmst/workspace/) and does its work only when not.
Steps: the Python modules the tools need (numpy, Pillow), the Tekken 2 disc
(checked and remembered), the Jukebox's Tekken 2 (and Tekken 1) music from it,
the Tekken 2 stages from it (the Classic's packs, the Remake's pictures and packs), the
Tekken 1 disc and the Tekken 1 stages from it, the BONUS stages, the Jukebox's TTT console and arcade music, then its title lists, then Tournament
Mode's portraits of the stock fighters from the Tekken 3 disc, the Skin Selector's Tekken 3
models, the Legacy Costume Pack's costumes from the TTT1 import. Then the game is
built again with the add-on (dev/build.py).

It always runs with the Expanded's own Python (runtime/python, which its releases
bring after 1.6.0, or .setup/venv, which its setup makes; both have numpy):
started with another one, it starts itself again with that one.

    tmst_setup.py                    the steps, asking nothing, then the build
    tmst_setup.py --interactive      asks for the Tekken 2 disc in a window when
                                     none is known (without setup/tmst_gui.py)
    tmst_setup.py --t2-disc <file>   that Tekken 2 disc (.cue, .bin or .chd)
    tmst_setup.py --no-t2-disc       no Tekken 2 disc (forgets the one known)
    tmst_setup.py --t1-disc <file>   that Tekken 1 disc; --no-t1-disc none
    tmst_setup.py --no-build         the steps only (setup/tmst_gui.py builds on
                                     its own, with its progress; the Expanded's hook)
"""
from __future__ import annotations
import argparse, contextlib, json, os, re, struct, subprocess, sys, time
from pathlib import Path
import tmst_platform as platform

ADDON = Path(__file__).resolve().parents[1]
ROOT = ADDON.parents[1]                     # <expanded>/addons/tmst/setup
# The add-on's own data: in its folder, which the Expanded's setup (its
# free-space step deletes workspace/) never touches.
STATE = ADDON / 'workspace'
OPTIONS = argparse.Namespace(interactive=False, t2_disc=None, no_t2_disc=False, t1_disc=None, no_t1_disc=False,
                             no_build=False)
# Python modules the setup installs itself when the Python running it has
# none (pip install --target): the tools' processes find them on sys.path.
PACKAGES = STATE / 'python'
# The Expanded's own Pythons, in its launcher's order (setup/tmst_python.cmd, .sh: the same).
RUNTIME = ROOT / ('runtime/python' if sys.platform != 'darwin' else f'runtime/python-{os.uname().machine}')
VENV = ROOT / '.setup/venv'


class SetupFailed(Exception):
    pass


# The setup window's lines (setup.log): short, one per stage. Everything the
# tools say besides (their own print()s, which picture did not fit where, the
# sizes, a failure's traceback) goes to setup-details.log only (details()).
DETAILS = STATE / 'setup-details.log'
_screen = sys.stdout
_details = None


def detail(message: str) -> None:
    """A line for setup-details.log only."""
    if _details:
        _details.write(message.rstrip() + '\n')
        _details.flush()


def log(message: str) -> None:
    print(f'TMST setup: {message}', file=_screen, flush=True)
    detail(f'== {message}')


def open_details() -> None:
    """setup-details.log again from empty (each run)."""
    global _details
    STATE.mkdir(parents=True, exist_ok=True)
    _details = DETAILS.open('w', encoding='utf-8')


@contextlib.contextmanager
def details_only():
    """The tools' own print()s into setup-details.log, not the window."""
    if not _details:
        yield
        return
    with contextlib.redirect_stdout(_details):
        yield


def took(t0: float) -> str:
    s = int(time.monotonic() - t0)
    return f'{s // 60}:{s % 60:02}'


class StageProgress:
    """A stage step's lines: the tool's own into setup-details.log, and for
    the window one line per stage when its pack is written ("Morning Fields
    ready (3 of 23)"), then a summary; a stage without its pack: "failed"."""
    LINE = re.compile(r'Tekken (?:2 )?stage\s+(\d+) ([^:]+): (.*)')

    def __init__(self, label: str, names):
        self.label, self.names, self.ready, self.t0 = label, list(names), set(), time.monotonic()

    def __call__(self, message: str) -> None:
        detail(message)
        m = self.LINE.match(message)
        if m and ' bytes' in m[3] and int(m[1]) not in self.ready:     # its pack written
            self.ready.add(int(m[1]))
            log(f'{self.label}: {m[2].strip()} ready ({len(self.ready)} of {len(self.names)})')

    def finish(self, files: list[str]) -> None:
        made = {int(m[1]) for f in files if (m := re.search(r'stage(\d+)', f))}
        for stage in sorted(made - self.ready):       # written as they were (no line of the tool's)
            self.ready.add(stage)
            log(f'{self.label}: {self.names[stage]} ready ({len(self.ready)} of {len(self.names)})')
        failed = [n for s, n in enumerate(self.names) if s not in made]
        for name in failed:
            log(f'{self.label}: {name} FAILED')
        log(f'{self.label}: {len(made)} of {len(self.names)} ready in {took(self.t0)}'
            + (f', {len(failed)} failed (details: {DETAILS})' if failed else ''))

    def failed(self, error) -> None:
        import traceback
        detail(traceback.format_exc())
        log(f'{self.label}: FAILED ({error}). Details: {DETAILS}')


def stamp(name: str) -> dict:
    try:
        return json.loads((STATE / f'{name}.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def save_stamp(name: str, data: dict) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    (STATE / f'{name}.json').write_text(json.dumps(data, indent=1), encoding='utf-8')


def music_pack_step(music, name: str, label: str, source: str, convert) -> None:
    """A Jukebox music folder made from one of the Expanded's music packs (and,
    for a tool with find_disc, the disc the Expanded's setup was given): again
    when one of them or the tool's VERSION changed or a file is gone; nothing
    without any."""
    pack = music.find_pack(ROOT)
    disc = music.find_disc(ROOT) if hasattr(music, 'find_disc') else None
    if not pack and not disc:
        log(f'{label}: no pack (the Expanded setup makes it from {source}), skipped')
        return
    want = {'version': music.VERSION}
    if hasattr(music, 'skipped'):                  # the pieces the title lists leave out
        want['skip'] = music.skipped()
    for key, path in (('pack', pack), ('disc', disc)):
        if path:
            st = path.stat()
            want[key] = {'path': str(path), 'size': st.st_size, 'mtime': int(st.st_mtime)}
    have = stamp(name)
    out = ROOT / music.OUT
    if have.get('stamp') == want and all((out / n).is_file() for n in have.get('files', [])):
        return
    log(f'{label}: making the pieces')
    names = convert(pack, out, disc)
    if names is not None:
        save_stamp(name, {'stamp': want, 'files': names})


def file_stamp(path: Path) -> dict:
    st = path.stat()
    return {'size': st.st_size, 'mtime': int(st.st_mtime)}


def expanded_source_folders() -> list[Path]:
    """The folders of the files the Expanded's setup was last given (its
    .setup/last-inputs.json), then the Expanded's own folder."""
    try:
        inputs = json.loads((ROOT / '.setup/last-inputs.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        inputs = {}
    folders = []
    for value in inputs.values():
        if isinstance(value, str) and value:
            folder = Path(value).parent
            if folder not in folders:
                folders.append(folder)
    return folders + [ROOT]


def ask_disc(label: str) -> Path | None:
    """A disc ('Tekken 2 disc', ...) chosen in a file window; None when cancelled (or no window)."""
    try:
        import tkinter
        from tkinter import filedialog
        window = tkinter.Tk()
        window.withdraw()
        window.attributes('-topmost', True)
        chosen = filedialog.askopenfilename(
            parent=window, title=f'{label} (optional): Cancel to go on without it',
            filetypes=[(f'{label} image', '*.cue *.bin *.chd'), ('All files', '*.*')])
        window.destroy()
    except Exception as error:   # noqa: BLE001 - no Tk, no display: go on without asking
        log(f'{label}: cannot open a window ({error})')
        return None
    return Path(chosen) if chosen else None


def expanded_python() -> Path | None:
    """The Expanded's own Python; None before its setup has one."""
    names = (('python.exe',), ('Scripts/python.exe',)) if os.name == 'nt' else (('bin/python3', 'bin/python'), ('bin/python',))
    for home, files in zip((RUNTIME, VENV), names):
        for name in files:
            if (home / name).is_file():
                return home / name
    return None


def in_expanded_python() -> bool:
    try:
        return Path(sys.prefix).resolve() in (RUNTIME.resolve(), VENV.resolve())
    except OSError:
        return False


def pinned(name: str, requirements: Path) -> str:
    """The lines of a module in a pip requirements file with hashes (the
    Expanded's tools/requirements-import.txt): each of its versions (the
    markers choose) and their hashes; '' when it has none."""
    try:
        lines = requirements.read_text(encoding='utf-8').splitlines()
    except OSError:
        return ''
    out, inside = [], False
    for line in lines:
        if not line.startswith((' ', '\t')):
            inside = line.split('==')[0].strip().lower() == name.lower()
        if inside:
            out.append(line)
    return '\n'.join(out) + '\n' if out else ''


def python_packages() -> None:
    """numpy and Pillow, for tools/tekken2_music.py, tekken1_music.py,
    tekken2_stages.py and t2_remake_stages.py: the Expanded's own Python has them,
    which runs this. For those it has not, the Expanded's own pinned versions
    (tools/requirements-import.txt, by their hashes, wheels only) into
    workspace/python; none of the Expanded's files change. Without them the
    Tekken 2 music and stages are left out (their steps say so)."""
    import importlib, importlib.util
    missing = [(module, name) for module, name in (('numpy', 'numpy'), ('PIL', 'pillow'))
               if importlib.util.find_spec(module) is None]
    if not missing:
        return
    names = ', '.join(name for _, name in missing)
    requirement = ''.join(pinned(name, ROOT / 'tools/requirements-import.txt') for _, name in missing)
    if not requirement:
        log(f'{names}: missing, and the Expanded pins no version of them; the Tekken 2 music and stages are left out')
        return
    STATE.mkdir(parents=True, exist_ok=True)
    listing = STATE / 'python-requirements.txt'
    listing.write_text(requirement, encoding='utf-8')
    log(f'{names}: installing the Expanded’s versions into {PACKAGES}')
    result = subprocess.run([sys.executable, '-m', 'pip', 'install', '--disable-pip-version-check', '--no-input',
                             '--require-hashes', '--only-binary=:all:', '--upgrade', '--target', str(PACKAGES),
                             '-r', str(listing)])
    listing.unlink(missing_ok=True)
    if result.returncode:
        log(f'{names}: could not be installed; the Tekken 2 music and stages are left out')
        return
    if str(PACKAGES) not in sys.path:
        sys.path.insert(0, str(PACKAGES))
    importlib.invalidate_caches()
    for module, name in missing:
        try:
            loaded = importlib.import_module(module)
            log(f'{name}: {getattr(loaded, "__version__", "installed")}')
        except ImportError as error:
            log(f'{name}: installed but cannot be loaded ({error}); the Tekken 2 music and stages are left out')


def build() -> int:
    """The game built again with the add-on (dev/build.py, as Setup TMST does)."""
    log('building the game with the add-on (dev/build.py)')
    return subprocess.call([sys.executable, '-u', str(ADDON / 'dev/build.py')], cwd=ADDON)


def remember_disc(module: str, name: str, label: str, given: str | None, declined: bool) -> None:
    """A disc of the player's (tools/<module>.py: identify, search, VERSION),
    checked and kept in workspace/<name>.json for the steps after it.
    Optional: without it the setup goes on; a disc given on the command line
    that is not the one asked for stops it."""
    sys.path.insert(0, str(ADDON / 'tools'))
    import importlib
    tool = importlib.import_module(module)
    from disc_image import DiscError

    def keep(info: dict, how: str) -> None:
        save_stamp(name, {'version': tool.VERSION, 'disc': info, 'file': file_stamp(Path(info['path']))})
        log(f'{label}: {info["region"]} ({info["serial"]}), {how}: {info["path"]}')

    if declined:
        save_stamp(name, {'version': tool.VERSION, 'declined': True})
        log(f'{label}: none (as asked)')
        return
    if given:
        try:
            keep(tool.identify(given), 'given')
        except (DiscError, OSError) as error:
            raise SetupFailed(f'{label}: {error}') from None
        return
    have = stamp(name)
    known = have.get('disc')
    if known:
        path = Path(known['path'])
        try:
            if have.get('version') == tool.VERSION and have.get('file') == file_stamp(path):
                log(f'{label}: {known["region"]} ({known["serial"]}): {path}')
                return
            keep(tool.identify(path), 'checked again')
            return
        except (DiscError, OSError) as error:
            log(f'{label}: the one known cannot be used any more ({error})')
    elif have.get('declined') and not OPTIONS.interactive:
        return
    for candidate in tool.search(expanded_source_folders()):
        try:
            keep(tool.identify(candidate), 'found')
            return
        except (DiscError, OSError) as error:
            log(f'{label}: {candidate.name} not used ({error})')
    if have.get('declined') or not OPTIONS.interactive:
        log(f'{label}: none (optional; {platform.script("Setup TMST")} asks for it{", or drop the disc on it" if platform.WINDOWS else ""})')
        return
    log(f'{label}: choose it in the window (optional: Cancel goes on without it)')
    while True:
        chosen = ask_disc(label)
        if not chosen:
            save_stamp(name, {'version': tool.VERSION, 'declined': True})
            log(f'{label}: none (run {platform.script("Setup TMST")} again to add it later)')
            return
        try:
            keep(tool.identify(chosen), 'chosen')
            return
        except (DiscError, OSError) as error:
            log(f'{label}: {error}')


def tekken2_disc() -> None:
    """The player's Tekken 2 disc (tools/tekken2_disc.py), in workspace/tekken2-disc.json."""
    remember_disc('tekken2_disc', 'tekken2-disc', 'Tekken 2 disc', OPTIONS.t2_disc, OPTIONS.no_t2_disc)


def tekken1_disc() -> None:
    """The player's Tekken (1) disc (tools/tekken1_disc.py), in workspace/tekken1-disc.json."""
    remember_disc('tekken1_disc', 'tekken1-disc', 'Tekken 1 disc', OPTIONS.t1_disc, OPTIONS.no_t1_disc)


def tekken2_music() -> None:
    """The Jukebox's Tekken 2 (and with it Tekken 1) music (tools/tekken2_music.py),
    from the Tekken 2 disc the step before kept: again when the disc or the
    tool's VERSION changed or a file is gone; nothing without a disc."""
    sys.path.insert(0, str(ADDON / 'tools'))
    from disc_image import DiscError
    try:
        import tekken2_music as music
    except ImportError as error:                    # numpy: the Expanded's setup installs it
        log(f'Tekken 2 music: {error}, skipped')
        return
    disc = music.find_disc(STATE)
    if not disc:
        log('Tekken 2 music: no Tekken 2 disc, skipped')
        return
    want = {'version': music.VERSION, 'disc': {'path': str(disc), **file_stamp(disc)}, 'skip': music.skipped()}
    have = stamp('tekken2-music')
    out = ROOT / music.OUT
    if have.get('stamp') == want and all((out / n).is_file() for n in have.get('files', [])):
        return
    log('Tekken 2 music: taking it from the disc (a minute or two)')
    try:
        names = music.convert(disc, out, say=log)
    except (DiscError, OSError) as error:
        log(f'Tekken 2 music: {error}; left out')
        return
    save_stamp('tekken2-music', {'stamp': want, 'files': names})


def tekken1_music() -> None:
    """The Jukebox's Tekken 1 music (tools/tekken1_music.py), from the Tekken 1
    disc its step kept: again when the disc or the tool's VERSION changed or a
    file is gone; nothing without a disc."""
    sys.path.insert(0, str(ADDON / 'tools'))
    from disc_image import DiscError
    try:
        import tekken1_music as music
    except ImportError as error:                    # numpy: the Expanded's setup installs it
        log(f'Tekken 1 music: {error}, skipped')
        return
    disc = music.find_disc(STATE)
    if not disc:
        log('Tekken 1 music: no Tekken 1 disc, skipped')
        return
    want = {'version': music.VERSION, 'disc': {'path': str(disc), **file_stamp(disc)}, 'skip': music.skipped()}
    have = stamp('tekken1-music')
    out = ROOT / music.OUT
    if have.get('stamp') == want and all((out / n).is_file() for n in have.get('files', [])):
        return
    log('Tekken 1 music: taking it from the disc (a minute or two)')
    try:
        names = music.convert(disc, out, say=log)
    except (DiscError, OSError) as error:
        log(f'Tekken 1 music: {error}; left out')
        return
    save_stamp('tekken1-music', {'stamp': want, 'files': names})


def tekken2_stages() -> None:
    """Tekken 2 Content's Stages, Classic (tools/tekken2_stages.py), from the
    Tekken 2 disc the first step kept: again when the disc or the tool's
    VERSION changed or a pack is gone; nothing without a disc. No pictures
    (the tool makes them when run by hand)."""
    sys.path.insert(0, str(ADDON / 'tools'))
    from disc_image import DiscError
    import tekken2_stages as stages
    disc = stages.find_disc(STATE)
    if not disc:
        log('Tekken 2 stages: no Tekken 2 disc, skipped')
        return
    want = {'version': stages.VERSION, 'disc': {'path': str(disc), **file_stamp(disc)}}
    have = stamp('tekken2-stages')
    out = ROOT / stages.OUT
    if have.get('stamp') == want and all((out / n).is_file() for n in have.get('files', [])):
        return
    progress = StageProgress('Tekken 2 Classic', stages.NAMES)
    log(f'Tekken 2 Classic: building {len(stages.NAMES)} stages from your Tekken 2 disc')
    try:
        with details_only():
            names = stages.convert(disc, out, say=progress, previews=False)
    except (ImportError, DiscError, OSError, ValueError) as error:    # ImportError: numpy (python_packages)
        progress.failed(error)
        return
    progress.finish(names)
    save_stamp('tekken2-stages', {'stamp': want, 'files': names})


def tekken1_stages() -> None:
    """Tekken 1 Stages, Classic (tools/tekken1_stages.py), from the
    Tekken 1 disc its step kept: again when the disc or the tool's VERSION
    changed or a pack is gone; nothing without a disc. No pictures (the tool
    makes them when run by hand)."""
    sys.path.insert(0, str(ADDON / 'tools'))
    from disc_image import DiscError
    import tekken1_stages as stages
    disc = stages.find_disc(STATE)
    if not disc:
        log('Tekken 1 stages: no Tekken 1 disc, skipped')
        return
    want = {'version': stages.VERSION, 'disc': {'path': str(disc), **file_stamp(disc)}}
    have = stamp('tekken1-stages')
    out = ROOT / stages.OUT
    if have.get('stamp') == want and all((out / n).is_file() for n in have.get('files', [])):
        return
    progress = StageProgress('Tekken 1 stages', stages.NAMES)
    log(f'Tekken 1 stages: building {len(stages.NAMES)} stages from your Tekken 1 disc')
    try:
        with details_only():
            names = stages.convert(disc, out, say=progress, previews=False)
    except (ImportError, DiscError, OSError, ValueError) as error:    # ImportError: numpy (python_packages)
        progress.failed(error)
        return
    progress.finish(names)
    save_stamp('tekken1-stages', {'stamp': want, 'files': names})


def tekken2_remake_pictures() -> None:
    """Tekken 2 Content's Stages, Remake: the user's backgrounds, from the
    patches in tools/data/t2-remake-patches (tools/t2_remake_patch.py),
    which only the Tekken 2 disc opens: again when the disc, the tool's
    VERSION or a patch changed or a picture is gone. A picture that does not
    open is said (its stage's Remake fails)."""
    sys.path.insert(0, str(ADDON / 'tools'))
    import hashlib
    from disc_image import DiscError
    import t2_remake_patch as patch
    import tekken2_stages as stages
    disc = stages.find_disc(STATE)
    if not disc:
        log('Tekken 2 Remake pictures: no Tekken 2 disc, skipped')
        return
    patches = hashlib.sha256()
    for f in patch.listed_patches():           # not an older add-on's left behind (local #7)
        patches.update(f.name.encode('utf-8') + f.read_bytes())
    want = {'version': patch.VERSION, 'patches': patches.hexdigest()[:16],
            'disc': {'path': str(disc), **file_stamp(disc)}}
    have = stamp('tekken2-remake-pictures')
    out = ROOT / stages.OUT
    if have.get('stamp') == want and all((out / n).is_file() for n in have.get('files', [])):
        return
    t0, total = time.monotonic(), len(patch.listed_patches())
    log(f'Tekken 2 Remake backgrounds: opening {total} with your Tekken 2 disc')
    try:
        with details_only():
            names = patch.apply(disc, out, say=detail)
    except (ImportError, DiscError, OSError, ValueError) as error:    # ImportError: numpy, Pillow
        detail(f'{type(error).__name__}: {error}')
        log(f'Tekken 2 Remake backgrounds: FAILED ({error}). Details: {DETAILS}')
        return
    if len(names) < total:
        log(f'Tekken 2 Remake backgrounds: {len(names)} of {total} opened, {total - len(names)} FAILED '
            f'(this disc does not open them; details: {DETAILS})')
    else:
        log(f'Tekken 2 Remake backgrounds: {total} of {total} opened in {took(t0)}')
    save_stamp('tekken2-remake-pictures', {'stamp': want, 'files': names})


STAGE_MEMORY = 1.5 * 2**30       # a Remake stage's process at most (Morning Fields: 1.43 GB, 2026-12-09)
MEMORY_KEPT = 4 * 2**30          # left to the system and the player's programs


def stage_workers(cpus: int | None = None, memory: int | None = None) -> int:
    """How many Remake stages are built at once, each its own process: half
    the processors (one a core where each runs two threads), at most 6, and
    no more than the computer's memory holds beside MEMORY_KEPT (8 GB: 2,
    16 GB: 6); at least 1. The total, not what is free now: free memory
    comes and goes (the system lets go of its caches), and a stage short of
    it is built again alone (t2_remake_stages.convert())."""
    cpus = cpus if cpus is not None else os.cpu_count() or 2
    memory = memory if memory is not None else platform.memory_total()
    n = min(6, cpus // 2)
    if memory:
        n = min(n, int((memory - MEMORY_KEPT) // STAGE_MEMORY))
    return max(1, n)


def tekken2_remake_stages() -> None:
    """Tekken 2 Content's Stages, Remake: the 23 packs (tools/t2_remake_stages.py)
    from the disc, tekken3.zip (the Expanded setup's) and the backgrounds:
    again when any of them, the generator, its recipes or the backgrounds'
    animations changed or a pack is gone; stage_workers() stages at once.
    Without tekken3.zip every stage is the Classic's pack (no Remake)."""
    sys.path.insert(0, str(ADDON / 'tools'))
    import hashlib
    from disc_image import DiscError
    import t2_remake_stages as remake
    import tekken2_stages as stages
    disc = stages.find_disc(STATE)
    if not disc:
        log('Tekken 2 Remake stages: no Tekken 2 disc, skipped')
        return
    out = ROOT / stages.OUT
    if not all((out / n).is_file() for n in stamp('tekken2-stages').get('files', [])):
        log('Tekken 2 Remake stages: no Classic packs, skipped')
        return
    tekken3 = remake.tekken3_zip()
    storm = remake.storm_pack(ROOT)          # the lightning's flashes and thunder (TTT1 Stages' stage 4)
    code = hashlib.sha256()
    for f in ('tools/t2_remake_stages.py', 'tools/t2_remake_stage.py', 'tools/t2_remake_disc.py',
              'tools/t2_remake_background.py', 'tools/data/t2_remake_stages.json',
              'tools/data/t2_remake_backgrounds.json', 'tools/data/t2_remake_pictures.json',
              *sorted(p.relative_to(ADDON).as_posix() for p in (ADDON / 'tools/t2_remake_wind').glob('*.py'))):
        code.update(f.encode('utf-8') + (ADDON / f).read_bytes())
    want = {'version': remake.VERSION, 'code': code.hexdigest()[:16],
            'pictures': stamp('tekken2-remake-pictures').get('stamp'), 'classic': stamp('tekken2-stages').get('stamp'),
            'tekken3': {'path': str(tekken3), **file_stamp(tekken3)} if tekken3 else None,
            # its content, not its time: each build copies the TTT packs again
            'storm': hashlib.sha256(storm.read_bytes()).hexdigest()[:16] if storm else None}
    have = stamp('tekken2-remake-stages')
    if have.get('stamp') == want and all((out / n).is_file() for n in have.get('files', [])):
        return
    if not tekken3:
        # the arcade stages kept from an earlier build are not enough: the Remake reads the zip (issue #32)
        log("Tekken 2 Remake: no tekken3.zip (the Expanded setup's), so the Classic stages are used instead; "
            "for the Remake give tekken3.zip (Tekken 3 arcade) to the Expanded setup again")
    if tekken3 and not storm:
        log('Tekken 2 Remake: no TTT stage packs (TTT1 Stages), so the lightning has no flashes or thunder')
    progress = StageProgress('Tekken 2 Remake', stages.NAMES)
    log(f'Tekken 2 Remake: building {len(stages.NAMES)} stages (a few minutes)')
    try:
        with details_only():
            names = remake.convert(disc, out, tekken3, say=progress, storm=storm, workers=stage_workers())
    except (ImportError, DiscError, OSError, ValueError, SystemExit) as error:     # the generator says SystemExit
        progress.failed(error)
        return
    progress.finish(names)
    save_stamp('tekken2-remake-stages', {'stamp': want, 'files': names})


def tekken2_performance_stages() -> None:
    """Tekken 2 Content's Stages, Performance: the Remake's packs with only
    their background and the floor (tools/t2_performance_stages.py, issue
    #13; a second for all 23): again when the Remake's packs, the tool or
    its recipe changed or a pack is gone."""
    sys.path.insert(0, str(ADDON / 'tools'))
    import hashlib
    import t2_performance_stages as performance
    import tekken2_stages as stages
    out = ROOT / stages.OUT
    remade = stamp('tekken2-remake-stages')
    if not remade.get('files') or not all((out / n).is_file() for n in remade['files']):
        log('Tekken 2 Performance: no Remake stages, skipped')
        return
    code = hashlib.sha256()
    for f in ('tools/t2_performance_stages.py', 'tools/data/t2_performance_stages.json'):
        code.update((ADDON / f).read_bytes())
    want = {'version': performance.VERSION, 'code': code.hexdigest()[:16], 'remake': remade.get('stamp')}
    have = stamp('tekken2-performance-stages')
    if have.get('stamp') == want and all((out / n).is_file() for n in have.get('files', [])):
        return
    progress = StageProgress('Tekken 2 Performance', stages.NAMES)
    log(f'Tekken 2 Performance: making {len(stages.NAMES)} stages from the Remake (background and floor only)')
    try:
        with details_only():
            names = performance.convert(out, say=progress)
    except (OSError, ValueError, KeyError, struct.error) as error:
        progress.failed(error)
        return
    progress.finish(names)
    save_stamp('tekken2-performance-stages', {'stamp': want, 'files': names})


def ttt_ps2_music() -> None:
    """The Jukebox's TTT console music (tools/ttt_ps2_music.py), from the
    Expanded's PS2 stage music pack and the TTT PS2 disc it was made from."""
    sys.path.insert(0, str(ADDON / 'tools'))
    import ttt_ps2_music as music
    music_pack_step(music, 'ttt-ps2-music', 'TTT PS2 music', 'the TTT PS2 disc',
                    lambda pack, out, disc: music.convert(pack, out, disc, say=log))


def expanded_cc() -> str | None:
    """The Expanded's pinned clang on Windows (its setup gets it when missing,
    as for the build: dev/build.py), else the one installed."""
    sys.path.insert(0, str(ROOT / 'launcher'))
    try:
        import setup_backend
        toolchain = setup_backend.tools()
    except Exception as error:   # noqa: BLE001 - any failure: look for an installed compiler
        log(f'the Expanded setup gives no compiler ({error})')
        toolchain = None
    if toolchain and (Path(toolchain) / 'bin/clang.exe').is_file():
        return str(Path(toolchain) / 'bin/clang.exe')
    return None


def ttt_arcade_music() -> None:
    """The Jukebox's TTT arcade music (tools/ttt_arcade_music.py), rendered
    from the Expanded's arcade stage music pack with a C compiler."""
    sys.path.insert(0, str(ADDON / 'tools'))
    import ttt_arcade_music as music

    def convert(pack, out, disc):
        cc = music.compiler(expanded_cc())
        if not cc:
            log('TTT arcade music: no C compiler, skipped')
            return None
        return music.convert(pack, out, cc, say=log)
    music_pack_step(music, 'ttt-arcade-music', 'TTT arcade music', 'tektagt.zip', convert)


def tekken5dr_music() -> None:
    """The Jukebox's TEKKEN 5 DR music (tools/tekken5dr_music.py), from the
    Dark Resurrection ISO the Expanded's setup was given: again when the ISO or
    the tool's VERSION changed or a file is gone; nothing without the ISO."""
    sys.path.insert(0, str(ADDON / 'tools'))
    import tekken5dr_music as music
    iso = music.find_iso(ROOT)
    if not iso:
        log('Tekken 5 DR music: no Dark Resurrection ISO (the Expanded setup asks for it), skipped')
        return
    want = {'version': music.VERSION, 'iso': {'path': str(iso), **file_stamp(iso)}, 'skip': music.skipped()}
    have = stamp('tekken5dr-music')
    out = ROOT / music.OUT
    if have.get('stamp') == want and all((out / n).is_file() for n in have.get('files', [])):
        return
    log('Tekken 5 DR music: taking it from the ISO')
    try:
        names = music.convert(iso, out, say=log)
    except (music.IsoError, OSError) as error:
        log(f'Tekken 5 DR music: {error}; left out')
        return
    save_stamp('tekken5dr-music', {'stamp': want, 'files': names})


def tekken3_portraits() -> None:
    """Tournament Mode's portraits of the stock fighters (tools/t3_portraits.py),
    from the Tekken 3 disc the Expanded runs (game.toml), written over the
    ones the game kept: again when the disc or the tool's VERSION changed or
    a picture is gone. Without them (no disc, another region) the game keeps
    each one as its loading screen first shows it."""
    sys.path.insert(0, str(ADDON / 'tools'))
    from disc_image import DiscError
    import t3_portraits as portraits
    disc = portraits.find_disc(ROOT)
    if not disc:
        log('Tekken 3 portraits: no Tekken 3 disc in game.toml, skipped')
        return
    want = {'version': portraits.VERSION, 'disc': {'path': str(disc), **file_stamp(disc)}}
    have = stamp('tekken3-portraits')
    out = ROOT / portraits.OUT
    if have.get('stamp') == want and all((out / n).is_file() for n in have.get('files', [])):
        return
    log('Tekken 3 portraits: taking them from the disc')
    try:
        names = portraits.convert(disc, out, say=log)
    except (DiscError, OSError, ValueError) as error:
        log(f'Tekken 3 portraits: {error}; left out')
        return
    save_stamp('tekken3-portraits', {'stamp': want, 'files': names})


def tekken3_models() -> None:
    """The Skin Selector's preview models (tools/t3_models.py: Gon, Dr. B, the skins' costumes),
    from the Tekken 3 disc the Expanded runs (game.toml): again when the disc or
    the tool's VERSION changed or a file is gone. Without them the panel shows
    those two fighters' rows alone."""
    sys.path.insert(0, str(ADDON / 'tools'))
    from disc_image import DiscError
    import t3_models as models
    disc = models.find_disc(ROOT)
    if not disc:
        log('Tekken 3 models: no Tekken 3 disc in game.toml, skipped')
        return
    want = {'version': models.VERSION, 'disc': {'path': str(disc), **file_stamp(disc)}}
    have = stamp('tekken3-models')
    out = ROOT / models.OUT
    if have.get('stamp') == want and all((out / n).is_file() for n in have.get('files', [])):
        return
    log('Tekken 3 models: taking them from the disc')
    try:
        names = models.convert(disc, out, say=log)
    except (DiscError, OSError, ValueError) as error:
        log(f'Tekken 3 models: {error}; left out')
        return
    save_stamp('tekken3-models', {'stamp': want, 'files': names})


def legacy_costumes() -> None:
    """The Legacy Costume Pack's costumes (tools/legacy_costumes.py: the sample's skins made
    again on the natives' TTT1 models), from the Expanded's TTT1 import, the user's paint (the
    paint pack, tools/data/legacy-paint.t2l) and the Tekken 2 disc the steps before kept (its key
    opens the pack; some costumes take from it) and the Tekken 1 disc (Wang's dragon; without it his
    Tekken Tag one): again when those or the tool's VERSION changed
    or a file is gone. The folder is the step's: what a run did not make goes. Without the import
    none (the pack shows no rows)."""
    sys.path.insert(0, str(ADDON / 'tools'))
    try:
        import legacy_costumes as legacy
        import tekken1_stages
        import tekken2_music
    except ImportError as error:                    # numpy, Pillow: python_packages
        log(f'Legacy costumes: {error}, skipped')
        return
    ttt1 = legacy.find_ttt1(ROOT)
    if not ttt1:
        log("Legacy costumes: no TTT1 import (the natives' TTT1 models), skipped")
        return
    disc = tekken2_music.find_disc(STATE)
    disc1 = tekken1_stages.find_disc(STATE)
    want = {'version': legacy.VERSION, 'ttt1': {p.name: file_stamp(p) for p in legacy.inputs(ttt1)},
            'paint': legacy.paint_stamp(),
            'disc': {'path': str(disc), **file_stamp(disc)} if disc else None,
            'disc1': {'path': str(disc1), **file_stamp(disc1)} if disc1 else None}
    have = stamp('legacy-costumes')
    out = ROOT / legacy.OUT
    if have.get('stamp') == want and all((out / n).is_file() for n in have.get('files', [])):
        return
    log('Legacy costumes: making them from the TTT1 import')
    try:
        names = legacy.convert(ROOT, out, disc, ttt1, say=log, t1_disc=disc1)
    except (OSError, ValueError) as error:
        log(f'Legacy costumes: {error}; left out')
        return
    gone = legacy.tidy(out, names)
    if gone:
        log(f'Legacy costumes: {len(gone)} other files removed from {legacy.OUT}')
    save_stamp('legacy-costumes', {'stamp': want, 'files': names})


def bonus_stages() -> None:
    """Challenge Mode's BONUS stages (tools/takkle_towns.py, marshall_laws_dojo.py, mountain_training.py,
    ogres_colosseum.py). Their pictures (data/bonus-stages/*.t3p, tools/bonus_pictures.py) open with the
    player's tekken3.zip, Colosseum Ruins' arena comes from it: without it none. Each again when its
    tool, its pictures or its game files changed (by their content: a ZIP's files are older than the
    packs made before it) or its pack is gone. One that fails is left out, the others are made."""
    sys.path.insert(0, str(ADDON / 'tools'))
    import hashlib, traceback
    try:
        import bonus_pictures
        import takkle_towns as stage
        import marshall_laws_dojo as dojo
        import mountain_training as mountain
        import ogres_colosseum as colosseum
    except ImportError as error:
        log(f'Bonus stages: {error}, skipped')
        return
    shared = [Path(m.__file__) for m in (stage, stage.g, stage.g.pack, stage.packs, bonus_pictures)]
    tekken3, storm = stage.packs.tekken3_zip(), stage.packs.storm_pack(ROOT)
    have, made = stamp('bonus-stages'), {}
    reason = "no tekken3.zip (the Expanded setup's)"
    if tekken3:
        try:
            bonus_pictures.zip_key(tekken3)
        except ValueError as error:
            tekken3, reason = None, f'cannot be opened with this tekken3.zip ({error})'
    if not tekken3:
        for builder in (stage, dojo, mountain, colosseum):
            builder.OUTPUT.unlink(missing_ok=True)
        save_stamp('bonus-stages', made)
        log(f'Bonus stages: {reason}, skipped; give tekken3.zip (Tekken 3 arcade) to the Expanded setup again')
        return
    for builder, sources, game in ((stage, stage.PHOTO_SOURCES, ()), (dojo, dojo.SOURCES, ()),
                                   (mountain, mountain.SOURCES, ()), (colosseum, (colosseum.SKY,), (tekken3, storm))):
        out = builder.OUTPUT
        part = out.with_suffix('.part')
        try:
            code = hashlib.sha256()
            for f in (*shared, Path(builder.__file__), *sources):
                code.update(f.read_bytes())
            want = {'code': code.hexdigest()[:16]}
            if game:        # the storm by its content: each build copies the TTT packs again
                want |= {'tekken3': {'path': str(tekken3), **file_stamp(tekken3)},
                         'storm': hashlib.sha256(storm.read_bytes()).hexdigest()[:16] if storm else None}
            if have.get(out.stem) != want or not out.is_file():
                log(f'Bonus stages: building {out.stem}')
                with details_only():
                    builder.build(part, *game)
                part.replace(out)
            made[out.stem] = want
        except (Exception, SystemExit) as error:        # noqa: BLE001 - the generator says SystemExit
            detail(traceback.format_exc())
            part.unlink(missing_ok=True)
            out.unlink(missing_ok=True)
            log(f'Bonus stages: {out.stem} FAILED ({error}); left out. Details: {DETAILS}')
    save_stamp('bonus-stages', made)


def jukebox_titles() -> None:
    """The Jukebox's title lists (tools/jukebox_titles.py): every run, since
    it adds lines for music that came since, and makes a list it wrote and
    nobody changed again when the add-on's (data/jukebox) changed."""
    sys.path.insert(0, str(ADDON / 'tools'))
    import jukebox_titles as titles
    titles.update(ROOT)


STEPS: list = [python_packages, tekken2_disc, tekken1_disc, tekken2_music, tekken1_music, tekken2_stages,
               tekken2_remake_pictures, tekken2_remake_stages, tekken2_performance_stages, tekken1_stages, bonus_stages, ttt_ps2_music, ttt_arcade_music, tekken5dr_music,
               jukebox_titles,   # the music first: the titles list it
               tekken3_portraits, tekken3_models, legacy_costumes]


def main() -> int:
    parser = argparse.ArgumentParser(description='TMST add-on setup (after the Expanded setup).')
    parser.add_argument('--interactive', action='store_true', help='ask for what is missing in a window')
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument('--t2-disc', metavar='FILE', help='the Tekken 2 disc (.cue, .bin or .chd)')
    choice.add_argument('--no-t2-disc', action='store_true', help='no Tekken 2 disc')
    choice1 = parser.add_mutually_exclusive_group()
    choice1.add_argument('--t1-disc', metavar='FILE', help='the Tekken 1 disc (.cue, .bin or .chd)')
    choice1.add_argument('--no-t1-disc', action='store_true', help='no Tekken 1 disc')
    parser.add_argument('--no-build', action='store_true', help='the steps only, no build of the game')
    parser.parse_args(namespace=OPTIONS)
    if not (ROOT / 'game.toml').is_file():
        log(f'{ROOT} is not a Tekken 3 Expanded folder')
        return 1
    python = expanded_python()
    if not in_expanded_python() and python and not os.environ.get('TMST_SETUP_AGAIN'):
        # The Expanded's Python (its numpy) for every step and the build.
        return subprocess.call([str(python), '-u', str(Path(__file__).resolve()), *sys.argv[1:]],
                               env=dict(os.environ, TMST_SETUP_AGAIN='1'))
    if PACKAGES.is_dir() and str(PACKAGES) not in sys.path:
        # After the Python's own: these may be an older one's (.setup/venv before runtime/python).
        sys.path.append(str(PACKAGES))
    open_details()
    try:
        for n, step in enumerate(STEPS, 1):
            print(f'TMST step {n}/{len(STEPS)}: {step.__name__}', flush=True)   # the setup window's progress
            step()
    except SetupFailed as error:
        log(str(error))
        return 1
    if STEPS:
        log(f'every step in detail: {DETAILS}')
    log('done' if STEPS else 'nothing to make yet')         # 'done': setup/tmst_gui.py looks for it
    return 0 if OPTIONS.no_build else build()


if __name__ == '__main__':
    sys.exit(main())
