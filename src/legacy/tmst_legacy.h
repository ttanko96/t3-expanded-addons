/* tmst.costumes.legacy: the Legacy Costume Pack (the user's request,
 * 2026-11-30, docs/handoffs/handoff_legacy_costumes.md).
 *
 * The sample's skins (C:/Games/UltimateTekken3/skin, painted on the PS1
 * models) rebuilt on the natives' TTT1 models by the setup (tools/legacy/,
 * from the player's TTT1 import and discs): workspace/legacy/
 * <Name>-Legacy-<k>.{3dm,relocs,tim,face,acc}, staged beside the game under
 * mods/tmst-data. Never in git: they are made of the games' data.
 *
 * Each costume k (1..3) of a native is a TTT1 variant of its own: the k-th
 * of 5, 6, 7 (files P6..P8) the Expanded has no file of (Xiaoyu's P8 is her
 * random cell's). The Expanded reads a native's TTT1 model by its variant
 * (src/tekken3_ttt1_mod.c read_model, native_variant_present: P1..P8); while
 * the pack is on, the add-on's fopen (src/tekken2/tmst_tekken2_stages.c)
 * hands it ours for <root>/<Name>-Native-TTT1-arcade-P<v + 1>.<ext>, and
 * tekken3_ttt1_native_variant_file says 0 for those variants, so that the
 * Expanded's own draws (the CPU's, the random cell's) never pick one. The
 * Skin Selector's LEGACY rows pick them (src/skins/tmst_skins.c, its model
 * hook). Off, nothing is handed over: the files are not there for the game.
 *
 * A guest (P.Jack, the user's request, 2026-12-01) the same with its own
 * files: <Name>-TTT1-arcade-P<c + 1> (the Expanded's guest prefix, "Pjack"),
 * costumes 5..7 (its own are 0..2: the Expanded's lists never see ours); the
 * Skin Selector's hook answers its costume through the core's
 * tekken3_cpu_guest_costume wrap (src/tekken3_ttt1_mod.c guest_costume asks
 * it for either side), and the Expanded reads <Name>-TTT1-arcade-P6.* .
 *
 * A setting of the Skin Selector's feature (mods/tmst.ui.skin-selector, as
 * Tekken 2 Content's parts are of theirs): the Skin Selector is a must; without it the pack stays off (logged). */
#ifndef TMST_LEGACY_H
#define TMST_LEGACY_H
#include <stdio.h>
#ifdef __cplusplus
extern "C" {
#endif

enum { TMST_LEGACY_MAX = 3, TMST_LEGACY_FIRST_VARIANT = 5 };

/* Nonzero while the pack is on: its package's switch, the Skin Selector on,
 * the build's fopen and variant hooks there. */
int tmst_legacy_on(void);
/* How many costumes of the pack fighter `id` (a native, a guest) has (0 off). */
int tmst_legacy_count(unsigned id);
/* Costume k's (1 ..) TTT1 variant (5..7; a guest's costume, 5..7 too), -1 none. */
int tmst_legacy_variant(unsigned id, int k);
/* The costume (1 ..) variant v of fighter `id` is, 0 none. */
int tmst_legacy_of_variant(unsigned id, unsigned v);
/* The costume (1 ..) native `id` wears on player p's side in this fight (the files the
 * Expanded wants for that side: a player's or the CPU's, Team Battle's member on the
 * field), 0 none of the pack's or another fighter. */
int tmst_legacy_worn(unsigned p, unsigned id);
/* src/tekken2/tmst_tekken2_stages.c's fopen: ours for a costume's file, NULL
 * otherwise (the file as it is). */
FILE *tmst_legacy_fopen(const char *path, const char *mode);

#ifdef __cplusplus
}
#endif
#endif
