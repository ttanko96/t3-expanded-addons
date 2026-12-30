/* tmst.ui.skin-selector: the Skin Selector (the user's request, 2026-11-29,
 * docs/handoffs/skin_selector_prompt.md, handoff_skin_selector.md).
 *
 * Switched on (the Mods tab, TMST group), a fighter is picked on the grids
 * through its panel: cross (square, triangle and circle too; the user's request,
 * 2026-12-13) opens a panel of the fighter's rows (T3 P1..P3,
 * TTT P1..P5, a guest's P1..P3; tmst_skins_rows.h), left / right / up / down
 * turn it, cross takes the row, circle goes back to the grid. The row's
 * button then goes to the game for a few polls as the player's press (the
 * Expanded's MOVESET card opens on it as on any pick), and a T3 row keeps
 * the PS1 model through the core's model hook (src/core/tmst_costume.c).
 * The other picking keys (R1; Start but where it
 * has its own job: Team Battle's random team, Tekken Ball) do nothing on the
 * grid, and the Expanded's outfit gallery (L1, the keyboard's [ ] ; ') does
 * not open. Devil Jin (both punches) is no pick then (the user's decision:
 * it leaves the Expanded too). Panda and Tiger are Kuma's and Eddy's rows.
 *
 * Switched off, nothing of this runs: the grids are the Expanded's.
 *
 * The grids, as the Expanded reads them (src/tekken3_native_moves.c,
 * arcade_grid, vs_grid_open, team_grid_open, cursor_character, confirmed,
 * driven_by): the Arcade grid (screen 9: Arcade, Time Attack, Survival,
 * Practice, Tekken Force) and the VS grid (screen 10: VS, Team Battle,
 * Tekken Ball, QUICK SELECT, Practice's dummy). Tournament Mode's grid is
 * Team Battle's: only while the player picks there (tmst_tournament_grid_state). */
#include "psx_sdl.h"
#include "mod_plugins.h"
#include "memcard.h"
#include "tmst_core.h"
#include "tmst_compat.h"
#include "tmst_input.h"
#include "tmst_overlay.h"
#include "tmst_costume.h"
#include "tmst_files.h"
#include "tekken3_outfits.h"
#include "tmst_skins_rows.h"
#include "tmst_skins_preview.h"
#include "tmst_legacy.h"
#include <dirent.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* The Expanded's (weak: absent from an Expanded without its TTT1 roster). */
extern unsigned tekken3_ttt1_grid_character(unsigned cell) __attribute__((weak));
extern int tekken3_ttt1_native_variant_file(unsigned id, unsigned v) __attribute__((weak));
extern int tekken3_ttt1_native_rp_model(unsigned id) __attribute__((weak));
extern int tekken3_guest_character(unsigned id) __attribute__((weak));
extern int tekken3_dr_character(unsigned id) __attribute__((weak));
extern unsigned tekken3_guest_costume_files(unsigned id) __attribute__((weak));
extern int tekken3_native_moves_available(unsigned id) __attribute__((weak));
extern int tekken3_stage_select_open(void) __attribute__((weak));
extern int gpu_tekken3_selector_active(void) __attribute__((weak));
extern const char *tekken3_ttt1_asset_root(void) __attribute__((weak));
extern const char *tekken3_guest_key(unsigned id) __attribute__((weak));
extern int tekken3_guest_sfx_pack_path(unsigned id, char *out, size_t size) __attribute__((weak));
int tmst_game_options_add(const char *name, const char *const *labels, unsigned count, unsigned value,
                          unsigned default_value, unsigned modes);   /* src/compat/tmst_game_options.c */

enum { SCREEN = 0x800ae204, PHASE = 0x800ae224, MODE = 0x800afa88, MENU = 4, SELECT_SCREEN = 9, VS_SCREEN = 10,
       TEAM_BATTLE = 2, PRACTICE = 5, TEKKEN_BALL = 7, TEKKEN_FORCE = 8, ABSENT = 22, CHOOSING = 1, CHOOSING_CPU = 3,
       ARCADE_BLOCKS = 0x8011864c, ARCADE_STRIDE = 0x7c, VS_BLOCKS = 0x800b8d70, VS_STRIDE = 172, VS_CHOOSING = 3,
       QUICK_CPU = 7, TEAM_FULL = 10, THIRD_COSTUMES = 0x80097ef4, HUMANS = 0x800ae1f8, RECORDS = 0x80097d40,
       IDS = 64, INJECT_POLLS = 3, LOADING = 11, FIGHT = 8, FIGHTERS = 0x800add5c, COSTUMES = 0x800add98 };
enum { B_SELECT = TMST_PAD_SELECT, B_START = TMST_PAD_START, B_UP = TMST_PAD_UP, B_RIGHT = TMST_PAD_RIGHT,
       B_DOWN = TMST_PAD_DOWN, B_LEFT = TMST_PAD_LEFT, B_L1 = TMST_PAD_L1, B_R1 = TMST_PAD_R1,
       B_TRIANGLE = TMST_PAD_TRIANGLE, B_CIRCLE = TMST_PAD_CIRCLE, B_CROSS = TMST_PAD_CROSS, B_SQUARE = TMST_PAD_SQUARE,
       B_ALL = 0xffff };

static int on;
int tmst_skins_on(void) { return on; }

/* ---- the grids (the Expanded's reading, src/tekken3_native_moves.c) ---- */
static unsigned mode(void) { return psx_mod_read_word(MODE); }
static int arcade_grid(void) {
    return psx_mod_read_word(SCREEN) == SELECT_SCREEN && psx_mod_read_word(0x8010ff4c) == 0x27bdffd0 &&
           psx_mod_read_half(PHASE) <= 1;
}
static int vs_grid_open(void) {
    unsigned s = psx_mod_read_word(VS_BLOCKS), s2 = psx_mod_read_word(VS_BLOCKS + VS_STRIDE), m = mode();
    if (psx_mod_read_word(SCREEN) != VS_SCREEN) return 0;
    if (m == TEKKEN_BALL) return s == 3 || s == 15 || s2 == 3 || s2 == 15;
    if (m == PRACTICE && (s == QUICK_CPU || s2 == QUICK_CPU)) return 1;
    if (m != 1 && m != TEAM_BATTLE) return s == 3 || s == 4 || s2 == 3 || s2 == 4;
    return m == 1 && (s == 3 || s == 4 || s == 12);
}
static int team_grid_open(void) {
    unsigned s = psx_mod_read_word(VS_BLOCKS);
    return psx_mod_read_word(SCREEN) == VS_SCREEN && mode() == TEAM_BATTLE && s >= 1 && s <= TEAM_FULL;
}
static int grid10_open(void) { return vs_grid_open() || team_grid_open(); }
static int picking_mode(void) { unsigned m = mode(); return m <= PRACTICE || m == TEKKEN_BALL || m == TEKKEN_FORCE; }
static int grid_screen(void) { return picking_mode() && (arcade_grid() || grid10_open()); }
static unsigned state(unsigned p) { return psx_mod_read_word(ARCADE_BLOCKS + p * ARCADE_STRIDE); }
static unsigned cursor_character(unsigned p) {
    if (!grid10_open()) return psx_mod_read_word(ARCADE_BLOCKS + p * ARCADE_STRIDE + 0x1c);
    uint32_t block = VS_BLOCKS + p * VS_STRIDE;
    unsigned x = psx_mod_read_word(block + 8), y = psx_mod_read_word(block + 12);
    return x < 7 && y < 4 && tekken3_ttt1_grid_character ? tekken3_ttt1_grid_character(y * 7 + x) : ABSENT;
}
static int confirmed(unsigned p) {
    if (vs_grid_open()) {
        unsigned s = psx_mod_read_word(VS_BLOCKS + p * VS_STRIDE);
        return s != VS_CHOOSING && s != QUICK_CPU;
    }
    if (team_grid_open()) return psx_mod_read_word(VS_BLOCKS + p * VS_STRIDE) != 2;
    return state(p) != CHOOSING && state(p) != CHOOSING_CPU;
}
static unsigned driven_by(unsigned pad) {
    if (vs_grid_open() && mode() == PRACTICE && psx_mod_read_word(VS_BLOCKS + (pad ^ 1) * VS_STRIDE) == QUICK_CPU) return pad ^ 1;
    return !grid10_open() && pad < 2 && confirmed(pad) && state(pad ^ 1) == CHOOSING_CPU ? pad ^ 1 : pad;
}
/* Where the slot's choosing stands: a press ends as soon as it moves (the
 * next member, the ball, the handicap), so a held key never picks twice. */
static unsigned progress(unsigned slot) {
    if (!grid10_open()) return state(slot);
    uint32_t b = VS_BLOCKS + slot * VS_STRIDE;
    return psx_mod_read_word(b) * 64 + psx_mod_read_word(b + 44);
}
/* Team Battle and Tekken Ball: Start keeps its own job (a random team, the ball). */
static int start_busy(void) { return team_grid_open() || mode() == TEKKEN_BALL; }
static int is_guest(unsigned id) { return id >= 23 && tekken3_guest_character && tekken3_guest_character(id) >= 0; }

/* ---- the panel ---- */
typedef struct {
    int open, index, count, pad, card;
    unsigned id;
    TmstSkinRow rows[TMST_SKIN_ROWS_MAX];
    int inject;                  /* polls left of the taken row's press */
    uint16_t press;
    unsigned progress;
} Panel;
static Panel panel[2];
static uint16_t previous[2] = {B_ALL, B_ALL}, hold[2];
/* The row each slot took for each fighter (kind + 1, 0 none), kept from the
 * pick to the fights, until the modes menu: a Team Battle's members, the
 * tournament's picks before each match. */
static struct { int kind, number, index; unsigned costume; int skin, variant, card;   /* int: no row or card cut (local 16) */
                int filled; } chosen[2][IDS];      /* filled: drawn for a Team Battle's place, no button pressed */
static unsigned frame;

static int same_files(unsigned id, int a, int b);
/* A native's skins (F5): the Expanded's outfit catalog, its entries with a
 * skin the OpenGL renderer loaded (tekken3_outfits_entry lists only those),
 * each with the key of the costume it is drawn over. */
static int extras_of(unsigned id, int *skins, uint16_t *buttons, int max) {
    int n = 0;
    if (id >= TMST_NATIVES) return 0;
    for (int i = 0; n < max; i++) {
        const Tekken3OutfitEntry *e = tekken3_outfits_entry((int)id, i);
        if (!e) break;
        if (e->skin < 0) continue;
        skins[n] = e->skin; buttons[n] = e->confirm; n++;
    }
    return n;
}
static unsigned button_costume(uint16_t b) { return b == B_CROSS ? 1u : b == B_START ? 2u : 0u; }
int tmst_skins_extras(unsigned id, int *skins, unsigned *costumes, int max) {
    uint16_t buttons[TMST_SKIN_EXTRAS_MAX];
    if (!on || max <= 0) return 0;
    int n = extras_of(id, skins, buttons, max < TMST_SKIN_EXTRAS_MAX ? max : TMST_SKIN_EXTRAS_MAX);
    for (int i = 0; costumes && i < n; i++) costumes[i] = button_costume(buttons[i]);
    return n;
}
/* ---- another add-on's cards in the Expanded's outfit gallery (the user's
 * request, 2026-12-13, docs/handoffs/handoff_jarkins_compat.md): Jarkins'
 * skin and guest packs list their cards in the gallery's catalog (extra,
 * skin -1). Each is an EXTRA row after the Expanded's skins, a native's and a
 * guest's alike, taken through the gallery itself (take_card below), so the
 * add-on sees the card chosen as it does from L1 and dresses the fighter in
 * its own way: its model, its paint. Only a card whose pack is switched on is
 * listed (the launcher's mods/state.toml, as Jarkins reads it), and a guest's
 * costume that only a pack brings (not in the TTT1 import) is no TTT row: it
 * is that pack's card. Read once, from the files Jarkins stages: nothing of
 * its code is called but the model a CPU side's pack names (model_hook, local 16). ---- */
enum { CARDS_MAX = 256 };      /* local 16: was 64, Jarkins 0.4.0 stages 39 */
typedef struct {
    int character, costume, model;   /* costume 1..3 (a guest's pack), the pack's model key (a native's: skin.txt) */
    char name[40], key[24], folder[96];
    int enabled;
} AddonCard;
static AddonCard addon_card[CARDS_MAX];
static int addon_cards = -1;
/* A package the launcher has switched off: a [[feature]] of it saved with enabled = false.
 * One it never saved keeps its manifest's default (Jarkins' skin packs: on), and no
 * file at all means nothing is off. */
static int state_switched_off(const char *id) {
    char path[4300], line[512], package[160] = "";
    snprintf(path, sizeof path, "%smods/state.toml", tmst_files_game_dir());
    FILE *f = fopen(path, "rb");
    int off = 0, feature = 0;
    while (f && !off && fgets(line, sizeof line, f)) {
        if (!strncmp(line, "[[", 2)) { feature = !strncmp(line, "[[feature]]", 11); package[0] = 0; continue; }
        if (!feature) continue;
        if (!strncmp(line, "package_id", 10)) {        /* its quoted id, whole: no prefix of another (local 16) */
            const char *a = strchr(line, '"'), *b = a ? strchr(a + 1, '"') : NULL;
            package[0] = 0;
            if (b) snprintf(package, sizeof package, "%.*s", (int)(b - a - 1), a + 1);
        } else if (!strcmp(package, id) && strstr(line, "enabled") && strstr(line, "false")) off = 1;
    }
    if (f) fclose(f);
    return off;
}
static void trim_line(char *s) {
    size_t n = strlen(s);
    while (n && (s[n - 1] == '\r' || s[n - 1] == '\n' || s[n - 1] == ' ')) s[--n] = 0;
}
static void cards_load(void) {
    if (addon_cards >= 0) return;
    addon_cards = 0;
    const char *base = tmst_files_game_dir();
    char path[4300], line[512];
    int full = 0;
    /* A guest's packs: mods/jarkins-data/guest-cards.txt, "ID|Key|CARD|costume|folder"; a pack is on
     * unless the launcher saved jarkins.guest.<folder> switched off (it lists a package switched off
     * too, with its feature's enabled = false: the user's report, 2026-12-13). */
    snprintf(path, sizeof path, "%smods/jarkins-data/guest-cards.txt", base);
    FILE *f = fopen(path, "rb");
    while (f && fgets(line, sizeof line, f)) {
        trim_line(line);
        if (!line[0] || line[0] == '#') continue;
        if (addon_cards >= CARDS_MAX) { full = 1; break; }
        AddonCard *c = &addon_card[addon_cards];
        memset(c, 0, sizeof *c);
        if (sscanf(line, "%d|%23[^|]|%39[^|]|%d|%95s", &c->character, c->key, c->name, &c->costume,
                   c->folder) != 5) continue;
        char id[160];
        snprintf(id, sizeof id, "jarkins.guest.%s", c->folder);
        c->enabled = !state_switched_off(id);
        c->model = -1;
        addon_cards++;
    }
    if (f) fclose(f);
    /* A native's packs: mods/skins/<package>/skin.txt ("card", "character", "model"), on unless the
     * launcher saved <package> switched off (its default is on: Jarkins activates it then). A folder
     * that cannot be listed (the APK's) lists none: its cards then count as on. */
    snprintf(path, sizeof path, "%smods/skins", base);
    DIR *d = opendir(path);
    struct dirent *e;
    while (d && (e = readdir(d))) {
        if (e->d_name[0] == '.') continue;
        char file[4500];
        snprintf(file, sizeof file, "%s/%s/skin.txt", path, e->d_name);
        if (!(f = fopen(file, "rb"))) continue;
        if (addon_cards >= CARDS_MAX) { fclose(f); full = 1; break; }
        AddonCard *c = &addon_card[addon_cards];
        memset(c, 0, sizeof *c);
        c->character = -1; c->model = -1;
        while (fgets(line, sizeof line, f)) {
            trim_line(line);
            if (!strncmp(line, "card ", 5)) snprintf(c->name, sizeof c->name, "%s", line + 5);
            else if (sscanf(line, " character %d", &c->character) == 1) {}
            else if (sscanf(line, " model %d", &c->model) == 1) {}
        }
        fclose(f);
        if (!c->name[0] || c->character < 0) continue;
        snprintf(c->folder, sizeof c->folder, "%s", e->d_name);
        c->enabled = !state_switched_off(c->folder);
        addon_cards++;
    }
    if (d) closedir(d);
    if (full) tmst_log("skins: more than %d add-on cards; the rest are left out", CARDS_MAX);
    for (int i = 0; i < addon_cards; i++)
        tmst_log("skins: an add-on's card \"%s\" (fighter %d, %s%s)", addon_card[i].name, addon_card[i].character,
                 addon_card[i].folder, addon_card[i].enabled ? "" : ", switched off");
}
static const AddonCard *card_info(unsigned id, const char *name) {
    cards_load();
    for (int i = 0; name && i < addon_cards; i++)
        if (addon_card[i].character == (int)id && !strcmp(addon_card[i].name, name)) return &addon_card[i];
    return NULL;
}
/* A guest's card drawn, not picked (issue #44): Jarkins puts a guest's pack in place on the
 * selectors only, so the pack's files are handed over here, for a costume of the card's own
 * (CARD_COSTUME + its place in addon_card; its own are 0..2, a LEGACY's 5..7): the Expanded
 * asks <Name>-TTT1-arcade-P<costume + 1>.<ext> (src/tekken3_ttt1_mod.c read_model). */
