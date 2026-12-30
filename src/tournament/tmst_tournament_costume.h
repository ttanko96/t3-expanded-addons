/* tmst.tournament: the opponents wear the player's costume button (the
 * user's request, 2026-11-20: as Tekken 3's Arcade gave every opponent the
 * player's punch or kick costume, with TTT1's buttons too).
 *
 * A native drawn by its TTT1 models has one a button (the Expanded's
 * variants, src/tekken3_native_moves.c key_variant: 0 square LP, 1 cross
 * LK, 2 triangle RP, 3 circle RK, 4 Start, R1's), the game's costume the
 * one the model stands for (LP, RP 0; LK, RK 1; Start 2). R1 without a
 * Start model is triangle. Fighters of their own in a tournament: Kuma
 * keeps to his own costume (his cross and circle models are Panda: square,
 * triangle instead), Panda wears his (cross for square and cross, circle
 * for the rest), Eddy's R1 is triangle (his Start is Tiger), Tiger is his
 * Start. A native without TTT1 models: the game's costume of the button
 * (R1 its third, unlocked, else triangle's). A guest: its first costume
 * for square, triangle and R1, its second for cross and circle (when it
 * has one). Built and tested alone. */
#ifndef TMST_TOURNAMENT_COSTUME_H
#define TMST_TOURNAMENT_COSTUME_H
#ifdef __cplusplus
extern "C" {
#endif

enum { TMST_KEY_SQUARE, TMST_KEY_CROSS, TMST_KEY_TRIANGLE, TMST_KEY_CIRCLE, TMST_KEY_R1, TMST_KEYS };
/* variant: the TTT1 model (0..4), -1 none (the Expanded's own choice);
 * costume: the game's (0 punch, 1 kick, 2 third). */
typedef struct {
    int variant;          /* the TTT1 model 0..4, -1 none */
    unsigned costume;     /* the game's */
    int ps1;              /* the PS1 model, whatever the Expanded would draw (the Skin Selector's T3 rows) */
    int extra;            /* the Skin Selector's EXTRA: the opponent's extra skin (its index), -1 none */
} TmstCostume;
/* Whether the native has its TTT1 model `variant` (its file imported). */
typedef int (*TmstHasVariant)(unsigned variant, void *ctx);

/* The native `who` (a tournament key: "kuma", "panda", "eddy", "tiger",
 * ...) for the player's key; third_unlocked: its third costume is. */
TmstCostume tmst_costume_native(int key, const char *who, TmstHasVariant has, void *ctx, int third_unlocked);
/* A guest for the player's key; have: its costumes' files (bit 0 the
 * first, bit 1 the second, bit 2 the third). */
TmstCostume tmst_costume_guest(int key, unsigned have);

/* With the Skin Selector on (the user's request, 2026-11-29): the opponents
 * wear the player's category, the row of the panel the player took
 * (src/skins/tmst_skins_rows.h; cat TMST_CAT_*, number 1 ..):
 *   T3 Pk   the opponent's T3 Pk, on its PS1 model (P3 without the third
 *           unlocked: P1); Kuma's P2 is Panda and Eddy's P3 Tiger, fighters
 *           of their own in a tournament: they keep their P1, Panda his P2,
 *           Tiger his P3;
 *   TTT Pk  the opponent's TTT model k (the cabinet's variant k - 1, its file
 *           imported, the model the fighter's own: Kuma's LK / RK and Eddy's
 *           Start are Panda's and Tiger's), else its T3 equivalent (LP, RP
 *           P1; LK, RK P2; Start P3); Panda and Tiger as tmst_costume_native;
 *   EXTRA   one of the opponent's `extras` (draw % extras), none: T3 P1;
 *   LEGACY  the same with its Legacy Costume Pack's costumes for `extras`
 *           (c.extra the costume's index; the caller makes it its TTT1
 *           variant), none: T3 P1 (the user's decision, 2026-11-30).
 * A guest: costume k - 1 (TTT by the variant's costume), P2 / P3 without
 * their files P1; EXTRA as a native's. */
enum { TMST_CAT_T3, TMST_CAT_TTT, TMST_CAT_EXTRA, TMST_CAT_LEGACY };
TmstCostume tmst_costume_native_cat(int cat, int number, const char *who, TmstHasVariant has, void *ctx,
                                    int third_unlocked, int extras, unsigned draw);
TmstCostume tmst_costume_guest_cat(int cat, int number, unsigned have, int extras, unsigned draw);

/* The very row the Skin Selector names (src/skins/tmst_skins_rows.c; the
 * Challenge's Missions): T3 P1..P3 a native's TTT1 models RP, RK and Start
 * (Anna's and Mokujin's LP, LK and RP), TTT P1, P2 its LP and LK (Anna's RK,
 * Mokujin's RP), P3 the random cell's (Xiaoyu's green; none: LP); Panda T3 the
 * RK, TTT the LK, whatever the number; a model
 * not imported: the game's costume on the PS1 model. A guest: the
 * number-th costume it has, its first without the files. LEGACY is the caller's. */
TmstCostume tmst_costume_row(int cat, int number, const char *who, int guest, TmstHasVariant has, void *ctx, unsigned have);

/* With the Legacy Costume Pack on (the user's request, 2026-12-19, with issue
 * #42): the bosses' own costume, whatever the player's category or key, in
 * the fights and the intros: T1 Heihachi LEGACY 3; T2 Kazuya TTT P1, Devil
 * LEGACY 1; T3 Ogre and True Ogre T3 P1 (on the TTT1 model: its RP, the TTT
 * category's number 3); TTT Unknown TTT P1. Tournament t's (TMST_TOURNEY_*)
 * for `who`: 1 with its category and number, 0 none. */
int tmst_costume_boss(int t, const char *who, int *cat, int *number);
/* In a cinematic the Expanded draws a native by its costume alone (its
 * src/tekken3_ttt1_mod.c cine_native: the model P1, P2 or P5 for costume 0, 1,
 * 2). `path` such a file of the native `who` (<root>/<Who>-Native-TTT1-arcade-
 * P<n>.<ext>) in c's costume: 1 and the same file of c's model in `out`; 0
 * another file, no TTT1 model, or that model already. */
int tmst_costume_intro_path(const char *path, const char *who, TmstCostume c, char *out, unsigned size);

#ifdef __cplusplus
}
#endif
#endif
