/* tmst.tournament: the opponents' costume from the player's button
 * (tmst_tournament_costume.h). */
#include "tmst_tournament_costume.h"
#include <string.h>

enum { LP, LK, RP, RK, START };

static unsigned variant_costume(int v) { return v == START ? 2 : v == LK || v == RK ? 1 : 0; }
static unsigned key_costume(int key) { return key == TMST_KEY_CROSS || key == TMST_KEY_CIRCLE ? 1 : 0; }
static int has_v(TmstHasVariant has, void *ctx, int v) { return v >= 0 && has && has((unsigned)v, ctx); }

TmstCostume tmst_costume_native(int key, const char *who, TmstHasVariant has, void *ctx, int third_unlocked) {
    TmstCostume c = {-1, 0, 0, -1};
    if (key < 0 || key >= TMST_KEYS) key = TMST_KEY_SQUARE;
    if (!who) who = "";
    if (!strcmp(who, "tiger")) {
        c.variant = has_v(has, ctx, START) ? START : -1;
        c.costume = 2;
        return c;
    }
    if (!strcmp(who, "panda")) {
        int v = key == TMST_KEY_SQUARE || key == TMST_KEY_CROSS ? LK : RK;
        if (!has_v(has, ctx, v)) v = v == LK ? RK : LK;
        c.variant = has_v(has, ctx, v) ? v : -1;
        c.costume = 1;
        return c;
    }
    if (!strcmp(who, "kuma")) key = key == TMST_KEY_CROSS ? TMST_KEY_SQUARE : key == TMST_KEY_CIRCLE ? TMST_KEY_TRIANGLE : key;
    if (!strcmp(who, "eddy") && key == TMST_KEY_R1) key = TMST_KEY_TRIANGLE;
    int any = 0;
    for (int v = LP; v <= START; v++) any |= has_v(has, ctx, v);
    if (any) {
        int v = key;                          /* the keys are the variants' order */
        if (v == START && !has_v(has, ctx, START)) v = RP;
        if (has_v(has, ctx, v)) { c.variant = v; c.costume = variant_costume(v); return c; }
        if (key == TMST_KEY_R1) key = TMST_KEY_TRIANGLE;
        c.costume = key_costume(key);         /* no such model: the game's costume, the Expanded's model */
        return c;
    }
    c.costume = key == TMST_KEY_R1 ? (third_unlocked ? 2 : 0) : key_costume(key);
    return c;
}

TmstCostume tmst_costume_guest(int key, unsigned have) {
    TmstCostume c = {-1, key_costume(key), 0, -1};
    if (c.costume == 1 && !(have & 2)) c.costume = 0;
    return c;
}

/* The opponent's T3 Pk on its PS1 model. */
static TmstCostume t3(int number, const char *who, int third_unlocked) {
    TmstCostume c = {-1, 0, 1, -1};
    unsigned costume = number >= 1 && number <= 3 ? (unsigned)number - 1 : 0;
    if (costume == 2 && !third_unlocked) costume = 0;
    if (!strcmp(who, "tiger")) costume = 2;
    else if (!strcmp(who, "panda")) costume = 1;
    else if (!strcmp(who, "kuma") && costume == 1) costume = 0;   /* his kick costume is Panda */
    else if (!strcmp(who, "eddy") && costume == 2) costume = 0;   /* his third is Tiger */
    c.costume = costume;
    return c;
}

TmstCostume tmst_costume_native_cat(int cat, int number, const char *who, TmstHasVariant has, void *ctx,
                                    int third_unlocked, int extras, unsigned draw) {
    if (!who) who = "";
    if (cat == TMST_CAT_EXTRA || cat == TMST_CAT_LEGACY) {
        if (extras > 0) { TmstCostume c = {-1, 0, 0, (int)(draw % (unsigned)extras)}; return c; }
        return t3(1, who, third_unlocked);
    }
    if (cat != TMST_CAT_TTT) return t3(number, who, third_unlocked);
    /* L5: the Skin Selector's random cell row (TTT number 8, Xiaoyu's green P8): its model too. */
    if (number == 8 && has_v(has, ctx, 7)) { TmstCostume c = {7, 0, 0, -1}; return c; }
    int v = number >= 1 && number <= 5 ? number - 1 : LP;
    if (!strcmp(who, "tiger") || !strcmp(who, "panda")) {
        TmstCostume c = tmst_costume_native(v, who, has, ctx, third_unlocked);
        if (c.variant < 0) c.ps1 = 1;
        c.extra = -1;
        return c;
    }
    int own = has_v(has, ctx, v);
    if (!strcmp(who, "kuma") && (v == LK || v == RK)) own = 0;   /* Panda's models */
    if (!strcmp(who, "eddy") && v == START) own = 0;               /* Tiger's */
    if (own) { TmstCostume c = {v, variant_costume(v), 0, -1}; return c; }
    return t3((int)variant_costume(v) + 1, who, third_unlocked);
}

TmstCostume tmst_costume_guest_cat(int cat, int number, unsigned have, int extras, unsigned draw) {
    TmstCostume c = {-1, 0, 0, -1};
    if (cat == TMST_CAT_EXTRA || cat == TMST_CAT_LEGACY) {
        if (extras > 0) c.extra = (int)(draw % (unsigned)extras);
        return c;
    }
    unsigned costume = cat == TMST_CAT_TTT ? variant_costume(number >= 1 && number <= 5 ? number - 1 : LP)
                                           : number >= 1 && number <= 3 ? (unsigned)number - 1 : 0;
    if (costume && !(have >> costume & 1)) costume = 0;
    c.costume = costume;
    return c;
}