enum { CARD_COSTUME = 16 };
#ifdef TMST_HAS_STAGE_ENGINE
FILE *__tmst_chain_fopen(const char *path, const char *mode);   /* src/tekken2/tmst_tekken2_stages.c */
static FILE *card_file(const AddonCard *c, const char *name, int len, const char *ext) {
    char path[4500];
    if (snprintf(path, sizeof path, "%smods/jarkins-guests/%s/data/%.*s-TTT1-arcade-P%d.%s", tmst_files_game_dir(), c->folder,
                 len, name, c->costume, ext) >= (int)sizeof path) return NULL;
    return __tmst_chain_fopen(path, "rb");
}
#endif
FILE *tmst_skins_card_fopen(const char *path, const char *mode) {
#ifdef TMST_HAS_STAGE_ENGINE
    static const char mark[] = "-TTT1-arcade-P";
    const char *at = path && mode && mode[0] == 'r' ? strstr(path, mark) : NULL;
    if (!at) return NULL;
    char *end;
    long i = strtol(at + sizeof mark - 1, &end, 10) - 1 - CARD_COSTUME;
    if (i < 0 || i >= addon_cards || *end != '.' || !end[1] || addon_card[i].character < TMST_NATIVES) return NULL;
    const char *name = at;
    while (name > path && name[-1] != '/' && name[-1] != '\\') name--;
    FILE *f = card_file(&addon_card[i], name, (int)(at - name), end + 1);
    if (!strcmp(end + 1, "tim")) tmst_log("skins: the card \"%s\" (%s) %s", addon_card[i].name, addon_card[i].folder,
                                          f ? "hands over its files" : "has no files");
    return f;
#else
    (void)path; (void)mode;
    return NULL;
#endif
}
/* The button the gallery hands the game for a card (tekken3_outfits.c card_button,
 * game_button): a native's Start or R3 card confirms with kick, a guest's R3 with Start. */
static uint16_t card_press(unsigned id, uint16_t confirm) {
    if (confirm == B_START || confirm == 0x0004) return id < 23 ? B_CROSS : B_START;
    return confirm;
}
/* The fighter's cards, those of a pack switched on (one this add-on cannot tell, on). */
static int cards_of(unsigned id, int *cards, uint16_t *buttons, int max) {
    int n = 0;
#if TMST_HAS_OUTFIT_EXTRA
    for (int i = 0; n < max; i++) {
        const Tekken3OutfitEntry *e = tekken3_outfits_entry((int)id, i);
        if (!e) break;
        if (!e->extra || e->skin >= 0) continue;
        const AddonCard *c = card_info(id, e->name);
        if (c && !c->enabled) continue;
        cards[n] = i; buttons[n] = card_press(id, e->confirm); n++;
    }
#else
    /* no mod's cards in the stock Expanded: its entries have no "extra" (local #6) */
    (void)id; (void)cards; (void)buttons; (void)max;
#endif
    return n;
}
/* A guest's costume c (1..3) whose files only a pack brings: a card names it, the TTT1 import
 * has no copy of it (Jarkins keeps the import's copies in mods/jarkins-stock), and the files in
 * mods/ttt1 are one of its packs'. The copies alone do not tell: a build without
 * workspace/ttt1-import leaves that folder empty (local #9: Kazuya's and Devil's P2 rows gone). */
static int pack_costume(unsigned id, unsigned c) {
    cards_load();
    for (int i = 0; i < addon_cards; i++) {
        const AddonCard *k = &addon_card[i];
        if (k->character != (int)id || k->costume != (int)c || !k->key[0]) continue;
        char path[4300];
        snprintf(path, sizeof path, "%smods/jarkins-stock/%s-TTT1-arcade-P%u.3dm", tmst_files_game_dir(), k->key, c);
        if (tmst_files_exist(path)) return 0;
        if (tmst_skin_pack_installed(tmst_files_game_dir(), k->key, c, k->folder)) return 1;
    }
    return 0;
}
static void add_cards(unsigned id, TmstSkinFacts *f) {
    int cards[TMST_SKIN_EXTRAS_MAX]; uint16_t buttons[TMST_SKIN_EXTRAS_MAX];
    for (int k = 0; k < f->extras; k++) f->extra_card[k] = -1;
    int n = cards_of(id, cards, buttons, TMST_SKIN_EXTRAS_MAX - f->extras);
    for (int k = 0; k < n; k++) {
        f->extra_skin[f->extras] = -1; f->extra_card[f->extras] = cards[k]; f->extra_button[f->extras] = buttons[k];
        f->extras++;
    }
}

static void facts(unsigned id, TmstSkinFacts *f) {
    memset(f, 0, sizeof *f);
    f->id = id;
    f->guest = is_guest(id);
    f->dr = f->guest && tekken3_dr_character && tekken3_dr_character(id) >= 0;
    f->start_busy = start_busy();
    if (f->guest) {
        f->guest_files = tekken3_guest_costume_files ? tekken3_guest_costume_files(id) : 1u;
        for (unsigned c = 2; c <= 3; c++) if (pack_costume(id, c)) f->guest_files &= ~(1u << (c - 1));
        f->legacies = tmst_legacy_count(id);
        for (int k = 0; k < f->legacies && k < TMST_SKIN_LEGACY_MAX; k++) f->legacy_variant[k] = tmst_legacy_variant(id, k + 1);
        add_cards(id, f);
        return;
    }
    f->third_unlocked = id < 32 && (psx_mod_read_word(THIRD_COSTUMES) >> id & 1);
    f->rp_model = tekken3_ttt1_native_rp_model ? tekken3_ttt1_native_rp_model(id) : 0;
    for (unsigned v = 0; v < 5 && tekken3_ttt1_native_variant_file; v++)
        if (tekken3_ttt1_native_variant_file(id, v)) f->variants |= 1u << v;
    /* L5: the cabinet's random cell's model (Xiaoyu's P8, her green one), no button's. */
    if (tekken3_ttt1_native_variant_file && tekken3_ttt1_native_variant_file(id, TMST_RANDOM_CELL))
        f->variants |= 1u << TMST_RANDOM_CELL;
    f->extras = extras_of(id, f->extra_skin, f->extra_button, TMST_SKIN_EXTRAS_MAX);
    add_cards(id, f);
    f->legacies = tmst_legacy_count(id);          /* the Legacy Costume Pack's (0 without it) */
    for (int k = 0; k < f->legacies && k < TMST_SKIN_LEGACY_MAX; k++) f->legacy_variant[k] = tmst_legacy_variant(id, k + 1);
    for (int v = 1; v < 5; v++)
        for (int u = 0; u < v && !f->same[v]; u++)
            if ((f->variants >> v & 1) && (f->variants >> u & 1) && same_files(id, u, v)) f->same[v] = (unsigned char)(u + 1);
}

static int open_panel(unsigned slot, unsigned pad, unsigned id) {
    if (id >= IDS) return 0;
    TmstSkinFacts f;
    facts(id, &f);
    Panel *q = &panel[slot];
    q->count = tmst_skin_rows(&f, q->rows, TMST_SKIN_ROWS_MAX);
    if (q->count <= 0) return 0;
    q->open = 1; q->id = id; q->pad = (int)pad; q->card = 0; q->inject = 0;
    /* Where this slot's last pick of the fighter stood. */
    q->index = chosen[slot][id].kind && chosen[slot][id].index < q->count ? chosen[slot][id].index : 0;
    tmst_log("skins: P%u opens the panel for fighter %u (%d rows)", slot + 1, id, q->count);
    return 1;
}
/* An add-on's card, taken the way the gallery takes it from L1: opened for the slot,
 * turned to the card, accepted. The gallery then holds the card for the fight
 * (tekken3_outfits_card_chosen, the add-on's cue) and hands the game the card's button
 * itself for a few polls (its pending press), so the panel presses nothing. 0 when the
 * gallery cannot (a fighter it does not list). */
extern int __real_tekken3_outfits_open(int player);
extern Tekken3OutfitView __real_tekken3_outfits_view(int p);
static int gallery_take(unsigned slot, unsigned id, int card) {
    if (!__real_tekken3_outfits_open((int)slot)) {
        Tekken3OutfitView v = __real_tekken3_outfits_view((int)slot);
        tmst_log("skins: P%u's gallery did not open for card %d (fighter %u; it holds %d, locked %d, %d cards)", slot + 1, card,
                 id, v.character, v.locked, v.count);
        return 0;
    }
    Tekken3OutfitView v = __real_tekken3_outfits_view((int)slot);
    for (int i = 0; i < v.count && v.index != card; i++) {   /* v.count: every card reached (local 16) */
        if (!tekken3_outfits_cycle((int)slot, 1)) break;
        v = __real_tekken3_outfits_view((int)slot);
    }
    if (v.character != (int)id || v.index != card) {
        tekken3_outfits_close(0);
        tmst_log("skins: P%u's gallery holds fighter %d card %d, not fighter %u card %d", slot + 1, v.character, v.index, id, card);
        return 0;
    }
    tekken3_outfits_close(1);
    tmst_log("skins: P%u takes the card \"%s\" through the gallery", slot + 1, v.name ? v.name : "");
    return 1;
}
/* The VS grid (local #10): the Expanded runs its gallery on the Arcade grid only, so on
 * screen 10 it lists nobody and no card could be taken, by either side. It is run there for
 * the one call that takes the cards, then closed as the Expanded has it: a card stays chosen
 * until the gallery next opens. Opening it lets go of both sides' cards: both are taken again. */
static struct { int id, card; } held[2] = {{-1, -1}, {-1, -1}};
static int grid10_picks;               /* the fight's cards are held here: the VS grid's picks, a drawn one (issue #44) */
/* Natives a card was held for: the add-on then goes on handing over its pack's model for the
 * fighter, a plain costume picked later too (model_hook gives that its own). */
static unsigned char was_carded[TMST_NATIVES];
static void hold_cards(void) {
    tekken3_outfits_update(0, -1, -1);
    tekken3_outfits_update(1, held[0].id, held[1].id);
    for (unsigned s = 0; s < 2; s++) {
        if (held[s].card < 0) continue;
        tekken3_outfits_connect((int)s, 1);       /* VS Mode+'s player 2: no pad of its own */
        if (!gallery_take(s, (unsigned)held[s].id, held[s].card)) held[s].id = held[s].card = -1;
        else if (held[s].id < TMST_NATIVES) was_carded[held[s].id] = 1;
    }
    tekken3_outfits_update(0, -1, -1);
}
static int hold_card(unsigned slot, int id, int card) {
    if (card < 0) id = card = -1;
    if (held[slot].id == id && held[slot].card == card) return 1;
    held[slot].id = id; held[slot].card = card;
    hold_cards();
    return held[slot].card == card;
}
/* 1: the gallery presses the card's button; 2: taken, the panel presses it (the VS grid;
 * Practice's dummy, chosen with the other slot's pad); 0: not taken. */
static int take_card(unsigned slot, unsigned pad, unsigned id, int card) {
    if (card < 0) return 0;
    if (psx_mod_read_word(SCREEN) == VS_SCREEN) return hold_card(slot, (int)id, card) ? 2 : 0;
    if (slot == pad) return gallery_take(slot, id, card);
    tekken3_outfits_connect((int)slot, 1);
    return gallery_take(slot, id, card) ? 2 : 0;
}
/* A card drawn, not picked (issue #44): the costume it is worn over (a guest's pack names it)
 * and the TTT1 model its paint describes (skin.txt's model, else RP, the Expanded's
 * start_model), a guest's costume of the card's own (CARD_COSTUME), -1 none. */
