/* tmst.ui.skin-selector: a fighter's rows on the panel (the user's request,
 * 2026-11-29, docs/handoffs/skin_selector_prompt.md), in this order, each
 * only where it exists:
 *
 *   T3 P1..P3    a native on its TTT1 model of Tekken 3's own costume (TTT1
 *                keeps them in RP triangle, RK circle, Start; Anna's and
 *                Mokujin's in LP, LK, Anna's third in RP), each with its file;
 *   TTT P1..P2   the native's TTT1 costumes (LP square, LK cross; Anna's RK;
 *                Mokujin's RP alone: his RK and Start are his LK and RP again);
 *                a guest's costumes TTT P1..P3, each with its files;
 *   P1..P3       a native without TTT1 models (Gon, Dr. B: named T3 P1..P3;
 *                any without the import): the game's punch, kick and third
 *                costume (the third once unlocked, 0x80097EF4), the
 *                Expanded's model;
 *   LEGACY 1..3  the Legacy Costume Pack's (src/legacy/tmst_legacy.h, only
 *                with it and the Skin Selector on): costumes of the sample's
 *                PS1 skins rebuilt on the native's TTT1 model, each a TTT1
 *                variant of its own (5..7, the files P6..P8 the pack hands
 *                over); square, the punch costume (the user's request,
 *                2026-11-30: before the EXTRA rows);
 *   EXTRA 1..n   the Expanded's skins of the fighter (its outfit gallery's
 *                catalog, those whose pack the OpenGL renderer loaded): the
 *                key of the costume each is drawn over (square punch, cross
 *                kick), on the PS1 model (the skin is a texture of the PS1
 *                costume's), the skin worn in the fights (F5); then another
 *                add-on's cards in that gallery (Jarkins' skin and guest
 *                packs: extra, no stock skin; the user's request,
 *                2026-12-13), a native's and a guest's alike, each taken
 *                through the gallery (card: its index there), the model and
 *                paint the add-on's own.
 *
 * Each row says which button picks it (the panel hands it to the game, as
 * a press of the player's) and what the game and the Expanded then make of
 * it: the game's costume (0 punch, 1 kick, 2 third) and the TTT1 variant
 * (-1: the PS1 model, which the core's model hook keeps). The Expanded's
 * keys (src/tekken3_native_moves.c record_key, turn_keys): square / triangle
 * the punch costume, cross / circle the kick one, Start the third, R1 the
 * third for a native drawn by its TTT1 models with an RP model (the game
 * gets triangle); in Team Battle and Tekken Ball Start keeps its own job:
 * triangle takes the third costume there. Built and tested alone. */
#ifndef TMST_SKINS_ROWS_H
#define TMST_SKINS_ROWS_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

enum { TMST_ROW_T3, TMST_ROW_TTT, TMST_ROW_EXTRA, TMST_ROW_LEGACY };
/* Room for every card of a fighter (local 16: Jarkins 0.4.0 gives Yoshimitsu 12, the old 8 cut 4). */
enum { TMST_SKIN_EXTRAS_MAX = 128, TMST_SKIN_ROWS_MAX = TMST_SKIN_EXTRAS_MAX + 16, TMST_SKIN_LEGACY_MAX = 3 };
typedef struct {
    int kind;             /* TMST_ROW_* */
    int number;           /* P1 = 1 ..; EXTRA 1 .. */
    uint16_t button;      /* the pad bit that picks it (0x8000 square ... 0x0800 R1) */
    unsigned costume;     /* the game's: 0 punch, 1 kick, 2 third */
    int variant;          /* TTT1 model 0..4 (a LEGACY's 5..7), -1 the PS1 model (T3) or a guest's */
    int skin;             /* EXTRA: the gallery's skin, else -1 */
    int card;             /* EXTRA: another add-on's card, its index in the fighter's gallery, else -1 */
    int plain;            /* a native without TTT1 models: "P1" */
    int t3;               /* a stock fighter's Tekken 3 costume on its TTT1 model: "T3 P<t3>", else 0 */
    int shown;            /* the number in its name ("TTT P<shown>") */
    int dr;               /* a DR character's costume: "T5DR P<shown>" (the user's request, 2026-12-13) */
} TmstSkinRow;

