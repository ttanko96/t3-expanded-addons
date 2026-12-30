# TMST for Tekken 3 Expanded

TMST adds Tournament Mode, Challenge Mode, classic stages, a costume selector and other optional mods to **[Tekken 3 Expanded](https://github.com/omarma/tekken3-expanded)**. You can enable each mod separately in the launcher's **Mods → TMST** group. Game files are not included!

[Download TMST](https://github.com/ttanko96/t3-expanded-addons/releases/latest) · [Install with ExpandedHub](https://github.com/ttanko96/ExpandedHub/releases/latest) · [Release notes](docs/releases)

**Have an idea?** Share it in the discussions: [Future content](https://github.com/ttanko96/t3-expanded-addons/discussions/54) · [Costume ideas](https://github.com/ttanko96/t3-expanded-addons/discussions/53)

## Tekken 1 and Tekken 2 stages

TMST imports all 11 Tekken 1 stages and all 23 Tekken 2 stages from your disc images. Enable **Arcade Stages**, then **Tekken 1 Stages** and **Tekken 2 Content** under **TMST** (**Stages** in its settings is on by default). In VS or Practice, enable **Stage Select**, choose **TEKKEN 1** or **TEKKEN 2** on the **STAGE** line, then press Down to pick a stage.

The Tekken 1 stages use their original floors and layered backgrounds. For Tekken 2, **Game Option → Tekken 2 Stages** offers three versions.

| Version | What changes |
| --- | --- |
| Classic | Uses the panoramas and floors from the Tekken 2 disc. |
| Remake | Adds newly painted backgrounds, scenery and animation to all 23 stages. |
| Performance | Uses the remake backgrounds without additional objects and effects. |

The remakes also require the arcade file `tekken3.zip` used by Expanded’s setup. Without it, the Tekken 2 stages use the Classic version.

The **Tekken 2 Content** pack also includes **Big Head Mode** and **Wireframe Mode**. Enable either in the launcher to see its setting under **Game Option**. Big Head Mode has two sizes, raises the fighters’ voices and keeps their normal reach. Wireframe Mode draws your fighter in green lines and places the camera just behind their head in supported single-player modes, including Arcade and Practice.

## Game modes

### Tournament Mode

The first tournament uses the Tekken 1 roster. Winning unlocks the Tekken 2 tournament, followed by Tekken 3, Tekken Tag Tournament and Free Tournament. Each has a 16-fighter elimination bracket followed by a boss fight. Matches in the bracket are first to two rounds, and the CPU difficulty increases as you advance.

Each tournament has its own final. In Tekken 2 you face Kazuya and then Devil. In Tekken 3 you face Ogre and True Ogre in consecutive rounds, carrying your remaining health into the second round. Free Tournament draws its boss at random.

### Challenge Mode

**Challenge Mode** adds 160 fights with goals of their own: 40 Missions, 40 Modifiers that change the rules, 40 Gauntlets against several opponents in a row and 40 Legacy Duels from the story of the series. Each has a time to beat for a bronze, silver or gold medal, and your results are saved. A challenge whose fighters are not in your installation stays locked.

Medals are worth points, which unlock four new stages for VS and Practice: Marshall’s Dojo, Mountain Training Grounds, Colosseum Ruins and Takkle Town’s. Enable **Stage Select** and choose **BONUS** on the **GAME** line. The four stages require **Arcade Stages** and the `tekken3.zip` used by Expanded’s setup.

### VS Mode+

**VS Mode Plus** adds **Player vs CPU** and **CPU vs CPU** to the regular two-player VS mode. With one controller you can choose both fighters, set their handicaps and select the stage. CPU opponents use the difficulty set under **Game Option → Difficulty Level**.

In these two modes, press **Start** on the character select for a random match. Fighters not chosen yet are drawn together with their costumes and movesets, the stage is random too, and the fight starts right away. Choose your own fighter first to randomize only the opponent. With the **Skin Selector** on, every costume of a fighter can come up, including the extra and legacy ones.

## Skin Selector and Legacy Costume Pack

Press a face button on the character select screen to open the fighter’s **Costume** panel. It lists their unlocked Tekken 3 outfits, Tekken Tag outfits and skins from enabled packs. With Expanded’s **TTT1 Characters** installed, the panel shows the fighter wearing the selected outfit. Extra skins from Expanded and other packs require the **OpenGL** renderer.

### Legacy Costume Pack

The pack adds 19 outfits to the Skin Selector. It is on by default in the settings of **Skin Selector**, under **TMST**. It uses Expanded’s TTT1 character models. King’s three outfits, Nina’s dress and the Yoshimitsu, Armor King, Anna, Kazuya, Devil and Wang outfits also require your Tekken 2 disc. The dragon on Wang’s back comes from your Tekken 1 disc; without it, he keeps his Tekken Tag dragon.

| Fighter | Legacy 1 | Legacy 2 | Legacy 3 |
| --- | --- | --- | --- |
| Heihachi | Tekken 2 P2 | Tekken 2 P1 Old | Tekken 2 P1 Young |
| King | Tekken 1 P2 | Tekken 1 P3 | Tekken 2 P1 |
| Law | Tekken 2 P2 | Tekken 1 P1 |  |
| P.Jack | Tekken 2 P2 |  |  |
| Jack-2 | Tekken 1 P2 |  |  |
| Michelle | Tekken 1 P2 |  |  |
| Ganryu | Tekken 1 P2 |  |  |
| Nina | Tekken 2 P1 |  |  |
| Yoshimitsu | Tekken 2 P1 |  |  |
| Armor King | Tekken Tag P3 |  |  |
| Anna | Tekken 1 FMV |  |  |
| Kazuya | Tekken 1 P2 |  |  |
| Devil | Devil Kazuya |  |  |
| Wang | Tekken 1 P1 |  |  |

## Jukebox and Photo Mode

**Jukebox** assigns music per fighter. During a match, the opponent’s track plays regardless of the stage. Fighters without an assigned track use the usual stage music. The track list depends on your game files. The Tekken 2 disc includes ten Tekken 1 stage themes alongside its own soundtrack. A Tekken 1 disc adds the remaining songs. Tekken Tag Tournament and Tekken 5 Dark Resurrection music come from the files supplied to Expanded’s setup.

**Photo Mode** opens from **Photo** in the pause menu, or with **Select** while paused in Practice. Use the D-pad to move the camera, **L2/R2** to zoom and **Start** to adjust focus, blur, filters and frames. **△** hides the HUD and **✕** saves a PNG at the renderer’s resolution. Desktop photos are saved in `addons/tmst/screenshots/`. OpenGL supports the full preview. On Vulkan, the panel text and exact filter preview are unavailable.

## Installation

TMST installs into an existing copy of **[Tekken 3 Expanded](https://github.com/omarma/tekken3-expanded)**. Run Expanded’s own setup first and check that the game starts, then close it before installing the add-on. Allow about **2 GB** of free space for the music and other files that TMST prepares on your computer.

Your **Tekken 1** and **Tekken 2** disc images are optional. If you have them, setup can import the stages and music from each game. The Tekken 2 disc also supplies material for the Legacy Costume Pack, and the Tekken 1 disc supplies the dragon on Wang’s Legacy outfit. You can add either disc later by running setup again.

### Windows with ExpandedHub

On Windows, [ExpandedHub](https://github.com/ttanko96/ExpandedHub/releases/latest) handles the download, setup and rebuild. It can also update TMST in the same installation later and build the Android APK.

1. Open **Tekken 3 Expanded** in the hub. Install it there, or link the copy you already use.
2. If you want the Tekken 1 or Tekken 2 content, add your disc images under **Settings → ISO Management**.
3. Open **TMST Add-on** and click **Install**. Allow the setup scripts when prompted. The first install can take a few minutes while setup prepares the stages and music and rebuilds Expanded.
4. When installation finishes, return to **Tekken 3 Expanded** in the hub and click **Play** to open the launcher.

### Manual installation

1. Download the [TMST release ZIP](https://github.com/ttanko96/t3-expanded-addons/releases/latest) for Windows, macOS or Linux. Extract it into the `addons` folder inside your Expanded installation. The ZIP already contains the `tmst` folder. Check that `addons/tmst/addon.cmake` exists before continuing.
2. On **Expanded 1.5.0 or later**, open **Expanded’s setup** and click **Update & play**. It finds TMST in the add-ons folder and rebuilds the game with the mod installed.
3. To add optional disc images, open **Setup TMST** from `addons/tmst/` using the file for your platform listed below. Select your discs and click **Install & play** in the setup window. Expanded will reuse those discs on later updates. On **Expanded 1.4.1 or earlier**, use this installer in place of step 2, even if you have no optional discs.

<details>
<summary>Setup files and experimental platforms</summary>

| Platform | How to run setup |
| --- | --- |
| Windows 10/11 | Open `Setup TMST.cmd`. |
| macOS | Open `Setup TMST.command`. |
| Linux | Run `bash "Setup TMST.sh"` in the add-on folder. |
| Steam Deck | For Proton, copy the full installation from Windows. For a native build, follow the Linux steps inside Expanded’s Distrobox container. |
| Android | Install TMST on Windows or macOS, then run `Build Android APK (TMST).cmd` or `.command` in the add-on folder. Install the resulting APK using [Expanded’s Android guide](https://github.com/omarma/tekken3-expanded#android-experimental). |

macOS, Linux, Steam Deck and Android support is experimental.

</details>

### Enable the mods

Open the **Mods** tab in the Expanded launcher and look for the **TMST** group. All its mods start switched off. Enable the ones you want, then restart the game. For example, enabling **Jukebox** adds **JUKEBOX** to the main menu. If the TMST group is missing after a manual install, check the extraction path in step 1 and run setup again.

## Updating TMST

**ExpandedHub:** Close the game, open **TMST Add-on** in the hub and click **Update**. The hub updates your existing installation and rebuilds Expanded. When it finishes, launch the game from **Tekken 3 Expanded → Play**.

**Manual install.** Close the game before updating.

1. Download the [latest TMST ZIP for your platform](https://github.com/ttanko96/t3-expanded-addons/releases/latest). Move your existing `addons/tmst` folder somewhere outside `addons` as a backup, then extract the new ZIP into `addons`. This keeps files removed in the new release out of the build.
2. Copy the `workspace` folder from your backup into the new `addons/tmst` folder so setup can reuse the music and stages it already prepared. If you have Photo Mode pictures, copy your `screenshots` folder back too. For a Git installation, use `git pull --ff-only` in the add-on checkout instead of replacing the folder.
3. On **Expanded 1.5.0 or later**, run **Update & play** from Expanded’s setup. On **1.4.1 or earlier**, run **Setup TMST** again. Your mod settings, Jukebox choices and tournament progress carry over.

## Credits & licence

TMST is a fan-made, non-commercial add-on. Tekken and its characters, trademarks and game assets belong to Bandai Namco Entertainment. TMST is unaffiliated with Bandai Namco and distributes no game data.

The add-on uses the [PolyForm Noncommercial 1.0.0 licence](LICENSE). Its music tools adapt Matthew Stan’s work on Tekken 3 Expanded and the MAME C352 replay by R. Belmont and superctr ([BSD 3-Clause](licenses/MAME-BSD-3-Clause.txt)). The in-game lettering uses Fira Sans Medium by the Mozilla Foundation and Telefonica S.A. ([SIL Open Font License](tools/data/fonts/OFL.txt)).