static void card_dress(unsigned id, int card, unsigned *costume, int *variant) {
    const Tekken3OutfitEntry *e = tekken3_outfits_entry((int)id, card);
    const AddonCard *c = e ? card_info(id, e->name) : NULL;
    *variant = -1;
    if (id >= TMST_NATIVES) {
        if (!c || c->costume < 1 || c->costume > 3) return;
        *costume = (unsigned)c->costume - 1;
#ifdef TMST_HAS_STAGE_ENGINE
        *variant = CARD_COSTUME + (int)(c - addon_card);
#endif
        return;
    }
    int v = c && c->model >= 0 ? c->model : 2;
    if (v < 5 && tekken3_ttt1_native_variant_file && tekken3_ttt1_native_variant_file(id, (unsigned)v)) *variant = v;
}
static void close_panels(void) {
    for (int s = 0; s < 2; s++) { panel[s].open = 0; panel[s].inject = 0; panel[s].card = 0; }
}
static void take(unsigned slot, unsigned pad) {
    Panel *q = &panel[slot];
    const TmstSkinRow *r = &q->rows[q->index];
    char label[16];
    tmst_skin_row_label(r, label, sizeof label);
    chosen[slot][q->id].kind = (int)(r->kind + 1);
    chosen[slot][q->id].number = (int)r->number;
    chosen[slot][q->id].index = (int)q->index;
    chosen[slot][q->id].skin = (int)(r->kind == TMST_ROW_EXTRA ? r->skin : -1);
    chosen[slot][q->id].variant = (int)r->variant;
    chosen[slot][q->id].costume = (unsigned)r->costume;
    chosen[slot][q->id].card = -1;
    chosen[slot][q->id].filled = 0;
    q->open = 0;
    q->press = r->button; q->inject = INJECT_POLLS; q->pad = (int)pad; q->progress = progress(slot);
    if (r->kind == TMST_ROW_EXTRA && r->card >= 0) {
        int taken = take_card(slot, pad, q->id, r->card);
        if (taken) chosen[slot][q->id].card = (int)r->card;
        /* The gallery presses its own button: none of ours (inject 0, the first poll nothing). */
        if (taken == 1) { q->press = 0; q->inject = 1; }
        if (!taken) tmst_log("skins: P%u's %s is the plain costume this time (no card taken)", slot + 1, label);
    } else if (psx_mod_read_word(SCREEN) == VS_SCREEN) (void)hold_card(slot, -1, -1);
    /* The Expanded's MOVESET card opens on the press (a native with other moves). */
    q->card = q->id < TMST_NATIVES && tekken3_native_moves_available && tekken3_native_moves_available(q->id);
    hold[pad] = B_ALL;
    tmst_log("skins: P%u takes %s (fighter %u, button %04X, costume %u, model %d)", slot + 1, label, q->id,
             r->button, r->costume, r->variant);
}

static uint16_t input(int player, uint16_t buttons) {
    if (!on || player < 0 || player > 1) return buttons;
    unsigned p = (unsigned)player;
    uint16_t pressed = (uint16_t)~buttons, edges = previous[p] & pressed;
    previous[p] = buttons;
    hold[p] &= pressed;                           /* held keys stay away until let go */
    unsigned screen = psx_mod_read_word(SCREEN);
    int tourney = tmst_tournament_grid_state();
    static int trace = -1;                        /* TMST_SKINS_TRACE=1: every press on the log (tests) */
    if (trace < 0) { const char *e = getenv("TMST_SKINS_TRACE"); trace = e && *e == '1'; }
    if (trace && edges)
        tmst_log("skins trace: pad %u edges %04X, grid %d tourney %d slot %u confirmed %d cursor %u open %d inject %d card %d hold %04X",
                 p, edges, grid_screen(), tourney, driven_by(p), confirmed(driven_by(p)), cursor_character(driven_by(p)),
                 panel[driven_by(p)].open, panel[driven_by(p)].inject, panel[driven_by(p)].card, hold[p]);
    if (!grid_screen() || tourney == 0 || tmst_jukebox_screen()) {
        close_panels();
        /* No gallery on the selectors' screens either (the clock, the team size prompt). */
        if (screen == SELECT_SCREEN || screen == VS_SCREEN) buttons |= B_L1;
        return (uint16_t)(buttons | hold[p]);
    }
    unsigned slot = driven_by(p);
    Panel *q = &panel[slot];
    if (q->inject > 0 && q->pad == (int)p) {      /* the taken row's press, as the player's */
        if (confirmed(slot) || progress(slot) != q->progress) q->inject = 0;
        else { q->inject--; return (uint16_t)~q->press; }
    }
    if (q->open) {
        if (q->pad != (int)p) return B_ALL;
        if (confirmed(slot) || cursor_character(slot) != q->id) {   /* the clock took it, the cursor moved */
            q->open = 0; hold[p] = B_ALL;
            return B_ALL;
        }
        int n = q->count;
        if (edges & (B_LEFT | B_UP)) q->index = (q->index + n - 1) % n;
        else if (edges & (B_RIGHT | B_DOWN)) q->index = (q->index + 1) % n;
        if (edges & B_CROSS) {
            take(slot, p);
            q->inject--;
            return (uint16_t)~q->press;          /* the first poll of the press (none: a card, the gallery's) */
        }
        if (edges & B_CIRCLE) {
            q->open = 0; hold[p] = B_ALL;
            tmst_log("skins: P%u back to the grid", slot + 1);
        }
        return B_ALL;
    }
    buttons |= hold[p];
    pressed = (uint16_t)~buttons;
    edges &= pressed;
    if (q->card) {                                /* the Expanded's MOVESET card: its keys are its own */
        if (confirmed(slot) || (edges & (B_CROSS | B_START | B_CIRCLE | B_SELECT))) q->card = 0;
        return (uint16_t)(buttons | B_L1);
    }
    if ((tekken3_stage_select_open && tekken3_stage_select_open()) || confirmed(slot)) return (uint16_t)(buttons | B_L1);
    /* Cross, square, triangle and circle open the panel (the user's request, 2026-12-13: not
     * Start); none of them picks on the grid itself. Start with Select held leaves the mode:
     * the game's. */
    uint16_t refused = B_SQUARE | B_TRIANGLE | B_CIRCLE | B_R1 | B_L1;
    if (!start_busy() && (buttons & B_SELECT)) refused |= B_START;
    if (edges & (B_CROSS | B_SQUARE | B_TRIANGLE | B_CIRCLE)) {
        unsigned id = cursor_character(slot);
        /* A tournament's greyed fighter is no pick: the panel stays shut, cross too. */
        if (tourney > 0 && !tmst_tournament_allowed(id)) return (uint16_t)(buttons | refused | B_CROSS);
        if (open_panel(slot, p, id)) { hold[p] = B_ALL; return B_ALL; }
    }
    return (uint16_t)(buttons | refused);
}

int tmst_skins_choice(unsigned slot, unsigned id, int *cat, int *number) {
    if (!on || slot > 1 || id >= IDS || !chosen[slot][id].kind) return 0;
    if (cat) *cat = chosen[slot][id].kind - 1;
    if (number) *number = chosen[slot][id].number;
    return 1;
}

/* The core's model hook: a T3 row keeps the PS1 model (a TTT1 variant -1)
 * for the human slot that took it, whatever key picked it. */
/* VS too: a player picks both sides there (a second player, or VS Mode+'s player 1 for the
 * CPU, whose human flag VS Mode+ zeroes in the fight; the user's report, 2026-12-01). */
/* A side that was human when its fight loaded stays the player's in that fight (issue #48): the
 * Continue's countdown hands the loser's side to the CPU with the fight still on screen and sets
 * the fighter up again, which undressed it (the Expanded's own draws had the same: its B190,
 * src/tekken3_native_moves.c note_fight_human). Dropped on any other screen. */
static unsigned char fight_human[2];
static void note_fight_human(void) {
    unsigned screen = psx_mod_read_word(SCREEN);
    for (unsigned s = 0; s < 2; s++)
        if (screen == LOADING) fight_human[s] = psx_mod_read_half(HUMANS + s * 2) != 0;
        else if (screen != FIGHT) fight_human[s] = 0;
}
static int human(unsigned slot) {
    note_fight_human();
    return psx_mod_read_half(HUMANS + slot * 2) != 0 || fight_human[slot] || mode() == PRACTICE || mode() == 1;
}
/* ---- the CPU's outfit outside Tournament Mode (the user's request,
 * 2026-11-29): in Arcade, Time Attack, Survival and Tekken Ball (a Team
 * Battle's CPU team draws its own, fill_draw: issue #43), against one
 * human, the CPU wears the human's number: P1 for a P1
 * (T3 P1, TTT P1 and TTT P3: the punch costume's), P2 for a P2 (T3 P2,
 * TTT P2, TTT P4), P3 for a P3 (its third once unlocked, else P1), for an
 * EXTRA P1 or one of the CPU's skins at random (a fight's draw), on its PS1
 * model (F5). GAME OPTION's
 * CPU COSTUME says which model: TEKKEN TAG TOURNAMENT the CPU's TTT model of
 * that number (LP, LK, Start; without its file the Expanded's choice),
 * TEKKEN 3 the Expanded's (the costume's model). Written on each fight's
 * loading screen (0x800ADD98 + 2 * player, where the loading screen and the
 * actor read it). Tournament Mode dresses its own opponents. */
static struct { int valid; unsigned slot, id, costume; int variant, skin, ps1, card; } cpu_dress = {.card = -1};
static unsigned fight_draw;            /* drawn at each fight's loading screen: the CPU's EXTRA */
/* A Continue is the same fight again: the CPU keeps the costume it wore (issue #48), whatever the
 * player takes on the way back. Seen as the Expanded sees it (src/tekken3_native_moves.c
 * tekken3_native_moves_tick): a human side handed to the CPU in the fight, then the loading
 * screen, straight or through screen 1 and the selector; any other screen ends the match. */
static int continuing, cpu_kept;
/* Xiaoyu's and Jin's costume, settled at the fight's set-up (issue #49, school_set_up below). */
enum { XIAOYU_ID = 7, JIN_ID = 9 };
static int school_fighter(unsigned id) { return id == XIAOYU_ID || id == JIN_ID; }
static int set_up_drawn;               /* the set-up made the fight's draw: its loading screen keeps it */
static struct { int valid; unsigned slot, id, costume; int variant, ps1; } due;   /* the next fight's CPU */
static unsigned last_screen;
static void continue_tick(unsigned screen) {
    static int was_human[2];
    if (screen != FIGHT && screen != LOADING && screen != SELECT_SCREEN && screen != 1)
        continuing = cpu_kept = was_human[0] = was_human[1] = 0;
    if (screen != FIGHT) return;
    cpu_kept = 0;
    for (unsigned s = 0; s < 2; s++) {
        int now = psx_mod_read_half(HUMANS + s * 2) != 0;
        if (was_human[s] && !now) continuing = 1;
        was_human[s] = now;
    }
}
static unsigned match_draw;            /* drawn on the VS grid: a Team Battle's CPU members (RANDOM) */
/* CPU COSTUME (src/tekken3_native_moves.c cpu_costume_setting): its row
 * once GAME OPTION has added it, before that the Expanded's file beside the
 * memory card (ttt1-cpu-costume.txt: "tekken3", else TEKKEN TAG TOURNAMENT,
 * the default), TEKKEN3_CPU_COSTUME over both. Without TTT1 models there is
 * no row and no TTT model to draw. */
/* A file beside the memory card (where the Expanded keeps ttt1-cpu-costume.txt); 0 none. */
static int beside_card(const char *name, char *path, size_t size) {
    const char *card = NULL;
    if (memcard_debug_info(0, &card, NULL, NULL, NULL) || !card || !*card) return 0;
    const char *slash = strrchr(card, '/'), *back = strrchr(card, '\\');
    if (back && (!slash || back > slash)) slash = back;
    snprintf(path, size, "%.*s/%s", slash ? (int)(slash - card) : 1, slash ? card : ".", name);
    return 1;
}
static int cpu_costume_ttt(void) {
    const char *e = getenv("TEKKEN3_CPU_COSTUME");
    if (e && *e) return strcmp(e, "tekken3") != 0;
    static int row = -1;
    if (row < 0) row = tmst_game_options_find("CPU COSTUME");
    if (row >= 0) return tmst_game_options_value(row) != 0;          /* TEKKEN TAG TOURNAMENT, RANDOM */
    char path[4200], word[32] = "";
    if (!beside_card("ttt1-cpu-costume.txt", path, sizeof path)) return 1;
    FILE *f = fopen(path, "rb");
    if (f) { if (fscanf(f, "%31s", word) != 1) word[0] = 0; fclose(f); }
    return strcmp(word, "tekken3") != 0;
}

/* ---- CPU COSTUME's RANDOM (the user's request, 2026-12-13): the Skin Selector on, the
 * Expanded's CPU COSTUME row (src/tekken3_native_moves.c costume_options_row: TEKKEN 3,
 * TEKKEN TAG TOURNAMENT) gets a third value, RANDOM: the CPU draws its costume among all of
 * its fighter's rows (cpu_apply). The Expanded reads RANDOM as TEKKEN TAG TOURNAMENT (its
 * own draws, under ours) and keeps that in its file; RANDOM is kept in our own,
 * tmst-cpu-costume.txt beside the memory card ("random", else "off"). Off, the row is the
 * Expanded's. ---- */
enum { CPU_RANDOM = 2 };
static int random_row = -1, random_saved = -1;
static int random_file(void) {
    char path[4200], word[32] = "";
    if (!beside_card("tmst-cpu-costume.txt", path, sizeof path)) return 0;
    FILE *f = fopen(path, "rb");
    if (f) { if (fscanf(f, "%31s", word) != 1) word[0] = 0; fclose(f); }
    return !strcmp(word, "random");
}
int tmst_skins_options_add(const char *name, const char *const *labels, unsigned count, unsigned value,
                           unsigned default_value, unsigned modes) {
    if (!on || !name || strcmp(name, "CPU COSTUME") || count != 2 || !labels) return -2;
    const char *three[3] = {labels[0], labels[1], "RANDOM"};
    random_saved = random_file();
    random_row = tmst_game_options_add(name, three, 3, random_saved ? (unsigned)CPU_RANDOM : value, default_value, modes);
    if (random_row >= 0) tmst_log("skins: CPU COSTUME has RANDOM (%s)", random_saved ? "set" : "not set");
    return random_row;
}
int tmst_skins_options_value(int row, int v) { return row >= 0 && row == random_row && v == CPU_RANDOM ? 1 : v; }
int tmst_skins_cpu_random(void) {
    if (!on || getenv("TEKKEN3_CPU_COSTUME")) return 0;
    if (random_row >= 0) return tmst_game_options_value(random_row) == CPU_RANDOM;
    /* Local #11: the Expanded adds the row once the options screen opens; until then the choice
     * kept in our file counts (read once), or a saved RANDOM did nothing after a restart. */
    if (random_saved < 0) {
        random_saved = random_file();
        if (random_saved) tmst_log("skins: CPU COSTUME is RANDOM (kept from the last time)");
    }
    return random_saved;
}
/* Kept as the player leaves it (each frame on the options screen: a change written once). */
static void random_keep(void) {
    if (random_row < 0) return;
    int now = tmst_game_options_value(random_row) == CPU_RANDOM;
    if (now == random_saved) return;
    random_saved = now;
    char path[4200];
    FILE *f = beside_card("tmst-cpu-costume.txt", path, sizeof path) ? fopen(path, "wb") : NULL;
    if (f) { fprintf(f, "%s\n", now ? "random" : "off"); fclose(f); }
    tmst_log("skins: CPU COSTUME %s RANDOM (%s)", now ? "set to" : "no longer", f ? path : "not kept: no memory card path");
}
static unsigned row_costume(int cat, int number) {
    if (cat == TMST_ROW_TTT) return number == 5 ? 2 : number == 2 || number == 4 ? 1 : 0;
    if (cat == TMST_ROW_T3 && number >= 1 && number <= 3) return (unsigned)number - 1;
    return 0;
}
/* CPU COSTUME = RANDOM: fighter id's costume drawn among all of its rows (its panel's: T3,
 * TTT, LEGACY, EXTRA; with `cards` another add-on's cards too, issue #44), each the same
 * chance, for `draw`. *card: the card drawn, -1 none. *ps1: the PS1 model (a T3 row without a TTT1 model of its own, an EXTRA's skin). Worked out
 * once a fighter and draw (the rows read files). 1 drawn, 0 none (the Skin Selector off). */
