/* tmst.ui.skin-selector: a fighter's rows (tmst_skins_rows.h). */
#include "tmst_skins_rows.h"
#include <stdio.h>
#include <string.h>

enum { SQUARE = 0x8000, CROSS = 0x4000, CIRCLE = 0x2000, TRIANGLE = 0x1000, R1 = 0x0800, START = 0x0008 };

static int add(TmstSkinRow *rows, int n, int max, int kind, int number, uint16_t button, unsigned costume, int variant) {
    if (n >= max || !button) return n;
    TmstSkinRow *r = &rows[n];
    r->kind = kind; r->number = number; r->button = button; r->costume = costume; r->variant = variant; r->skin = -1; r->card = -1;
    r->plain = 0; r->t3 = 0; r->shown = number; r->dr = 0;
    return n + 1;
}

/* The third costume's key: R1 where the Expanded turns it (a native on its
 * TTT1 models with an RP model), else Start, triangle where Start keeps its
 * own job. */
static uint16_t third_key(const TmstSkinFacts *f) {
    if (f->rp_model) return R1;
    return f->start_busy ? TRIANGLE : START;
}

/* The Legacy Costume Pack's after the TTT (or P) rows, before the EXTRA ones:
 * LEGACY 1..n, square (the punch costume), each its own TTT1 variant. */
static int add_legacies(const TmstSkinFacts *f, TmstSkinRow *rows, int n, int max) {
    for (int k = 0; k < f->legacies && k < TMST_SKIN_LEGACY_MAX; k++)
        if (f->legacy_variant[k] >= 5) n = add(rows, n, max, TMST_ROW_LEGACY, k + 1, SQUARE, 0, f->legacy_variant[k]);
    return n;
}

/* The fighter's skins after its other rows: EXTRA 1..n, each on the key of its costume
 * (an add-on's card on the key the gallery hands the game for it). */
static int add_extras(const TmstSkinFacts *f, TmstSkinRow *rows, int n, int max) {
    for (int k = 0; k < f->extras && k < TMST_SKIN_EXTRAS_MAX; k++) {
        uint16_t b = f->extra_button[k];
        unsigned costume = b == CROSS ? 1 : b == START ? 2 : 0;
        if (b == START && f->start_busy) continue;
        int was = n;
        n = add(rows, n, max, TMST_ROW_EXTRA, n + 1, b, costume, -1);
        if (n > was) { rows[was].skin = f->extra_skin[k]; rows[was].card = f->extra_card[k]; }
    }
    int k = 0;
    for (int i = 0; i < n; i++) if (rows[i].kind == TMST_ROW_EXTRA) rows[i].number = rows[i].shown = ++k;
    return n;
}

