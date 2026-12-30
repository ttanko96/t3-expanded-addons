"""Run from the TMST tree on Windows with the local Expanded Release assets."""
from pathlib import Path
import os, subprocess, statistics, tempfile, sys

root = Path(__file__).resolve().parents[1]
game = root.parents[1]
release = game / "build-release"
guests = sorted(str(int("-DR-" in p.name))+p.name.split("-")[0].lower()
                for p in (release/"mods/ttt1").glob("*-ui.jui"))
env = dict(os.environ, TMST_TEST_HUD=str(release/"mods/arcade-stages"),
           TMST_TEST_RELEASE=release.as_posix()+"/")
if "--pack" not in sys.argv and (not Path(env["TMST_TEST_HUD"]).is_dir() or not guests):
    sys.exit("Missing Release HUD or guest assets. Finish the Release build before benchmarking.")
cc = os.environ.get("CC", "clang")
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder/"mod_plugins.h").write_text("#include <stdint.h>\nuint32_t psx_mod_read_word(uint32_t); uint8_t psx_mod_read_byte(uint32_t);\n"
                                        "void psx_mod_write_word(uint32_t,uint32_t);\n")
    (folder/"psx_sdl.h").write_text('#define PSX_SDL3 1\n#define SDL_GetBasePath() getenv("TMST_TEST_RELEASE")\n')
    exe = folder/"bench.exe"
    subprocess.run([cc,"-std=c11","-O3","-I",tmp,"-Isrc/core","-Isrc/challenge","-Isrc/tournament","-Isrc/compat",
                    "src/core/tmst_ui_font.c","src/core/tmst_ui_font_data.c","tests/c/challenge_bench.c",
                    "src/core/tmst_png.c","-o",str(exe)],cwd=root,check=True)
    if sys.argv[1:] == ["--pack"]:
        subprocess.run([exe,"--pack"],cwd=root,env=env,check=True)
        sys.exit(0)
    stats = {}
    print("Roster",21,len(guests))
    for _ in range(int(sys.argv[1]) if len(sys.argv)>1 else 7):
        line = subprocess.check_output([exe,folder.as_posix()+"/tournament.txt",*guests],cwd=root,env=env,text=True)
        for word in line.split():
            key,value = word.split("=")
            stats.setdefault(key,[]).append(float(value))
    for key,vals in stats.items():
        print(key,statistics.median(vals),min(vals),max(vals))