static int random_costume(unsigned id, unsigned draw, int cards, unsigned *costume, int *variant, int *skin, int *ps1, int *card) {
    static unsigned last_id = 0xffffffffu, last_draw;
    static int found, last_variant, last_skin, last_ps1, last_card, last_cards;
    static unsigned last_costume;
    static char label[16];
    if (!on || id >= IDS) return 0;
    if (id != last_id || draw != last_draw || cards != last_cards) {
        TmstSkinFacts f;
        TmstSkinRow rows[TMST_SKIN_ROWS_MAX];
        facts(id, &f);
        f.start_busy = 0;                                      /* the rows' keys do not matter here */
        int n = tmst_skin_rows(&f, rows, TMST_SKIN_ROWS_MAX), i = tmst_skin_random_row(rows, n, cards, draw);
        last_id = id; last_draw = draw; last_cards = cards; found = i >= 0;
        if (found) {
            const TmstSkinRow *r = &rows[i];
            last_costume = r->costume; last_variant = r->variant;
            last_skin = r->kind == TMST_ROW_EXTRA ? r->skin : -1;
            last_card = r->kind == TMST_ROW_EXTRA ? r->card : -1;
            last_ps1 = last_card < 0 && !f.guest && r->kind != TMST_ROW_LEGACY && (r->kind == TMST_ROW_EXTRA || r->variant < 0);
            if (last_card >= 0) card_dress(id, last_card, &last_costume, &last_variant);
            if (f.guest) last_card = -1;                       /* its files are handed over: no card to take */
            tmst_skin_row_label(r, label, sizeof label);
            tmst_log("skins: RANDOM draws %s for fighter %u (row %d of %d: costume %u, model %d, skin %d, card %d)", label, id, i + 1, n,
                     last_costume, last_variant, last_skin, last_card);
        }
    }
    if (!found) return 0;
    *costume = last_costume; *variant = last_variant; *skin = last_skin; *ps1 = last_ps1; *card = last_card;
    return 1;
}
/* The Free Tournament's (it dresses its opponent itself): no add-on's cards. */
int tmst_skins_random_costume(unsigned id, unsigned draw, unsigned *costume, int *variant, int *skin, int *ps1) {
    int card;
    return random_costume(id, draw, 0, costume, variant, skin, ps1, &card);
}
static struct { unsigned id, draw; } refused = {0xffffffffu, 0};   /* a CPU's card the gallery would not take: not asked again */
static unsigned random_draw_now;
static void cpu_apply(void) {
    unsigned m = mode();
    if (cpu_kept) {
        unsigned s = cpu_dress.slot, id = psx_mod_read_half(FIGHTERS + s * 2);
        /* Not a card when the player now has the same native: the add-on holds one pack a native. */
        if (cpu_dress.valid && id == cpu_dress.id && !psx_mod_read_half(HUMANS + s * 2) &&
            !(cpu_dress.card >= 0 && id < TMST_NATIVES && psx_mod_read_half(FIGHTERS + (s ^ 1) * 2) == id)) {
            if (cpu_dress.card >= 0) grid10_picks = 1;         /* let go on the selector: taken again (cards_tick) */
            if (psx_mod_read_half(COSTUMES + s * 2) != cpu_dress.costume) psx_mod_write_half(COSTUMES + s * 2, (uint16_t)cpu_dress.costume);
            return;
        }
        cpu_kept = 0;
    }
    cpu_dress.valid = 0; cpu_dress.card = -1;
    if (tmst_tournament_grid_state() != -1 || (m != 0 && m != TEAM_BATTLE && m != 3 && m != 4 && m != TEKKEN_BALL)) return;
    int h0 = psx_mod_read_half(HUMANS) != 0, h1 = psx_mod_read_half(HUMANS + 2) != 0;
    if (h0 + h1 != 1) return;
    unsigned human = h0 ? 0 : 1, cpu = human ^ 1;
    unsigned hid = psx_mod_read_half(FIGHTERS + human * 2), cid = psx_mod_read_half(FIGHTERS + cpu * 2);
    if (tmst_skins_cpu_random()) {
        /* RANDOM: a fight's draw; a Team Battle member's for the match. Not the player's row. */
        unsigned costume; int variant, skin, ps1, card;
        unsigned draw = (m == TEAM_BATTLE ? match_draw : fight_draw) ^ cid * 40503u;
        /* No card for the player's own native: the add-on holds one pack a native, and would put
         * its model on the player's too. */
        if (cid >= IDS || !random_costume(cid, draw, cid != hid || cid >= TMST_NATIVES, &costume, &variant, &skin, &ps1, &card)) return;
        if (card >= 0 && !(refused.id == cid && refused.draw == draw)) { cpu_dress.card = card; grid10_picks = 1; }
        random_draw_now = draw;
        cpu_dress.valid = 1; cpu_dress.slot = cpu; cpu_dress.id = cid; cpu_dress.costume = costume;
        cpu_dress.variant = variant; cpu_dress.skin = skin; cpu_dress.ps1 = ps1;
        if (psx_mod_read_half(COSTUMES + cpu * 2) != costume) psx_mod_write_half(COSTUMES + cpu * 2, (uint16_t)costume);
        return;
    }
    if (m == TEAM_BATTLE) {
        /* Issue #43: the member's own row, drawn for the match (fill_member), whoever the player
         * sends in: following the player's row changed the clothes of a CPU fighter who stayed
         * in. No row in CPU COSTUME's pool: the Expanded's draw, kept for the match too. */
        if (cid >= IDS || !chosen[cpu][cid].kind) return;
        cpu_dress.valid = 1; cpu_dress.slot = cpu; cpu_dress.id = cid; cpu_dress.costume = chosen[cpu][cid].costume;
        cpu_dress.variant = chosen[cpu][cid].variant; cpu_dress.skin = -1;
        cpu_dress.ps1 = cid < TMST_NATIVES && cpu_dress.variant < 0;
        if (psx_mod_read_half(COSTUMES + cpu * 2) != cpu_dress.costume)
            psx_mod_write_half(COSTUMES + cpu * 2, (uint16_t)cpu_dress.costume);
        return;
    }
    int cat, number;
    if (cid >= IDS || !tmst_skins_choice(human, hid, &cat, &number)) return;
    unsigned costume = row_costume(cat, number);
    int variant = -1, skin = -1;
    if (cat == TMST_ROW_EXTRA && cid < TMST_NATIVES) {
        int skins[TMST_SKIN_EXTRAS_MAX]; uint16_t buttons[TMST_SKIN_EXTRAS_MAX];
        int n = extras_of(cid, skins, buttons, TMST_SKIN_EXTRAS_MAX);
        unsigned pick = fight_draw % (unsigned)(n + 1);       /* 0: P1 */
        if (pick) { skin = skins[pick - 1]; costume = button_costume(buttons[pick - 1]); }
    }
    if (cat == TMST_ROW_LEGACY && (cid < TMST_NATIVES || is_guest(cid))) {
        /* One of the CPU's own (a fight's draw), none: its T3 P1 (its TTT1 model of
         * Tekken 3's punch costume, RP; Anna's and Mokujin's LP) under CPU COSTUME
         * TTT, the Expanded's under TEKKEN 3 (the user's decision, 2026-11-30); a
         * guest's P1. */
        int n = tmst_legacy_count(cid);
        costume = 0;
        if (n > 0) variant = tmst_legacy_variant(cid, (int)(fight_draw % (unsigned)n) + 1);
        else if (cid < TMST_NATIVES) {
            unsigned v = cid == TMST_ANNA || cid == TMST_MOKUJIN ? 0u : 2u;
            if (cpu_costume_ttt() && tekken3_ttt1_native_variant_file && tekken3_ttt1_native_variant_file(cid, v)) variant = (int)v;
        }
    } else if (skin >= 0) {
    } else if (is_guest(cid)) {
        unsigned files = tekken3_guest_costume_files ? tekken3_guest_costume_files(cid) : 1u;
        if (costume && !(files >> costume & 1)) costume = 0;
    } else if (cid < TMST_NATIVES) {
        if (costume == 2 && !(psx_mod_read_word(THIRD_COSTUMES) >> cid & 1)) costume = 0;
        unsigned v = costume == 2 ? 4 : costume;
        if (cpu_costume_ttt() && tekken3_ttt1_native_variant_file && tekken3_ttt1_native_variant_file(cid, v)) variant = (int)v;
    } else return;
    cpu_dress.valid = 1; cpu_dress.slot = cpu; cpu_dress.id = cid; cpu_dress.costume = costume; cpu_dress.variant = variant;
    cpu_dress.skin = skin; cpu_dress.ps1 = 0;
    static unsigned told = 0xffffffffu;
    unsigned now = cid << 16 | costume << 8 | (unsigned)(variant & 0xff) | (unsigned)(skin + 1) << 24;
    if (now != told) {
        told = now;
        if (skin >= 0)
            tmst_log("skins: the CPU (fighter %u) wears skin %d over costume %u (the player's EXTRA), the PS1 model", cid, skin, costume);
        else if (cat == TMST_ROW_LEGACY)
            tmst_log("skins: the CPU (fighter %u) wears %s (the player's LEGACY), model %d", cid,
                     tmst_legacy_of_variant(cid, (unsigned)(variant < 0 ? 0 : variant)) ? "one of its LEGACY costumes" : "T3 P1", variant);
        else
            tmst_log("skins: the CPU (fighter %u) wears P%u like the player (game's costume was %u), model %d (CPU COSTUME %s)",
                     cid, costume + 1, psx_mod_read_half(COSTUMES + cpu * 2), variant, cpu_costume_ttt() ? "TTT" : "TEKKEN 3");
    }
    if (psx_mod_read_half(COSTUMES + cpu * 2) != costume) psx_mod_write_half(COSTUMES + cpu * 2, (uint16_t)costume);
}

/* ---- Team Battle's Random fill (the user's request, 2026-12-13): Start on the team grid
 * leaves a human's unpicked places to the game, and the Expanded redraws them
 * (src/tekken3_ttt1_roster.c team_tick: 0x800AFAE1 + 13 * player, bytes 0..7 the members,
 * ID * 4 + costume, 88 empty; +10 how many the player picked, +12 the size) and draws each
 * native's model (src/tekken3_native_moves.c random_draw). The Skin Selector on, each such
 * place draws once for the match among all of its fighter's rows (T3, TTT, LEGACY, EXTRA, a
 * guest's too), whatever CPU COSTUME says (the user's rule, 2026-12-19; tmst_skin_fill_row);
 * the row drawn is the place's, as if taken on the panel (keep_costumes, slot_skin), its model
 * handed over by model_hook (no button was pressed). The team's bytes are left alone (the
 * Expanded would redraw the team): the costume is written on each fight's loading screen.
 * The CPU's team against a human (issue #43, the user's rule, 2026-12-19): every member draws
 * once for the match from CPU COSTUME's pool: TEKKEN TAG TOURNAMENT its TTT P1 or P2, TEKKEN 3
 * its T3 rows (tmst_skin_cpu_row), RANDOM all of its rows, LEGACY and EXTRA too (cpu_apply's
 * own draw, for the match as well). ---- */
enum { TEAMS = MODE + 89, TEAM_STRIDE = 13, TEAM_PICKED = 10, TEAM_SIZE = 12, TEAM_EMPTY = 88 };
static unsigned char fill_seen[2][8];
static int fill_valid[2];
static void fill_member(unsigned p, unsigned id, unsigned costume, int cpu) {
    TmstSkinFacts f;
    TmstSkinRow rows[TMST_SKIN_ROWS_MAX];
    memset(&chosen[p][id], 0, sizeof chosen[p][id]);
    chosen[p][id].skin = chosen[p][id].variant = chosen[p][id].card = -1;
    facts(id, &f);
    f.start_busy = 0;                                          /* the rows' keys do not matter here */
    int n = tmst_skin_rows(&f, rows, TMST_SKIN_ROWS_MAX), ttt = cpu_costume_ttt();
    unsigned draw = (unsigned)rand() ^ frame * 2654435761u ^ id * 40503u;
    int i = cpu ? tmst_skin_cpu_row(rows, n, ttt, id, costume, draw) : tmst_skin_fill_row(rows, n, id, costume, draw);
    const char *who = cpu ? "CPU team" : "Random fill", *from = !cpu ? "all of its rows" : ttt ? "CPU COSTUME TTT" : "CPU COSTUME TEKKEN 3";
    if (i < 0) {
        tmst_log("skins: P%u's %s: fighter %u keeps the Expanded's draw (%s)", p + 1, who, id, from);
        return;
    }
    char label[16];
    chosen[p][id].kind = (int)(rows[i].kind + 1); chosen[p][id].number = (int)rows[i].number;
    chosen[p][id].variant = (int)rows[i].variant; chosen[p][id].costume = (unsigned)rows[i].costume;
    if (rows[i].kind == TMST_ROW_EXTRA) chosen[p][id].skin = (int)rows[i].skin;
    if (rows[i].kind == TMST_ROW_EXTRA && rows[i].card >= 0) {            /* an add-on's card: cards_tick takes it */
        unsigned c = rows[i].costume; int variant;
        card_dress(id, rows[i].card, &c, &variant);
        chosen[p][id].card = (int)rows[i].card; chosen[p][id].costume = (unsigned)c;
        chosen[p][id].variant = (int)variant;
    }
    chosen[p][id].filled = 1;
    tmst_skin_row_label(&rows[i], label, sizeof label);
    tmst_log("skins: P%u's %s: fighter %u wears %s (costume %u, model %d, skin %d, card %d; %s)", p + 1, who, id, label,
             chosen[p][id].costume, chosen[p][id].variant, chosen[p][id].skin, chosen[p][id].card, from);
}
unsigned tmst_skins_fill(unsigned slot, unsigned id, unsigned costume) {
    if (!on || slot > 1 || id >= IDS) return costume;
    fill_member(slot, id, costume, 0);
    return chosen[slot][id].kind ? chosen[slot][id].costume & 3u : costume;
}
/* Each loading screen: a team whose members changed since (the Expanded's redraw comes on the
 * loading screen too) draws its filled places again, the CPU's all of them. */