int tmst_skin_rows(const TmstSkinFacts *f, TmstSkinRow *rows, int max) {
    int n = 0;
    if (!f || !rows || max <= 0) return 0;
    if (f->guest) {
        /* A guest has no PS1 model: its costumes, the first always; the third on
         * Start, on triangle where Start keeps its own job (Team Battle, Tekken
         * Ball: the Expanded's selector gives a guest's third on either,
         * src/tekken3_ttt1_roster.c patch_third_costume_lookup). Named in order
         * (Tetsujin's two: TTT P1, TTT P2), each keeping its costume's number. */
        n = add(rows, n, max, TMST_ROW_TTT, 1, SQUARE, 0, -1);
        if (f->guest_files & 2) n = add(rows, n, max, TMST_ROW_TTT, 2, CROSS, 1, -1);
        if (f->guest_files & 4) n = add(rows, n, max, TMST_ROW_TTT, 3, f->start_busy ? TRIANGLE : START, 2, -1);
        for (int i = 0; i < n; i++) { rows[i].shown = i + 1; rows[i].dr = f->dr; }
        /* LEGACY 1..n after them (P.Jack's, 2026-12-01), then the add-ons' cards (EXTRA). */
        return add_extras(f, rows, add_legacies(f, rows, n, max), max);
    }
    if (f->id >= TMST_NATIVES) return 0;
    if (!(f->variants & 0x1f)) {                  /* no TTT1 model (Gon, Dr. B; no import): the game's costumes */
        n = add(rows, n, max, TMST_ROW_TTT, 1, SQUARE, 0, -1);
        n = add(rows, n, max, TMST_ROW_TTT, 2, CROSS, 1, -1);
        if (f->third_unlocked) n = add(rows, n, max, TMST_ROW_TTT, 3, third_key(f), 2, -1);
        /* Gon's and Dr. B's are Tekken 3's own costumes (shown by their Tekken 3
         * models): T3 P1..P3; any other's (no import) P1..P3. */
        for (int i = 0; i < n; i++) {
            rows[i].plain = 1;
            if (f->id == TMST_GON || f->id == TMST_DRB) rows[i].t3 = rows[i].number;
        }
        return add_extras(f, rows, add_legacies(f, rows, n, max), max);
    }
    /* Each variant's row (its button, the game's costume). Triangle picks the RP
     * model only with its file (rp_model); Start's model is the third costume's,
     * only once unlocked (else the game's punch costume, and its LP model). */
    TmstSkinRow v[5];
    int has[5] = {0};
    if (f->variants & 1) has[0] = add(v, 0, 5, TMST_ROW_TTT, 1, SQUARE, 0, 0);
    if (f->variants & 2) has[1] = add(v + 1, 0, 1, TMST_ROW_TTT, 2, CROSS, 1, 1);
    if ((f->variants & 4) && f->rp_model) has[2] = add(v + 2, 0, 1, TMST_ROW_TTT, 3, TRIANGLE, 0, 2);
    if (f->variants & 8) has[3] = add(v + 3, 0, 1, TMST_ROW_TTT, 4, CIRCLE, 1, 3);
    if ((f->variants & 16) && f->third_unlocked && (f->rp_model || !f->start_busy))
        has[4] = add(v + 4, 0, 1, TMST_ROW_TTT, 5, third_key(f), 2, 4);
    /* A variant whose files are an earlier shown one's is that row again (the user's
     * report, 2026-11-29: Mokujin's TTT P2 is his T3 P2). */
    for (int k = 1; k < 5; k++) {
        int u = (int)f->same[k] - 1;
        if (has[k] && u >= 0 && u < k && has[u]) has[k] = 0;
    }
    /* TTT1 keeps Tekken 3's own costumes in a stock fighter's RP, RK and Start
     * (Anna's and Mokujin's in LP and LK, Anna's third in RP: the Expanded's
     * t3_costume_variant, B188): those first, named T3 P1..P3, then TTT1's own
     * (the user's request, 2026-11-29). The rows keep their variant's number
     * (TTT P3 ...) for the opponents' rules; only the name and the place change. */
    static const int stock[5] = {2, 3, 4, 0, 1}, anna[5] = {0, 1, 2, 3, 4}, mokujin[5] = {0, 1, 2, 3, 4};
    int t3_count = f->id == TMST_ANNA ? 3 : f->id == TMST_MOKUJIN ? 2 : 3;
    const int *order = f->id == TMST_ANNA ? anna : f->id == TMST_MOKUJIN ? mokujin : stock;
    int t3 = 0, ttt = 0;
    for (int i = 0; i < 5; i++) {
        int k = order[i];
        /* L5: a stock fighter without a Start model (Gun Jack, King: no P5) keeps Tekken 3's
         * third costume on its PS1 model (Gun Jack's Jack-2), once unlocked: T3 P3 on Start
         * (triangle where Start keeps its own job), the model hook's T3 rule. */
        if (k == 4 && order == stock && !(f->variants & 16) && f->third_unlocked && n < max) {
            n = add(rows, n, max, TMST_ROW_T3, 3, f->start_busy ? TRIANGLE : START, 2, -1);
            rows[n - 1].t3 = ++t3;
            continue;
        }
        if (!has[k] || n >= max) continue;
        rows[n] = v[k];
        if (i < t3_count) rows[n].t3 = ++t3; else rows[n].shown = ++ttt;
        n++;
    }
    /* L5: the random cell's model (Xiaoyu's green P8) after TTT1's own. */
    if (f->variants >> TMST_RANDOM_CELL & 1) {
        int was = n;
        n = add(rows, n, max, TMST_ROW_TTT, 8, SQUARE, 0, TMST_RANDOM_CELL);
        if (n > was) rows[was].shown = ++ttt;
    }
    return add_extras(f, rows, add_legacies(f, rows, n, max), max);
}