/* What a fighter has, read from the game and the Expanded. */
typedef struct {
    unsigned id;          /* the game's character ID */
    int guest;            /* a TTT1 guest (ID 23 ..) */
    int dr;               /* ... a DR character (Devil Jin: Tekken 5 DR's), its costumes T5DR P1 .. */
    int third_unlocked;   /* its bit in 0x80097EF4 (a native) */
    int rp_model;         /* tekken3_ttt1_native_rp_model: R1 is its third */
    unsigned variants;    /* a native: bit v, its TTT1 model v imported (0..4, TMST_RANDOM_CELL) */
    unsigned char same[5]; /* a native: 1 + the earlier variant whose model and textures variant v's are, 0
                            * none (Mokujin's RK and Start: his LK and RP); left out where that one is shown */
    unsigned guest_files; /* a guest: bit c, its costume c's files */
    int start_busy;       /* Team Battle, Tekken Ball: Start is no pick */
    int extras;           /* the fighter's skins (a native), then the add-ons' cards (a native, a guest) */
    int extra_skin[TMST_SKIN_EXTRAS_MAX];        /* each one's T3_SKIN_* (-1 a card) */
    int extra_card[TMST_SKIN_EXTRAS_MAX];        /* a card's gallery index, -1 a skin */
    uint16_t extra_button[TMST_SKIN_EXTRAS_MAX]; /* the key of the costume it is drawn over */
    int legacies;         /* the Legacy Costume Pack's costumes of the fighter (a native, a guest) */
    int legacy_variant[TMST_SKIN_LEGACY_MAX];    /* each one's TTT1 variant (5..7) */
} TmstSkinFacts;

enum { TMST_EDDY = 8, TMST_KUMA = 11, TMST_MOKUJIN = 15, TMST_GON = 17, TMST_ANNA = 18, TMST_DRB = 19, TMST_NATIVES = 21 };
/* L5: TTT1's variant 7, the cabinet's random cell's model (Xiaoyu's P8, the green one; the
 * Expanded's F37): no button gives it, so its row is a TTT row on square (the punch costume,
 * the variant's) whose model the core's model hook hands over; number 8 (its file's P8). */
enum { TMST_RANDOM_CELL = 7 };

/* The rows of a fighter, up to `max`; returns how many. */
int tmst_skin_rows(const TmstSkinFacts *f, TmstSkinRow *rows, int max);
/* "TTT P4", "P1", "LEGACY 1", "EXTRA 2", "T5DR P1". */
void tmst_skin_row_label(const TmstSkinRow *r, char *out, unsigned size);
/* Team Battle's Random fill (Start on the team grid; the user's request, 2026-12-13, all of the
 * rows since 2026-12-19): a place's row among all of the fighter's, whatever CPU COSTUME says,
 * each the same chance, another add-on's cards too (issue #44). `costume`, the game's for the place:
 * Panda (Kuma's 1) and Tiger (Eddy's 2) stay themselves, and Kuma and Eddy do not turn into
 * them. Its index in rows, -1 none. */
int tmst_skin_fill_row(const TmstSkinRow *rows, int n, unsigned id, unsigned costume, unsigned draw);
/* CPU COSTUME = RANDOM (the user's request, 2026-12-13): one of a fighter's rows, each the
 * same chance, another add-on's cards only with `cards` (issue #44).
 * Returns its index in rows, -1 none. */
int tmst_skin_random_row(const TmstSkinRow *rows, int n, int cards, unsigned draw);
/* A Team Battle's CPU member (issue #43): CPU COSTUME = TEKKEN TAG TOURNAMENT (`ttt`) one of
 * the fighter's TTT P1 and P2 (T5DR's too), TEKKEN 3 one of its T3 rows, each the same chance.
 * `costume` as for tmst_skin_fill_row. Its index in rows, -1 none (the Expanded's). */
int tmst_skin_cpu_row(const TmstSkinRow *rows, int n, int ttt, unsigned id, unsigned costume, unsigned draw);

/* An add-on's guest pack and the game's costume `c` (1..3) of the guest `key` ("Kazuya"):
 * nonzero when the costume in mods/ttt1 is the pack's (local #9), 0 when it is another's
 * (the TTT1 import's own). `base`: the game's folder, a slash at its end. */
int tmst_skin_pack_installed(const char *base, const char *key, unsigned c, const char *folder);

#ifdef __cplusplus
}
#endif
#endif