static void fill_draw(void) {
    if (mode() != TEAM_BATTLE || tmst_tournament_grid_state() != -1) return;
    for (unsigned p = 0; p < 2; p++) {
        int cpu = !psx_mod_read_half(HUMANS + p * 2);
        if (cpu && (!psx_mod_read_half(HUMANS + (p ^ 1) * 2) || tmst_skins_cpu_random())) continue;
        uint32_t team = TEAMS + p * TEAM_STRIDE;
        unsigned size = psx_mod_read_byte(team + TEAM_SIZE), picked = cpu ? 0 : psx_mod_read_byte(team + TEAM_PICKED);
        if (size < 1 || size > 8 || picked >= size) continue;     /* the player picked them all */
        unsigned char now[8];
        for (unsigned i = 0; i < 8; i++) now[i] = (unsigned char)psx_mod_read_byte(team + i);
        if (fill_valid[p] && !memcmp(now, fill_seen[p], sizeof now)) continue;
        int again = fill_valid[p];
        unsigned char before[8];
        memcpy(before, fill_seen[p], sizeof before);
        memcpy(fill_seen[p], now, sizeof now);
        fill_valid[p] = 1;
        for (unsigned i = picked; i < size; i++) {
            /* Xiaoyu and Jin keep their draw: the stage may be chosen by it already (issue #49). */
            if (again && now[i] == before[i] && school_fighter(now[i] >> 2u)) continue;
            if (now[i] != TEAM_EMPTY && now[i] >> 2 < IDS) fill_member(p, now[i] >> 2u, now[i] & 3u, cpu);
        }
    }
}

/* A mirror match (the same fighter in the same costume on both sides): the game moves player
 * 2 to the other costume (sel_costume_clash_fix), which drew the costume's P2 instead of the
 * row taken (the user's report, 2026-12-01: Practice, VS Mode+). Each human slot's row keeps
 * its own costume, written back where cpu_apply writes the CPU's; both sides alike draw well,
 * their palettes on their own CLUT rows. A LEGACY keeps its model whatever the costume
 * (model_hook); the tournament dresses its opponent. */
static void keep_costumes(void) {
    for (unsigned s = 0; s < 2; s++) {
        if (cpu_dress.valid && s == cpu_dress.slot) continue;
        if (s == 1 && tmst_tournament_grid_state() != -1) continue;
        unsigned id = psx_mod_read_half(FIGHTERS + s * 2), costume = psx_mod_read_half(COSTUMES + s * 2);
        if (tmst_tournament_dresses(s, id)) continue;
        if (id >= IDS || !human(s) || !chosen[s][id].kind || chosen[s][id].kind == TMST_ROW_LEGACY + 1) continue;
        if (costume == chosen[s][id].costume) continue;
        tmst_log("skins: P%u (fighter %u) keeps its costume %u (the game gave %u: a mirror match)", s + 1, id,
                 chosen[s][id].costume, costume);
        psx_mod_write_half(COSTUMES + s * 2, chosen[s][id].costume);
    }
}

/* ---- the school (issue #49): the one arena that goes with a costume, Xiaoyu's and Jin's
 * uniform. The Expanded chooses the arena at the fight's set-up (0x8004F3B0, its B167:
 * src/tekken3_ttt1_roster.c uniform_arena), from the costume the fighter has there; ours were
 * written on the loading screen, after it: the uniform on their own stage, another costume at
 * the school. These two fighters' costume is settled at the set-up, and the loading screen
 * keeps that draw; every other fighter's is drawn there as before. Their third costume's
 * record names the school and its music, the others' records of theirs. The CPU's outfit is
 * kept apart (due) until the loading screen: the last fight may still be on the screen. ---- */
static void school_set_up(void) {
    due.valid = 0;
    if (!on || !psx_mod_game_started()) return;
    unsigned screen = psx_mod_read_word(SCREEN);
    if (continuing) {                            /* the same fight again: the costume it had */
        unsigned s = cpu_dress.slot;
        if (cpu_dress.valid && school_fighter(cpu_dress.id) && psx_mod_read_half(FIGHTERS + s * 2) == cpu_dress.id &&
            !psx_mod_read_half(HUMANS + s * 2))
            psx_mod_write_half(COSTUMES + s * 2, (uint16_t)cpu_dress.costume);
    }
    if (!school_fighter(psx_mod_read_half(FIGHTERS)) && !school_fighter(psx_mod_read_half(FIGHTERS + 2))) return;
    if (!continuing && !(screen == LOADING && last_screen == LOADING)) {
        fight_draw = (unsigned)rand() ^ frame * 2654435761u;
        set_up_drawn = 1;
    }
    fill_draw();
    for (unsigned s = 0; s < 2; s++) {
        unsigned id = psx_mod_read_half(FIGHTERS + s * 2);
        if (!school_fighter(id) || tmst_tournament_dresses(s, id)) continue;
        if (human(s)) {                          /* as keep_costumes; a filled place's LEGACY too */
            if ((s == 1 && tmst_tournament_grid_state() != -1) || !chosen[s][id].kind ||
                (chosen[s][id].kind == TMST_ROW_LEGACY + 1 && !chosen[s][id].filled)) continue;
            psx_mod_write_half(COSTUMES + s * 2, chosen[s][id].costume);
        } else if (!continuing) {
            int picks = grid10_picks;
            __typeof__(cpu_dress) worn_now = cpu_dress;
            cpu_apply();
            if (cpu_dress.valid && cpu_dress.slot == s && cpu_dress.id == id) {
                due.valid = 1; due.slot = s; due.id = id; due.costume = cpu_dress.costume;
                due.variant = cpu_dress.variant; due.ps1 = cpu_dress.ps1 || cpu_dress.skin >= 0;
            }
            cpu_dress = worn_now; grid10_picks = picks;
        }
        tmst_log("skins: P%u's fighter %u is set up in costume %u (the school's is 2)", s + 1, id,
                 psx_mod_read_half(COSTUMES + s * 2) & 3u);
    }
}
#if TMST_HAS_CPU_COSTUME_SET_UP
extern void __real_tekken3_cpu_costume_fight_set_up(void);
void __wrap_tekken3_cpu_costume_fight_set_up(void) {
    __real_tekken3_cpu_costume_fight_set_up();
    school_set_up();
}
#endif

/* The cabinet key of the pack the add-on (Jarkins) put on this slot's fighter (skin.txt's
 * `model`), -1 none; weak: without the add-on there is none. */
extern int jarkins_skins_pack_model(int player, int character) __attribute__((weak));
static int model_hook(int kind, unsigned slot, unsigned id, unsigned value) {
    if (!on || slot > 1 || tmst_tournament_dresses(slot, id)) return TMST_MODEL_PASS;
    /* Local 16: a CPU side wearing an add-on's pack (the same native as the player's card: the
     * add-on paints one pack a native) draws the model the pack was cut for, not the CPU's
     * outfit (P1 painted nothing). The Expanded gives it from the pack's key
     * (src/tekken3_native_moves.c pack_card_costume, King's rule too): passed on to it. */
    if (kind != TMST_MODEL_CPU_GUEST && id < TMST_NATIVES && !human(slot) && jarkins_skins_pack_model &&
        jarkins_skins_pack_model((int)slot, (int)id) >= 0)
        return TMST_MODEL_PASS;
    if (kind == TMST_MODEL_CPU_NATIVE && due.valid && slot == due.slot && id == due.id && (value & 3) == due.costume)
        return due.ps1 ? -1 : due.variant >= 0 ? due.variant : TMST_MODEL_PASS;
    if (cpu_dress.valid && slot == cpu_dress.slot && id == cpu_dress.id) {
        if (kind == TMST_MODEL_CPU_GUEST)               /* a LEGACY: its own costume's files (5..7) */
            return cpu_dress.variant >= 5 ? cpu_dress.variant : (int)cpu_dress.costume;
        if ((value & 3) == cpu_dress.costume && (cpu_dress.skin >= 0 || cpu_dress.ps1)) return -1;   /* a skin, a T3: the PS1 model */
        if ((value & 3) == cpu_dress.costume && cpu_dress.variant >= 0) return cpu_dress.variant;
        return TMST_MODEL_PASS;
    }
    /* A guest's LEGACY (P.Jack's): the Expanded asks the costume of either side's guest
     * through the CPU's draw (src/tekken3_ttt1_mod.c guest_costume); its own files,
     * <Name>-TTT1-arcade-P<costume + 1>, whatever the game's costume. */
    if (kind == TMST_MODEL_CPU_GUEST && id < IDS && human(slot) && chosen[slot][id].kind == TMST_ROW_LEGACY + 1 &&
        tmst_legacy_of_variant(id, (unsigned)chosen[slot][id].variant))
        return chosen[slot][id].variant;
    /* The Random fill's guest in an add-on's card: the costume its files are handed over for. */
    if (kind == TMST_MODEL_CPU_GUEST && id < IDS && human(slot) && chosen[slot][id].kind == TMST_ROW_EXTRA + 1 &&
        chosen[slot][id].filled && chosen[slot][id].variant >= CARD_COSTUME)
        return chosen[slot][id].variant;
    /* VS Mode Plus (local 15): the AI's side is CPU only through VS+ (issue #34), its costume
     * the player's pick on the panel: no CPU COSTUME draw over it (-1: the game's costume). */
    if ((kind == TMST_MODEL_CPU_GUEST || kind == TMST_MODEL_CPU_NATIVE) && mode() == 1) return -1;
    if (kind == TMST_MODEL_CPU_GUEST || id >= TMST_NATIVES || !human(slot)) return TMST_MODEL_PASS;
    unsigned k = chosen[slot][id].kind;
    /* A LEGACY: its own TTT1 variant (the Legacy Costume Pack's files), whatever the costume:
     * picked on the punch costume, but a mirror match moves player 2 to the other one (the
     * game's rule: no two fighters alike), which drew TTT P2 (the user's report, 2026-12-01). */
    if (k == TMST_ROW_LEGACY + 1)
        return kind == TMST_MODEL_NATIVE && tmst_legacy_of_variant(id, (unsigned)chosen[slot][id].variant)
               ? chosen[slot][id].variant : TMST_MODEL_PASS;
    if (k == TMST_ROW_EXTRA + 1 && chosen[slot][id].card >= 0)             /* an add-on's card: its model */
        return kind == TMST_MODEL_NATIVE && chosen[slot][id].filled && chosen[slot][id].variant >= 0 ? chosen[slot][id].variant
                                                                                                     : TMST_MODEL_PASS;
    /* A plain costume of a fighter who had a card earlier (issue #44): its own model, not the pack's. */
    if (kind == TMST_MODEL_NATIVE && (k == TMST_ROW_T3 + 1 || k == TMST_ROW_TTT + 1) && chosen[slot][id].variant >= 0 &&
        was_carded[id]) return chosen[slot][id].variant;
    /* The Random fill's row: no button told the Expanded its model (-1: the PS1 one). */
    if (k && chosen[slot][id].filled) return kind == TMST_MODEL_NATIVE ? chosen[slot][id].variant : TMST_MODEL_PASS;
    /* L5: the random cell's row (no button gives its model): its model (keep_costumes keeps
     * its punch costume). */
    if (k == TMST_ROW_TTT + 1 && chosen[slot][id].variant == TMST_RANDOM_CELL)
        return kind == TMST_MODEL_NATIVE ? TMST_RANDOM_CELL : TMST_MODEL_PASS;
    return k == TMST_ROW_T3 + 1 || k == TMST_ROW_EXTRA + 1 ? -1 : TMST_MODEL_PASS;   /* an EXTRA: the PS1 costume its skin is drawn over */
}

/* ---- the skins worn (F5): the Expanded's renderer asks, for each textured
 * primitive, whether skin `skin` is on for the fighter whose palettes are on
 * CLUT row cy (504..507 P1, 508..511 P2; gpu_gl_renderer.c). On, we answer:
 * the fighter in the slot (the fight's ID and costume), its row an EXTRA
 * (the human's, a Team Battle's members each their own), the CPU's skin
 * outside the tournament, the tournament's opponent's; the skin only over the
 * costume it is drawn on. Worked out once a VBlank. ---- */
static int worn[2] = {-1, -1};
static int carded[2];            /* the slot wears an add-on's card: the gallery's own answer (its pack's paint) */
static int slot_skin(unsigned s, unsigned id) {
    if (id >= IDS || tmst_tournament_dresses(s, id)) return -1;
    if (s == 1 && tmst_tournament_grid_state() != -1) return tmst_tournament_skin(id);
    if (cpu_dress.valid && s == cpu_dress.slot && id == cpu_dress.id) return cpu_dress.skin;
    if (human(s) && chosen[s][id].kind == TMST_ROW_EXTRA + 1) return chosen[s][id].skin;
    return -1;
}
/* The VS grid's picks and the cards drawn (the Random fill's, the CPU's under RANDOM, in every
 * mode: issue #44): each fight's loading screen holds the cards of the two who fight (a Team
 * Battle's members each their own); none left for the next mode. Not on the loading screen's
 * first frames after the Arcade grid: the Expanded still has its gallery open there, and would
 * take our closing it for a new selection, which lets go of both cards. */
static void cards_tick(unsigned screen) {
    if (screen == VS_SCREEN) grid10_picks = 1;
    if (!grid10_picks) return;
    if (screen == MENU || screen == SELECT_SCREEN) {
        grid10_picks = 0;
        (void)hold_card(0, -1, -1); (void)hold_card(1, -1, -1);
    } else if (screen == LOADING && !(gpu_tekken3_selector_active && gpu_tekken3_selector_active())) {
        for (unsigned s = 0; s < 2; s++) {
            unsigned id = psx_mod_read_half(FIGHTERS + s * 2);
            int mine = id < IDS && human(s) && !tmst_tournament_dresses(s, id) && !(s == 1 && tmst_tournament_grid_state() != -1) &&
                       chosen[s][id].kind == TMST_ROW_EXTRA + 1 &&
                       !(chosen[s][id].filled && id >= TMST_NATIVES);      /* the Random fill's guest: its files are handed over */
            if (cpu_dress.valid && s == cpu_dress.slot && id == cpu_dress.id) {
                if (hold_card(s, (int)id, cpu_dress.card)) continue;
                refused.id = id; refused.draw = random_draw_now; cpu_dress.card = -1;                  /* not asked again */
            } else if (!hold_card(s, (int)id, mine ? chosen[s][id].card : -1)) chosen[s][id].card = -1;
        }
    }
}
static void wear_tick(void) {
    static int told[2] = {-1, -1};
    for (unsigned s = 0; s < 2; s++) {
        unsigned id = psx_mod_read_half(FIGHTERS + s * 2), costume = psx_mod_read_half(COSTUMES + s * 2) & 3;
        int skin = slot_skin(s, id), skins[TMST_SKIN_EXTRAS_MAX], over = 0;
        uint16_t buttons[TMST_SKIN_EXTRAS_MAX];
        int n = skin >= 0 ? extras_of(id, skins, buttons, TMST_SKIN_EXTRAS_MAX) : 0;
        for (int i = 0; i < n; i++) if (skins[i] == skin && button_costume(buttons[i]) == costume) over = 1;
        worn[s] = over ? skin : -1;
        carded[s] = cpu_dress.valid && s == cpu_dress.slot && id == cpu_dress.id ? cpu_dress.card >= 0
                  : id < IDS && human(s) && !tmst_tournament_dresses(s, id) && chosen[s][id].kind == TMST_ROW_EXTRA + 1 &&
                    chosen[s][id].card >= 0;
        if (worn[s] != told[s]) {
            told[s] = worn[s];
            if (worn[s] >= 0) tmst_log("skins: P%u (fighter %u) wears skin %d", s + 1, id, worn[s]);
        }
    }
}
extern int __real_tekken3_outfits_skin_enabled(int skin, int cy);
int __wrap_tekken3_outfits_skin_enabled(int skin, int cy) {
    if (!on) return __real_tekken3_outfits_skin_enabled(skin, cy);
    int p = cy >= 504 && cy <= 507 ? 0 : cy >= 508 && cy <= 511 ? 1 : -1;
    if (p >= 0 && carded[p]) return __real_tekken3_outfits_skin_enabled(skin, cy);
    return p >= 0 && skin >= 0 && worn[p] == skin;
}