void tmst_skin_row_label(const TmstSkinRow *r, char *out, unsigned size) {
    if (!out || !size) return;
    if (!r) { out[0] = 0; return; }
    if (r->kind == TMST_ROW_EXTRA) snprintf(out, size, "EXTRA %d", r->number);
    else if (r->kind == TMST_ROW_LEGACY) snprintf(out, size, "LEGACY %d", r->number);
    else if (r->t3) snprintf(out, size, "T3 P%d", r->t3);
    else if (r->plain) snprintf(out, size, "P%d", r->number);
    else if (r->dr) snprintf(out, size, "T5DR P%d", r->shown);
    else snprintf(out, size, "%s P%d", r->kind == TMST_ROW_T3 ? "T3" : "TTT", r->shown);
}

int tmst_skin_random_row(const TmstSkinRow *rows, int n, int cards, unsigned draw) {
    int count = 0;
    for (int i = 0; rows && i < n; i++) count += cards || !(rows[i].kind == TMST_ROW_EXTRA && rows[i].card >= 0);
    if (!count) return -1;
    int k = (int)(draw % (unsigned)count);
    for (int i = 0; i < n; i++)
        if ((cards || !(rows[i].kind == TMST_ROW_EXTRA && rows[i].card >= 0)) && !k--) return i;
    return -1;
}

/* Kuma's kick costume is Panda, Eddy's third Tiger: a row that makes the place another fighter. */
static int same_fighter(const TmstSkinRow *r, unsigned id, unsigned costume) {
    if (id == TMST_KUMA) return (r->costume == 1) == (costume == 1);
    if (id == TMST_EDDY) return (r->costume == 2) == (costume == 2);
    return 1;
}
enum { POOL_T3, POOL_TTT, POOL_ALL };
static int in_pool(const TmstSkinRow *r, int pool, unsigned id, unsigned costume) {
    if (!same_fighter(r, id, costume)) return 0;
    if (pool == POOL_ALL) return 1;
    if (r->kind != TMST_ROW_T3 && r->kind != TMST_ROW_TTT) return 0;
    int t3 = r->t3 || r->kind == TMST_ROW_T3;
    return pool == POOL_TTT ? !t3 && !r->plain && r->shown <= 2 : t3;
}
static int pool_row(const TmstSkinRow *rows, int n, int pool, unsigned id, unsigned costume, unsigned draw) {
    int count = 0;
    for (int i = 0; rows && i < n; i++) count += in_pool(&rows[i], pool, id, costume);
    if (!count) return -1;
    int k = (int)(draw % (unsigned)count);
    for (int i = 0; i < n; i++) if (in_pool(&rows[i], pool, id, costume) && !k--) return i;
    return -1;
}
int tmst_skin_cpu_row(const TmstSkinRow *rows, int n, int ttt, unsigned id, unsigned costume, unsigned draw) {
    return pool_row(rows, n, ttt ? POOL_TTT : POOL_T3, id, costume, draw);
}
int tmst_skin_fill_row(const TmstSkinRow *rows, int n, unsigned id, unsigned costume, unsigned draw) {
    return pool_row(rows, n, POOL_ALL, id, costume, draw);
}

/* Nonzero when both files are there with the same bytes. */
static int same_bytes(const char *a, const char *b) {
    FILE *f = fopen(a, "rb"), *g = fopen(b, "rb");
    int same = f && g;
    while (same) {
        char x[4096], y[4096];
        size_t n = fread(x, 1, sizeof x, f), m = fread(y, 1, sizeof y, g);
        if (n != m || memcmp(x, y, n)) same = 0;
        if (n < sizeof x) break;
    }
    if (f) fclose(f);
    if (g) fclose(g);
    return same;
}
int tmst_skin_pack_installed(const char *base, const char *key, unsigned c, const char *folder) {
    /* The model and its paint: two packs of a costume, or a pack and the import, may share the model. */
    static const char *const kind[] = {"tim", "3dm"};
    for (int i = 0; i < 2; i++) {
        char game[4300], pack[4300];
        snprintf(game, sizeof game, "%smods/ttt1/%s-TTT1-arcade-P%u.%s", base, key, c, kind[i]);
        snprintf(pack, sizeof pack, "%smods/jarkins-guests/%s/data/%s-TTT1-arcade-P%u.%s", base, folder, key, c, kind[i]);
        if (!same_bytes(game, pack)) return 0;
    }
    return 1;
}
