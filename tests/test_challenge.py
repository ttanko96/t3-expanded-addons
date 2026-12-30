"""Challenge rules, actual sprite decoding and disk round trip with a stub fight."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Challenge(unittest.TestCase):
    def test_run(self):
        cc = shutil.which(os.environ.get("CC", "clang")) or shutil.which("gcc")
        if not cc:
            self.skipTest("C compiler unavailable")
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "mod_plugins.h").write_text(
                "#include <stdint.h>\nuint32_t psx_mod_read_word(uint32_t); uint8_t psx_mod_read_byte(uint32_t);\n"
                "void psx_mod_write_word(uint32_t,uint32_t);\n")
            (folder / "psx_sdl.h").write_text(
                "#define SDL_GetBasePath() ((char*)0)\n#define SDL_free free\n")
            exe = folder / "challenge.exe"
            subprocess.run([cc, "-std=c11", "-I", d, "-Isrc/core", "-Isrc/challenge",
                            "-Isrc/tournament", "-Isrc/compat", "src/tournament/tmst_tournament_art.c",
                            "src/core/tmst_ui_font.c", "src/core/tmst_ui_font_data.c",
                            "tests/c/challenge_main.c", "src/core/tmst_png.c",
                            "-o", str(exe)], cwd=ROOT, check=True)
            subprocess.run([exe, folder.as_posix() + "/tournament.txt"], cwd=ROOT, check=True)