/* The Expanded's selector card ("1P  L1: SKINS  [4]", host_osd.c
 * host_osd_outfit_image, from this view): not while we are on, the panel
 * shows the skins (the user's request, 2026-11-30). */
extern Tekken3OutfitView __real_tekken3_outfits_view(int p);
Tekken3OutfitView __wrap_tekken3_outfits_view(int p) {
    Tekken3OutfitView v = __real_tekken3_outfits_view(p);
    if (on) { v.visible = 0; v.has_extra = 0; }
    return v;
}
/* The Expanded's outfit gallery: not while we are on (the keyboard's keys
 * open it without the pad). */
extern int __real_tekken3_outfits_open(int player);
int __wrap_tekken3_outfits_open(int player) {
    if (on) return 0;
    return __real_tekken3_outfits_open(player);
}

/* ---- drawing: the COSTUME panel as the sample draws it (C:/Games/UltimateTekken3/skin,
 * SKIN_CODE.md skin_box, skin_packet; the user's request, 2026-11-29): a half
 * see-through box, COSTUME, the model (the overlay's picture, see below), the
 * row in Tekken 3's own title font (the Expanded's MOVESET card's: page 832,
 * cells of 14 x 24 from u 172, 1..9 A..Z !, every 13 px, tinted by the
 * player's colour), its place in the list, the player's arrows. On the Arcade
 * grid over the player's big portrait; on the VS / Team Battle / Tekken Ball
 * grid beside the grid's columns, at the screen's edge (in 16:9, in its side). ---- */
extern int ws_nw_extra(void) __attribute__((weak));
enum { FONT_PAGE = 832 / 64, FONT_CLUT = (505 << 6) | (336 / 16), FONT_U = 172, GLYPH_W = 14, GLYPH_H = 24, ADVANCE = 13,
       CARD_TOP = 24, CARD_W = 136, SKIN_IMG_W = 92, SKIN_IMG_H = 190, SKIN_IMG_TOP = 22,
       GSKIN_W = 88, GSKIN_IMG_W = 76, GSKIN_IMG_H = 114, GSKIN_TOP = 70, GSKIN_GAP = 10,
       GRID_ARROW_LEFT_X = 38, GRID_ARROW_RIGHT_X = 330, OUTLINE = 0x101010, GREY = 0x808080 };
static int wide_extra(void) { int e = ws_nw_extra ? ws_nw_extra() : 0; return e > 0 && e < 512 ? e : 0; }
/* The middle of each portrait (the Expanded's portrait_x): the 16:9 layout takes them to the edges. */
static int portrait_x(unsigned p) {
    int reveal = wide_extra() / 2;
    if (vs_grid_open()) return p ? 283 : 86;
    if (team_grid_open()) return p ? 284 + reveal : 84 - reveal;
    return p ? 272 + reveal : 96 - reveal;
}
typedef struct { int left, top, w, img_w, img_h; } Box;
static Box skin_box(unsigned slot) {
    Box b = {portrait_x(slot) - CARD_W / 2, CARD_TOP, CARD_W, SKIN_IMG_W, SKIN_IMG_H};
    if (!grid10_open()) return b;
    int reveal = wide_extra() / 2;
    b.top = GSKIN_TOP; b.w = GSKIN_W; b.img_w = GSKIN_IMG_W; b.img_h = GSKIN_IMG_H;
    if (!slot) {
        b.left = GRID_ARROW_LEFT_X - GSKIN_GAP - GSKIN_W;
        if (b.left < 2 - reveal) b.left = 2 - reveal;
    } else {
        b.left = GRID_ARROW_RIGHT_X + GSKIN_GAP;
        if (b.left > 368 + reveal - 2 - GSKIN_W) b.left = 368 + reveal - 2 - GSKIN_W;
    }
    return b;
}
typedef struct { uint32_t tint, arrow; } Colours;   /* 0xBBGGRR */
static const Colours colours[3] = {{0x00317c, 0x3040f0}, {0x009880, 0x38c8f8}, {0x009236, 0x48c068}};
static void put(TmstPrims *k, uint32_t w) { tmst_prim_word(k, w); }
static void triangle(TmstPrims *k, uint32_t colour, int x0, int y0, int x1, int y1, int x2, int y2) {
    tmst_prim_room(k, 4);
    put(k, 0x20000000u | colour); put(k, tmst_xy(x0, y0)); put(k, tmst_xy(x1, y1)); put(k, tmst_xy(x2, y2));
}
static void arrow(TmstPrims *k, int x, int y, int dir, uint32_t colour) {
    triangle(k, OUTLINE, x - 2 * dir, y, x + 10 * dir, y - 9, x + 10 * dir, y + 9);
    triangle(k, colour, x, y, x + 8 * dir, y - 6, x + 8 * dir, y + 6);
}
static int glyph(char c) {
    if (c == '0') c = 'O';             /* the title font has no zero: its O (local 16) */
    if (c >= '1' && c <= '9') return c - '1';
    if (c >= 'A' && c <= 'Z') return 9 + c - 'A';
    return c == '!' ? 35 : -1;
}
static uint32_t uv(int i, int du, int dv) {      /* u is 8 bits: the last column's right edge stops at 255 */
    int u = FONT_U + i % 6 * GLYPH_W + du;
    return (uint32_t)(u > 255 ? 255 : u) | (uint32_t)(i / 6 * GLYPH_H + dv) << 8;
}
/* A line of the font centred on cx, scaled by num / den, tinted (the Expanded's text()). */
static void text(TmstPrims *k, const char *s, int cx, int y, int num, int den, uint32_t tint) {
    int n = (int)strlen(s), advance = ADVANCE * num / den, w = GLYPH_W * num / den, h = GLYPH_H * num / den;
    int x = cx - (n * advance + (w - advance)) / 2;
    tmst_prim_as_game(k, 1);                      /* the arcade HUD's finer letters */
    for (; *s; s++, x += advance) {
        int i = glyph(*s);
        if (i < 0) continue;
        tmst_prim_room(k, 9);
        put(k, 0x2c000000u | tint);
        put(k, tmst_xy(x, y)); put(k, uv(i, 0, 0) | (uint32_t)FONT_CLUT << 16);
        put(k, tmst_xy(x + w, y)); put(k, uv(i, GLYPH_W, 0) | (uint32_t)FONT_PAGE << 16);
        put(k, tmst_xy(x, y + h)); put(k, uv(i, 0, GLYPH_H));
        put(k, tmst_xy(x + w, y + h)); put(k, uv(i, GLYPH_W, GLYPH_H));
    }
    tmst_prim_as_game(k, 0);
}
static void panel_prims(TmstPrims *k, unsigned slot) {
    const Panel *q = &panel[slot];
    const Colours *c = &colours[slot && !grid10_open() && state(1) == CHOOSING_CPU ? 2 : slot];
    Box b = skin_box(slot);
    int cx = b.left + b.w / 2, n = q->count, under = b.top + SKIN_IMG_TOP + b.img_h;
    char name[16], place[16];
    tmst_skin_row_label(&q->rows[q->index], name, sizeof name);
    int len = (int)strlen(name);
    snprintf(place, sizeof place, "%d OF %d", q->index + 1, n);
    tmst_prim_room(k, 4);
    put(k, 0xe1000600u | FONT_PAGE);              /* semi-transparency B/2 + F/2 */
    put(k, 0x62000000u); put(k, tmst_xy(b.left, b.top)); put(k, tmst_xy(b.w, SKIN_IMG_TOP + b.img_h + 38));
    text(k, "COSTUME", cx, b.top + 4, 1, 2, c->tint);
    if (n > 1) {
        /* Beside the picture on the Arcade grid; on the narrow grid panel under it, flanking the place. */
        int ay = grid10_open() ? under + 28 : b.top + SKIN_IMG_TOP + b.img_h / 2, ax = grid10_open() ? 10 : 8;
        int t = (int)(frame % 60), sway = (t < 30 ? t : 60 - t) / 8;
        arrow(k, b.left + ax - sway, ay, 1, c->arrow);
        arrow(k, b.left + b.w - ax + sway, ay, -1, c->arrow);
    }
    if (len * ADVANCE * 3 / 5 > b.w - 8) text(k, name, cx, under + 6, 2, 5, c->tint);
    else if (len > 14) text(k, name, cx, under + 6, 1, 2, c->tint);
    else text(k, name, cx, under + 6, 3, 5, c->tint);
    text(k, place, cx, under + 22, 1, 2, GREY);
}
static void prims(TmstPrims *k) {
    if (!on) return;
    for (unsigned s = 0; s < 2; s++) if (panel[s].open && panel[s].count > 0) panel_prims(k, s);
}

/* ---- the 3D preview: the row's model in its fighter's TTT1 idle, from the
 * front (tmst_skins_preview.c), as TTT1's arcade select shows the fighter
 * under the cursor: TTT1's models only (the user's request, 2026-11-29). A
 * TTT row the native's model of its variant (<Name>-Native-TTT1-arcade-P<v + 1>),
 * a T3 row the native's TTT1 model of that Tekken 3 costume (as the
 * Expanded's CPU COSTUME = TEKKEN 3: the punch costume RP, the kick costume
 * RK, the third Start; Anna's and Mokujin's LP and LK), a guest's its
 * costume's (<Name>-TTT1-arcade-P<n>); the idle <Name>-TTT1-idle.poses
 * (Mokujin's Paul's; the fight's whole stance from the combat pack, see
 * idle_chain), at 60 frames a second. Gon and Dr. B, whom TTT1 has no models
 * of: their Tekken 3 models of P1 and P2 (workspace/skins/t3-models, the
 * setup's tools/t3_models.py, from the disc) in Paul's and Bryan's idle (the
 * user's report, 2026-11-29). Without a model (no TTT1 import, no disc; their
 * third costume) the panel shows the row alone. ---- */
static const char *const native_name[TMST_NATIVES] = {"Paul", "Law", "Lei", "King", "Yoshimitsu", "Nina", "Hwoarang",
    "Xiaoyu", "Eddy", "Jin", "Julia", "Kuma", "Bryan", "Heihachi", "Ogre", "Mokujin", "Gunjack", "Gon", "Anna", "Drb",
    "Trueogre"};
enum { ANNA_ID = 18, MOKUJIN_ID = 15, GUNJACK_ID = 16 };
static const char *idle_name(unsigned id) {
    return id == TMST_DRB ? "Bryan" : id == MOKUJIN_ID || id == TMST_GON ? "Paul" : id < TMST_NATIVES ? native_name[id] : "Paul";
}
/* Variants a and b of a native drawn by the same model and textures (Mokujin's
 * RK and Start are his LK and RP). */
static int same_file(const char *a, const char *b) {
    FILE *fa = fopen(a, "rb"), *fb = fopen(b, "rb");
    int same = fa && fb;
    while (same) {
        int ca = fgetc(fa), cb = fgetc(fb);
        if (ca != cb) same = 0;
        if (ca == EOF) break;
    }
    if (fa) fclose(fa);
    if (fb) fclose(fb);
    return same;
}
static int same_files(unsigned id, int a, int b) {
    const char *root = tekken3_ttt1_asset_root ? tekken3_ttt1_asset_root() : NULL;
    char pa[600], pb[600];
    if (!root || id >= TMST_NATIVES) return 0;
    for (int k = 0; k < 2; k++) {
        const char *ext = k ? "tim" : "3dm";
        snprintf(pa, sizeof pa, "%s/%s-Native-TTT1-arcade-P%d.%s", root, native_name[id], a + 1, ext);
        snprintf(pb, sizeof pb, "%s/%s-Native-TTT1-arcade-P%d.%s", root, native_name[id], b + 1, ext);
        if (!same_file(pa, pb)) return 0;
    }
    return 1;
}
static uint8_t sine[TMST_SINE_BYTES];
static int sine_read;
enum { POSES_MAX = 256, PIC_MAX_W = 384, PIC_MAX_H = 396 };
/* Turned to the right, not square on (the user's request, 2026-11-29); enough
 * to show what hangs behind the head (Ogre's hair, the user's report). A
 * Tekken 3 stance the same (the user's request, 2026-11-30): measured, its
 * body faces as the TTT1 idle's (the hips' and shoulders' lines alike). */
#define PREVIEW_YAW (-0.9f)
#define PREVIEW_YAW_T3 PREVIEW_YAW
/* The sandbox the Tekken 3 stances are posed in (tmst_mips.h): the game's
 * routines and tables read from its RAM. */
static TmstMips sandbox;
static TmstT3Pose t3_pose, t3_last[2];     /* the last frame posed, each slot's: kept when one fails */
static uint32_t read_game(uint32_t address, void *ctx) { (void)ctx; return psx_mod_read_word(address); }
typedef struct {
    char key[600];                   /* the model's path: loaded once */
    TmstModel *model;
    uint16_t poses[POSES_MAX][TMST_POSE_CHANNELS];
    int frames, bounce;
    int native;                      /* a Tekken 3 model of its own (Gon, Dr. B, an EXTRA's costume) */
    uint8_t *stance; size_t stance_size;   /* its own stance (.t3m: the game's clips, posed in the sandbox), F4c */
    TmstSkin *skin;                  /* an EXTRA's skin over it */
    struct {                         /* what preview_load (the worker) reads, worked out here on a change of row */
        int due, anna, told, hand[2], springs, t3_slot;
        char model[600], tim[600], acc[600], pack[600], idle[600], mapping[700], rgba[700];
        int16_t blocks[4][8]; unsigned mask;       /* a stance's springs, the game's */
        TmstT3Pose first;                          /* a stance's first frame */
    } load;
} Preview;
/* The Expanded's skin packs (T3_SKIN_*: gpu_gl_renderer.c s_skin_name, the
 * packages' folders under mods/). */
static const char *const skin_pack[7] = {"nina-white-satin", "xiaoyu-cherry-blossom", "anna-jessica-rabbit", "kuma-polar-bear",
                                         "eddy-monochrome", "julia-blue", "heihachi-tiger-coat"};
static const char *const skin_file[7] = {"nina", "xiaoyu", "anna", "kuma", "eddy", "julia", "heihachi"};
static Preview preview[2];
static uint32_t picture[PIC_MAX_W * PIC_MAX_H];
static int picture_shown;

static uint8_t *slurp(const char *path, size_t *size) {
    FILE *f = fopen(path, "rb");
    uint8_t *b = NULL;
    long n = 0;
    if (f && !fseek(f, 0, SEEK_END) && (n = ftell(f)) > 0 && !fseek(f, 0, SEEK_SET) && (b = (uint8_t *)malloc((size_t)n)) &&
        fread(b, 1, (size_t)n, f) != (size_t)n) { free(b); b = NULL; }
    if (f) fclose(f);
    *size = b ? (size_t)n : 0;
    return b;
}
/* The files of the slot's row: 1 when it names some (whether there or not);
 * *native: a Tekken 3 model of its own (its textures an archive, the TIMs from
 * byte 48). */
static int row_files(const Panel *q, char *model, char *tim, char *idle, size_t size, int *native) {
    const TmstSkinRow *r = &q->rows[q->index];
    const char *root = tekken3_ttt1_asset_root ? tekken3_ttt1_asset_root() : NULL;
    unsigned id = q->id;
    int guest = is_guest(id);
    char name[40] = "";
    *native = 0;
    if (!root) return 0;
    if (r->kind == TMST_ROW_EXTRA && r->card >= 0) {
        /* An add-on's card: its pack's model, unpainted (the paint is the add-on's, drawn
         * in the fight). A guest's from the pack's own files; a native's the TTT1 model of
         * the pack's model key (skin.txt's model; without one King's P3, the rule the fight
         * follows, else its costume's). */
        const Tekken3OutfitEntry *e = tekken3_outfits_entry((int)id, r->card);
        const AddonCard *c = e ? card_info(id, e->name) : NULL;
        if (!c) return 0;
        if (guest) {
            if (!c->key[0] || c->costume < 1) return 0;
            snprintf(model, size, "%smods/jarkins-guests/%s/data/%s-TTT1-arcade-P%d.3dm", tmst_files_game_dir(), c->folder,
                     c->key, c->costume);
            snprintf(tim, size, "%smods/jarkins-guests/%s/data/%s-TTT1-arcade-P%d.tim", tmst_files_game_dir(), c->folder,
                     c->key, c->costume);
            snprintf(idle, size, "%s/%s-TTT1-idle.poses", root, c->key);
            return 1;
        }
        if (id >= TMST_NATIVES || !tekken3_ttt1_native_variant_file) return 0;
        int v = c->model;
        if (v < 0 || v > 4) v = !tekken3_ttt1_native_variant_file(id, 4) && tekken3_ttt1_native_variant_file(id, 2) ? 2 : (int)r->costume;
        if (!tekken3_ttt1_native_variant_file(id, (unsigned)v)) v = 0;
        snprintf(model, size, "%s/%s-Native-TTT1-arcade-P%d.3dm", root, native_name[id], v + 1);
        snprintf(tim, size, "%s/%s-Native-TTT1-arcade-P%d.tim", root, native_name[id], v + 1);
        snprintf(idle, size, "%s/%s-TTT1-idle.poses", root, idle_name(id));
        return 1;
    }
    if ((r->plain && (id == TMST_GON || id == TMST_DRB)) || (r->kind == TMST_ROW_EXTRA && id < TMST_NATIVES)) {
        if (r->costume > 1) return 0;            /* no third costume of theirs on the disc */
        char rel[80], key[16];
        snprintf(key, sizeof key, "%s", id == TMST_DRB ? "drb" : native_name[id]);
        for (char *c = key; *c; c++) if (*c >= 'A' && *c <= 'Z') *c = (char)(*c - 'A' + 'a');
        snprintf(rel, sizeof rel, "workspace/skins/t3-models/%s-p%u.3dm", key, r->costume + 1);
        tmst_files_addon(model, size, rel);
        snprintf(rel, sizeof rel, "workspace/skins/t3-models/%s-p%u.arc", key, r->costume + 1);
        tmst_files_addon(tim, size, rel);
        snprintf(idle, size, "%s/%s-TTT1-idle.poses", root, idle_name(id));
        *native = 1;
        return 1;
    }
    if (guest) {
        const char *key = tekken3_guest_key ? tekken3_guest_key(id) : NULL;
        if (!key || !key[0]) return 0;
        snprintf(name, sizeof name, "%s", key);
        if (name[0] >= 'a' && name[0] <= 'z') name[0] = (char)(name[0] - 'a' + 'A');
        int n = r->kind == TMST_ROW_LEGACY ? r->variant + 1 : r->number;   /* a LEGACY: its costume's (P6..) */
        /* L5: the files' prefix as the Expanded names them (its roster's data_prefix: a TTT1
         * guest's "Pjack-TTT1", a DR character's "DevilJin-DR"), read from its sound pack's path
         * (<root>/<prefix>-sfx.jus), the one by-ID answer it gives; without it "<Key>-TTT1". */
        char prefix[600], sfx[700];
        snprintf(prefix, sizeof prefix, "%s/%s-TTT1", root, name);
        size_t len;
        if (tekken3_guest_sfx_pack_path && tekken3_guest_sfx_pack_path(id, sfx, sizeof sfx) &&
            (len = strlen(sfx)) > 8 && !strcmp(sfx + len - 8, "-sfx.jus") && len - 8 < sizeof prefix)
            snprintf(prefix, sizeof prefix, "%.*s", (int)(len - 8), sfx);
        snprintf(model, size, "%s-arcade-P%d.3dm", prefix, n);
        snprintf(tim, size, "%s-arcade-P%d.tim", prefix, n);
        snprintf(idle, size, "%s-idle.poses", prefix);
        return 1;
    }
    if (id >= TMST_NATIVES) return 0;
    int v = r->variant;
    if (r->kind == TMST_ROW_T3)                  /* the Tekken 3 costume's TTT1 model */
        v = r->costume >= 2 ? (id == MOKUJIN_ID ? -1 : 4) : id == ANNA_ID || id == MOKUJIN_ID ? (int)r->costume : (int)r->costume + 2;
    if (v < 0) return 0;
    /* L5: Gun Jack's T3 P3 (Tekken 3's Jack-2, his PS1 model: no P5 of his) shows TTT1's Jack-2
     * (the guest's P1, the same look) in Gun Jack's idle (the user's request, 2026-12-13). */
    if (id == GUNJACK_ID && r->kind == TMST_ROW_T3 && r->costume >= 2 && tekken3_ttt1_native_variant_file &&
        !tekken3_ttt1_native_variant_file(id, 4)) {
        snprintf(model, size, "%s/Jack2-TTT1-arcade-P1.3dm", root);
        snprintf(tim, size, "%s/Jack2-TTT1-arcade-P1.tim", root);
        snprintf(idle, size, "%s/%s-TTT1-idle.poses", root, idle_name(id));
        return 1;
    }
    snprintf(model, size, "%s/%s-Native-TTT1-arcade-P%d.3dm", root, native_name[id], v + 1);
    snprintf(tim, size, "%s/%s-Native-TTT1-arcade-P%d.tim", root, native_name[id], v + 1);
    snprintf(idle, size, "%s/%s-TTT1-idle.poses", root, idle_name(id));
    return 1;
}
/* The idle as the fight plays it: the combat pack's first move (its stance) and the
 * moves it goes on to (record +16: 8192 + k the pack's record k, 3 the stance again),
 * clip after clip (src/tekken3_ttt1_pack.h; Eddy's: three, 38 + 76 + 38 frames: the
 * idle file holds the first alone). Returns the frames, 0 without the pack. */
static int idle_chain(const char *path, uint16_t (*poses)[TMST_POSE_CHANNELS], int max) {
    size_t size = 0;
    uint8_t *p = slurp(path, &size);
    int frames = 0;
#define W32(o) ((uint32_t)p[o] | (uint32_t)p[(o) + 1] << 8 | (uint32_t)p[(o) + 2] << 16 | (uint32_t)p[(o) + 3] << 24)
    if (p && size >= 32 && W32(0) == 0x314d554au && W32(8) == size) {
        uint32_t n = W32(12), r = W32(28), i = W32(16);
        unsigned char seen[2048] = {0};
        while (i < n && i < 2048 && !seen[i] && r + i * 56 + 18 <= size) {
            seen[i] = 1;
            uint32_t rec = r + i * 56, clip = W32(rec);
            unsigned count = clip + 8 <= size ? p[clip] : 0;
            if (!count || clip + 8 + (size_t)count * TMST_POSE_CHANNELS * 2 > size || W32(clip + 4) != TMST_POSE_CHANNELS) break;
            for (unsigned f = 0; f < count && frames < max; f++, frames++)
                for (int c = 0; c < TMST_POSE_CHANNELS; c++) {
                    size_t at = clip + 8 + ((size_t)f * TMST_POSE_CHANNELS + (size_t)c) * 2;
                    poses[frames][c] = (uint16_t)(p[at] | p[at + 1] << 8);
                }
            unsigned next = (unsigned)(p[rec + 16] | p[rec + 17] << 8);
            if (next < 8192) break;                  /* back to the stance */
            i = next - 8192;
        }
    }
#undef W32
    free(p);
    return frames;
}
/* How a fighter holds its hands in its stance, 0 open .. 3 fist: a guest as the
 * Expanded's guests.txt says (its hands column, measured on the arcade: F a fist,
 * O open, D following the attacks), a native a fist but Law and Lei, whose guard is
 * a bent open hand (src/tekken3_ttt1_mod.c: their PS1 pose 4, step 1). */
static void stance_hands(unsigned id, const char *key, int *first, int *second) {
    *first = *second = 3;
    if (id == 1 || id == 2) { *first = *second = 1; return; }
    const char *root = tekken3_ttt1_asset_root ? tekken3_ttt1_asset_root() : NULL;
    char path[600], line[128], k[40], a[16], b[16], hands[8];
    if (!root || !key || id < TMST_NATIVES) return;
    snprintf(path, sizeof path, "%s/guests.txt", root);
    FILE *f = fopen(path, "rb");
    if (!f) return;
    while (fgets(line, sizeof line, f))
        if (sscanf(line, "%39s %15s %15s %7s", k, a, b, hands) == 4 && !strcmp(k, key) && strlen(hands) >= 2) {
            *first = hands[0] == 'O' ? 0 : 3;
            *second = hands[1] == 'O' ? 0 : 3;
            break;
        }
    fclose(f);
}
/* The slot's preview of its row: on a change of row what to load is worked out here (the
 * game's memory and the Expanded's lists are the main thread's), the worker loads it
 * (preview_load). NULL for a row without a model. Only while the worker rests. */
static Preview *preview_for(unsigned slot) {
    Preview *pv = &preview[slot];
    char model[600] = "", tim[600] = "", idle[600] = "";
    int native = 0;
    if (!row_files(&panel[slot], model, tim, idle, sizeof model, &native)) model[0] = 0;
    /* The key: the model and what paints it (two rows share a model file: King's T3 P1 and
     * his BLACK & RED card, his P3 both; the user's report, 2026-12-13). */
    char key[sizeof pv->key];
    const TmstSkinRow *row = &panel[slot].rows[panel[slot].index];
    snprintf(key, sizeof key, "%s|%d|%d", model, row->skin, row->card);
    if (!strcmp(pv->key, key)) return pv->model || pv->load.due ? pv : NULL;
    tmst_model_free(pv->model); pv->model = NULL; pv->frames = 0; pv->bounce = 0; pv->native = native;
    tmst_skin_free(pv->skin); pv->skin = NULL;
    free(pv->stance); pv->stance = NULL; pv->stance_size = 0;
    memset(&pv->load, 0, sizeof pv->load);
    snprintf(pv->key, sizeof pv->key, "%s", key);
    if (!model[0]) return NULL;
    /* <..>-TTT1-idle.poses -> <..>-TTT1-combat.jmv; <..>.3dm -> <..>.acc */
    size_t il = strlen(idle), ml = strlen(model);
    snprintf(pv->load.model, sizeof pv->load.model, "%s", model);
    snprintf(pv->load.tim, sizeof pv->load.tim, "%s", tim);
    snprintf(pv->load.idle, sizeof pv->load.idle, "%s", idle);
    snprintf(pv->load.pack, sizeof pv->load.pack, "%.*scombat.jmv", (int)(il > 10 ? il - 10 : 0), idle);
    snprintf(pv->load.acc, sizeof pv->load.acc, "%.*s.acc", (int)(ml > 4 ? ml - 4 : 0), model);
    /* A Tekken 3 model: its own stance (<..>.t3m), posed by the game's routines;
     * without one (an older setup) the TTT1 idle as before. */
    if (native) {
        char path[600];
        snprintf(path, sizeof path, "%.*s.t3m", (int)(ml > 4 ? ml - 4 : 0), model);
        sandbox.read = read_game;
        pv->stance = slurp(path, &pv->stance_size);
        int n = pv->stance ? tmst_t3_chain_frames(pv->stance, pv->stance_size) : 0;
        if (n > 0 && tmst_t3_chain_pose(&sandbox, pv->stance, pv->stance_size, 0, &t3_pose)) {
            pv->frames = n; t3_last[slot] = pv->load.first = t3_pose;
        } else {
            if (pv->stance) tmst_log("skins: P%u's stance %s not posed (%s at %08X)", slot + 1, path,
                                     sandbox.error ? sandbox.error : "not a clip", sandbox.error_pc);
            free(pv->stance); pv->stance = NULL; pv->stance_size = 0;
        }
    }
    const unsigned id = panel[slot].id;
    stance_hands(id, is_guest(id) && tekken3_guest_key ? tekken3_guest_key(id) : NULL, &pv->load.hand[0], &pv->load.hand[1]);
    if (row->kind == TMST_ROW_EXTRA && row->skin >= 0 && row->skin < 7) {
        char dir[600];
        snprintf(dir, sizeof dir, "%smods/%s", tmst_files_game_dir(), skin_pack[row->skin]);
        snprintf(pv->load.mapping, sizeof pv->load.mapping, "%s/mapping.bin", dir);
        snprintf(pv->load.rgba, sizeof pv->load.rgba, "%s/%s.rgba", dir, skin_file[row->skin]);
        pv->load.anna = row->skin == 2;
    }
    /* An add-on's card of a native: its pack's atlas over the TTT1 model it describes
     * (mods/skins/<package>: mapping.bin and <fighter>.rgba, the slot's own name), matched
     * the way the renderer matches it in the fight. */
    if (row->kind == TMST_ROW_EXTRA && row->card >= 0 && id < TMST_NATIVES) {
        const Tekken3OutfitEntry *e = tekken3_outfits_entry((int)id, row->card);
        const AddonCard *c = e ? card_info(id, e->name) : NULL;
        if (c) {
            char dir[600], atlas[24];
            snprintf(atlas, sizeof atlas, "%s", native_name[id]);
            for (char *ch = atlas; *ch; ch++) if (*ch >= 'A' && *ch <= 'Z') *ch = (char)(*ch - 'A' + 'a');
            snprintf(dir, sizeof dir, "%smods/skins/%s", tmst_files_game_dir(), c->folder);
            snprintf(pv->load.mapping, sizeof pv->load.mapping, "%s/mapping.bin", dir);
            snprintf(pv->load.rgba, sizeof pv->load.rgba, "%s/%s.rgba", dir, atlas);
            pv->load.anna = 0;
        }
    }
    if (pv->stance) {
        /* Its accessories' springs, the game's own (the table of the solver
         * 0x80037CBC: model ID * 2 + costume; 0x80095F48 none). */
        unsigned model_slot = id * 2 + (row->costume & 1);
        pv->load.t3_slot = (int)model_slot;
        for (unsigned i = 0; i < 4; i++) {
            uint32_t p = psx_mod_read_word(0x8009623cu + model_slot * 24 + i * 4);
            if (p == 0x80095f48u || p < 0x80010000u || p >= 0x80200000u) continue;
            for (unsigned k = 0; k < 8; k++) pv->load.blocks[i][k] = (int16_t)psx_mod_read_half(p + k * 2);
            pv->load.mask |= 1u << i;
        }
    }
    pv->load.due = 1;
    return pv;
}
/* The worker's half: the row's files read (an add-on's atlas is 13..21 MB, a combat pack 9),
 * the model made. Nothing of the game's or the log's is touched here. */
static void preview_load(Preview *pv) {
    size_t ms = 0, ts = 0, ps = 0, as = 0;
    uint8_t *m = slurp(pv->load.model, &ms), *t = slurp(pv->load.tim, &ts), *p = NULL, *a = slurp(pv->load.acc, &as);
    if (!pv->stance) pv->frames = idle_chain(pv->load.pack, pv->poses, POSES_MAX);
    if (!pv->stance && !pv->frames && (p = slurp(pv->load.idle, &ps)) && ps >= TMST_POSE_CHANNELS * 2) {
        pv->frames = (int)(ps / (TMST_POSE_CHANNELS * 2));
        if (pv->frames > POSES_MAX) pv->frames = POSES_MAX;
        for (int f = 0; f < pv->frames; f++)
            for (int c = 0; c < TMST_POSE_CHANNELS; c++) {
                size_t at = ((size_t)f * TMST_POSE_CHANNELS + (size_t)c) * 2;
                pv->poses[f][c] = (uint16_t)(p[at] | p[at + 1] << 8);
            }
    }
    if (m && t && pv->frames > 0) {
        /* A loop whose end still jumps back to its start (3 times its largest step) goes back and forth. */
        float step = 0;
        for (int f = 0; f + 1 < pv->frames && !pv->stance; f++) {
            float d = tmst_pose_distance(pv->poses[f], pv->poses[f + 1], sine);
            if (d > step) step = d;
        }
        pv->bounce = !pv->stance && pv->frames > 2 && tmst_pose_distance(pv->poses[pv->frames - 1], pv->poses[0], sine) > 3 * step;
        pv->model = tmst_model_load(m, ms, t, ts, pv->native ? 48 : 0);
        if (pv->model) {
            tmst_model_set_hands(pv->model, pv->load.hand[0], pv->load.hand[1]);
            pv->load.springs = tmst_model_set_springs(pv->model, a, as);
            if (pv->load.rgba[0]) {
                pv->skin = tmst_skin_load(pv->load.mapping, pv->load.rgba, pv->load.anna);
                tmst_model_set_skin(pv->model, pv->skin);
            }
            if (pv->stance) {
                pv->load.springs = tmst_model_set_t3_springs(pv->model, pv->load.blocks, pv->load.mask, pv->load.t3_slot);
                tmst_model_frame_t3(pv->model, &pv->load.first, sine, PREVIEW_YAW_T3);
            }
            else tmst_model_frame(pv->model, pv->poses[0], pv->native, sine, PREVIEW_YAW);
        }
    }
    free(m); free(t); free(p); free(a);
}

/* ---- the worker: the previews loaded and drawn beside the game's frame, not in it (issue #45:
 * 3..13 ms of each frame, and a frame or more lost on a change of row). One job at a time: the
 * main thread gives it the open panels' frame and shows its pictures at the first VBlank after;
 * while it runs, preview[] and work are the worker's. ---- */
static struct {
    struct {
        int on, w, h, drawn; float aspect; unsigned id, frame;
        TmstT3Pose pose;                         /* a stance's, posed on the main thread */
    } slot[2];
    uint32_t px[2][PIC_MAX_W * PIC_MAX_H];
} work;
static struct { int w, h; unsigned id; uint32_t px[PIC_MAX_W * PIC_MAX_H]; } image[2];   /* each panel's last one, w 0 none */
enum { WORK_NONE, WORK_GIVEN, WORK_DONE };
static int work_state;                           /* under work_lock */
static SDL_mutex *work_lock;
static SDL_cond *work_wake;
static SDL_Thread *work_thread;
static void work_run(void) {
    for (unsigned s = 0; s < 2; s++) {
        Preview *pv = &preview[s];
        work.slot[s].drawn = 0;
        if (!work.slot[s].on) continue;
        if (pv->load.due) { preview_load(pv); pv->load.due = 0; pv->load.told = 0; }
        if (!pv->model) continue;
        int w = work.slot[s].w, h = work.slot[s].h;
        if (pv->stance) tmst_model_render_t3(pv->model, &work.slot[s].pose, sine, work.px[s], w, h, work.slot[s].aspect, 2);
        else {
            unsigned n = (unsigned)pv->frames, i = work.slot[s].frame % n;
            if (pv->bounce) { unsigned period = 2 * n - 2, at = work.slot[s].frame % period; i = at < n ? at : period - at; }
            tmst_model_render(pv->model, pv->poses[i], pv->native, sine, work.px[s], w, h, work.slot[s].aspect, 2);
        }
        work.slot[s].drawn = 1;
    }
}
static int work_main(void *unused) {
    (void)unused;
    SDL_LockMutex(work_lock);
    for (;;) {
        while (work_state != WORK_GIVEN) SDL_CondWait(work_wake, work_lock);
        SDL_UnlockMutex(work_lock);
        work_run();
        SDL_LockMutex(work_lock);
        work_state = WORK_DONE;
    }
    return 0;
}
static void work_give(void) {
    static int tried;
    if (!tried) {
        tried = 1;
        work_lock = SDL_CreateMutex(); work_wake = SDL_CreateCond();
        if (work_lock && work_wake) work_thread = SDL_CreateThread(work_main, "tmst-skins", NULL);
        if (!work_thread) tmst_log("skins: no thread for the previews: drawn in the game's frame");
    }
    if (!work_thread) { work_run(); work_state = WORK_DONE; return; }
    SDL_LockMutex(work_lock);
    work_state = WORK_GIVEN;
    SDL_CondSignal(work_wake);
    SDL_UnlockMutex(work_lock);
}
/* 1 when the worker rests, its pictures taken (a panel's closed or changed since: dropped). */
static int work_rests(void) {
    if (work_thread) SDL_LockMutex(work_lock);
    int at = work_state;
    if (at == WORK_DONE) work_state = WORK_NONE;
    if (work_thread) SDL_UnlockMutex(work_lock);
    if (at == WORK_GIVEN) return 0;
    if (at == WORK_DONE) {
        for (unsigned s = 0; s < 2; s++) {
            Preview *pv = &preview[s];
            if (!work.slot[s].on) continue;
            if (!pv->load.told) {
                pv->load.told = 1;
                if (pv->model && pv->load.rgba[0] && !pv->skin)
                    tmst_log("skins: P%u's preview: no skin pack at %s", s + 1, pv->load.rgba);
                tmst_log("skins: P%u's preview %s (%s, %d frames%s%s, %d springs)", s + 1, pv->model ? "loaded" : "not there",
                         pv->load.model, pv->frames, pv->stance ? ", its own Tekken 3 stance" : "",
                         pv->bounce ? ", back and forth" : "", pv->load.springs);
            }
            image[s].w = 0;
            if (!work.slot[s].drawn || !panel[s].open || panel[s].id != work.slot[s].id) continue;
            image[s].w = work.slot[s].w; image[s].h = work.slot[s].h; image[s].id = work.slot[s].id;
            memcpy(image[s].px, work.px[s], (size_t)image[s].w * (size_t)image[s].h * 4);
        }
    }
    return 1;
}
/* A texel's width over its height on the screen: the game's 368 units (and
 * the 16:9 sides) across 4:3 (16:9), its 480 down. */
static float unit_aspect(void) {
    int e = wide_extra();
    return e ? (16.f / (float)(368 + e)) / (9.f / 480.f) : (4.f / 368.f) / (3.f / 480.f);
}
/* The open panels' models in one picture (the overlay shows one at a time),
 * with as many texels as a selector's picture may have (384 x 396: one panel
 * on the Arcade grid takes 4 x 2 texels a unit), each texel of 2 x 2 samples
 * (smooth edges and textures; the user's report, 2026-11-29: very pixelated). */
static void preview_tick(void) {
    if (!sine_read) {
        for (unsigned i = 0; i < TMST_SINE_BYTES; i++) sine[i] = psx_mod_read_byte(0x8001e8c4u + i);
        sine_read = 1;
    }
    static int has[2];                           /* the panel's row has a model (a row changed while the worker runs: later) */
    int rests = work_rests();
    for (unsigned s = 0; s < 2; s++) {
        int open = panel[s].open && panel[s].count > 0;
        if (!open || image[s].id != panel[s].id) image[s].w = 0;
        if (!open) has[s] = 0;
        else if (rests && !(has[s] = preview_for(s) != NULL)) image[s].w = 0;
    }
    if (!has[0] && !has[1]) {
        if (picture_shown) { tmst_overlay_hide_picture(); picture_shown = 0; }
        return;
    }
    int x0 = 100000, x1 = -100000, y0 = 100000, y1 = -100000;
    Box b[2];
    for (unsigned s = 0; s < 2; s++) if (has[s]) {
        b[s] = skin_box(s);
        int l = b[s].left + (b[s].w - b[s].img_w) / 2, t = b[s].top + SKIN_IMG_TOP;
        if (l < x0) x0 = l;
        if (l + b[s].img_w > x1) x1 = l + b[s].img_w;
        if (t < y0) y0 = t;
        if (t + b[s].img_h > y1) y1 = t + b[s].img_h;
    }
    int W = x1 - x0, H = y1 - y0;
    float zx = (float)PIC_MAX_W / (float)W, zy = (float)PIC_MAX_H / (float)H;
    if (zx > 4.f) zx = 4.f;
    if (zy > 4.f) zy = 4.f;
    int tw = (int)(W * zx), th = (int)(H * zy);
    if (tw < 1 || th < 1) return;
    memset(picture, 0, sizeof(uint32_t) * (size_t)tw * (size_t)th);
    float aspect = unit_aspect() * zy / zx;      /* a texel's width over its height on the screen */
    int images = 0;
    for (unsigned s = 0; s < 2; s++) {
        if (rests) work.slot[s].on = 0;
        if (!has[s]) continue;
        int l = (int)((b[s].left + (b[s].w - b[s].img_w) / 2 - x0) * zx), t = (int)((b[s].top + SKIN_IMG_TOP - y0) * zy);
        int mw = (int)(b[s].img_w * zx), mh = (int)(b[s].img_h * zy);
        if (l + mw > tw) mw = tw - l;
        if (t + mh > th) mh = th - t;
        if (mw < 1 || mh < 1) continue;
        if (image[s].w) {                        /* of another size while the other panel opens or closes: stretched */
            images++;
            for (int y = 0; y < mh; y++) {
                uint32_t *to = picture + (size_t)(t + y) * tw + l;
                const uint32_t *from = image[s].px + (size_t)(y * image[s].h / mh) * image[s].w;
                if (image[s].w == mw) memcpy(to, from, (size_t)mw * 4);
                else for (int x = 0; x < mw; x++) to[x] = from[x * image[s].w / mw];
            }
        }
        if (!rests) continue;
        if (preview[s].stance && !preview[s].load.due &&
            tmst_t3_chain_pose(&sandbox, preview[s].stance, preview[s].stance_size, (int)(frame % (unsigned)preview[s].frames), &t3_pose))
            t3_last[s] = t3_pose;
        work.slot[s].on = 1; work.slot[s].w = mw; work.slot[s].h = mh; work.slot[s].aspect = aspect;
        work.slot[s].id = panel[s].id; work.slot[s].frame = frame; work.slot[s].pose = t3_last[s];
    }
    if (rests) work_give();
    if (!images) {                               /* just opened: the first one is being drawn */
        if (picture_shown) { tmst_overlay_hide_picture(); picture_shown = 0; }
        return;
    }
    picture_shown = tmst_overlay_show_scaled(picture, tw, th, x0, y0, W, H, TMST_OVERLAY_BORROW | TMST_OVERLAY_ROOM_FOR_HD);
}

static int showing;
static void tick(void) {
    if (!on) return;
    frame++;
    tmst_overlay_vblank();
    if (!psx_mod_game_started()) return;
    unsigned screen = psx_mod_read_word(SCREEN);
    note_fight_human();
    if (screen == MENU) { memset(chosen, 0, sizeof chosen); close_panels(); cpu_dress.valid = due.valid = set_up_drawn = 0; }   /* a new session */
    if (screen == MENU || (screen == VS_SCREEN && !set_up_drawn)) fill_valid[0] = fill_valid[1] = 0;   /* a new team: a new draw */
    continue_tick(screen);
    if (screen == LOADING && last_screen != LOADING) {
        cpu_kept = continuing && cpu_dress.valid;
        if (!continuing && !set_up_drawn) fight_draw = (unsigned)rand() ^ frame * 2654435761u;
        else if (cpu_kept)
            tmst_log("skins: a Continue: the CPU (fighter %u) keeps its costume (costume %u, model %d, skin %d, card %d)", cpu_dress.id,
                     cpu_dress.costume, cpu_dress.variant, cpu_dress.skin, cpu_dress.card);
        continuing = set_up_drawn = 0;
    }
    if (screen == VS_SCREEN && !set_up_drawn) match_draw = (unsigned)rand() ^ frame * 2246822519u;
    last_screen = screen;
    if (screen == LOADING) { fill_draw(); cpu_apply(); keep_costumes(); }
    random_keep();
    cards_tick(screen);
    wear_tick();
    preview_tick();
    int open = panel[0].open || panel[1].open;
    if (open) { tmst_overlay_short_lists(1); tmst_overlay_show_prims(); showing = 1; }
    else if (showing) {
        showing = 0; tmst_overlay_short_lists(0);
        /* Another mod's picture stays, and so does the tournament's grid: its primitives,
         * no picture (hidden, the Team Battle grid's own showed for a few frames). */
        if (!tmst_overlay_visible() && tmst_tournament_grid_state() < 0) tmst_overlay_hide();
    }
}

static void activate(void) {
    on = tmst_guard("tmst.ui.skin-selector", TMST_NEED_ACTIVATION | TMST_NEED_VBLANK | TMST_NEED_HIGH_VRAM);
    if (!on) return;
    tmst_input_add_filter_at(input, TMST_INPUT_ORDER_PICKS);
    if (!tmst_costume_hooked() || !tmst_costume_add_hook(model_hook))
        tmst_log("skins: no model hook in this Expanded: a T3 row keeps the Expanded's model");
    tmst_overlay_set_prims(prims);
    tmst_overlay_prepare();
    tmst_log("skins: on (cross picks through the panel, the outfit gallery closed)");
}

PSX_MOD_CONSTRUCTOR(tmst_register_skins) {
    (void)psx_mod_register_activation_plugin("tmst.ui.skin-selector", activate);
    (void)psx_mod_register_vblank_plugin("tmst.ui.skin-selector", tick);
}
