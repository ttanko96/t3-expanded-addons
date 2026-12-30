/* tmst.costumes.legacy: the Legacy Costume Pack (tmst_legacy.h). */
#include "mod_plugins.h"
#include "tmst_core.h"
#include "tmst_compat.h"
#include "tmst_files.h"
#include "tmst_legacy.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern const char *tekken3_ttt1_asset_root(void) __attribute__((weak));
extern const char *tekken3_guest_key(unsigned id) __attribute__((weak));
extern int tekken3_ttt1_native_model_wanted(unsigned player, unsigned *variant) __attribute__((weak));
#define LOADING_FIGHTERS 0x800ADD5Cu     /* u16 a side: the fighter whose files are loaded */

enum { NATIVES = 21, VARIANTS = 8, FIRST_GUEST = 23, GUESTS = 32 };
/* The Expanded's names of its natives' TTT1 files (src/tekken3_ttt1_mod.c
 * native_models[]); Gon and Dr. B have none. */
static const char *const names[NATIVES] = {"Paul", "Law", "Lei", "King", "Yoshimitsu", "Nina", "Hwoarang", "Xiaoyu",
    "Eddy", "Jin", "Julia", "Kuma", "Bryan", "Heihachi", "Ogre", "Mokujin", "Gunjack", NULL, "Anna", NULL, "Trueogre"};

static int activated, ready;
/* A fighter's costumes: its files' name (a native's "Heihachi", a guest's "Pjack": the
 * Expanded's guest prefix, src/tekken3_ttt1_roster.c describe), costume k's variant
 * (0 none). */
typedef struct { char name[24]; int guest, scanned; signed char slot[TMST_LEGACY_MAX]; } Fighter;
static Fighter natives[NATIVES], guests[GUESTS];
static int natives_scanned;

#ifdef TMST_HAS_STAGE_ENGINE
FILE *__tmst_chain_fopen(const char *path, const char *mode);   /* src/tekken2/tmst_tekken2_stages.c */
static FILE *open_real(const char *path) { return __tmst_chain_fopen(path, "rb"); }
#else
static FILE *open_real(const char *path) { (void)path; return NULL; }
#endif
static int there(const char *path) {
    FILE *f = open_real(path);
    if (f) fclose(f);
    return f != NULL;
}
static void ours(char *out, size_t size, const char *name, int k, const char *ext) {
    char rel[128];
    snprintf(rel, sizeof rel, "workspace/legacy/%s-Legacy-%d.%s", name, k, ext);
    tmst_files_addon(out, size, rel);
}

/* The fighter's costumes: the k-th on the k-th free variant of 5..7 (one the Expanded
 * has no file of: Xiaoyu's P8; a guest's own are P1..P3), as long as costume k's model
 * is there. */
static void scan_fighter(Fighter *f, const char *root) {
    f->scanned = 1;
    int k = 0;
    for (unsigned v = TMST_LEGACY_FIRST_VARIANT; v < VARIANTS && k < TMST_LEGACY_MAX && f->name[0]; v++) {
        char path[4200];
        snprintf(path, sizeof path, "%s/%s-%sTTT1-arcade-P%u.3dm", root, f->name, f->guest ? "" : "Native-", v + 1);
        if (there(path)) continue;                             /* the Expanded's own */
        ours(path, sizeof path, f->name, k + 1, "3dm");
        if (!there(path)) break;
        f->slot[k++] = (signed char)v;
        tmst_log("legacy: %s's LEGACY %d is TTT1 %s %u (file P%u: %s)", f->name, k, f->guest ? "costume" : "variant", v,
                 v + 1, path);
    }
}
static const char *root_now(void) {
    const char *root = tekken3_ttt1_asset_root ? tekken3_ttt1_asset_root() : NULL;
    return root && *root ? root : NULL;
}
static void scan(void) {
    const char *root;
    if (natives_scanned || !(root = root_now())) return;
    natives_scanned = 1;
    int total = 0;
    for (unsigned id = 0; id < NATIVES; id++) {
        if (!names[id]) continue;
        snprintf(natives[id].name, sizeof natives[id].name, "%s", names[id]);
        scan_fighter(&natives[id], root);
        for (int k = 0; k < TMST_LEGACY_MAX; k++) total += natives[id].slot[k] != 0;
    }
    if (!total) tmst_log("legacy: no native's costume made yet (workspace/legacy: the setup's legacy_costumes step)");
}
/* Fighter `id`'s entry: a native's, a guest's (read on its first question, the Expanded's
 * roster built by then; never from inside the Expanded's fopen), NULL another's. */
static Fighter *fighter(unsigned id) {
    if (id < NATIVES) return names[id] && natives_scanned ? &natives[id] : NULL;
    if (id < FIRST_GUEST || id >= FIRST_GUEST + GUESTS || !tekken3_guest_key) return NULL;
    Fighter *f = &guests[id - FIRST_GUEST];
    const char *root = root_now();
    if (!f->scanned && root) {
        const char *key = tekken3_guest_key(id);
        if (!key || !*key) return NULL;
        size_t n = 0;
        for (; key[n] && n < sizeof f->name - 1; n++) {
            char c = key[n], lower = (char)(c >= 'A' && c <= 'Z' ? c - 'A' + 'a' : c);
            f->name[n] = n ? lower : (char)(lower >= 'a' && lower <= 'z' ? lower - 'a' + 'A' : lower);
        }
        f->name[n] = 0;
        f->guest = 1;
        scan_fighter(f, root);
    }
    return f->scanned ? f : NULL;
}

int tmst_legacy_on(void) {
    if (!activated || !ready) return 0;
    static int told;
    if (!tmst_skins_on()) {
        if (!told) { told = 1; tmst_log("legacy: the Skin Selector is off: the Legacy Costume Pack stays off (it needs it)"); }
        return 0;
    }
    scan();
    return 1;
}
int tmst_legacy_variant(unsigned id, int k) {
    if (k < 1 || k > TMST_LEGACY_MAX || !tmst_legacy_on()) return -1;
    Fighter *f = fighter(id);
    return f && f->slot[k - 1] ? f->slot[k - 1] : -1;
}
int tmst_legacy_count(unsigned id) {
    int n = 0;
    while (n < TMST_LEGACY_MAX && tmst_legacy_variant(id, n + 1) >= 0) n++;
    return n;
}
static int costume_of(const Fighter *f, unsigned v) {
    for (int k = 0; f && k < TMST_LEGACY_MAX; k++) if (f->slot[k] && (unsigned)f->slot[k] == v) return k + 1;
    return 0;
}
int tmst_legacy_of_variant(unsigned id, unsigned v) {
    if (v < TMST_LEGACY_FIRST_VARIANT || !tmst_legacy_on()) return 0;
    return costume_of(fighter(id), v);
}

int tmst_legacy_worn(unsigned p, unsigned id) {
    unsigned v = 0;
    if (p > 1 || !tekken3_ttt1_native_model_wanted || psx_mod_read_half(LOADING_FIGHTERS + 2u * p) != id ||
        tekken3_ttt1_native_model_wanted(p, &v) < 0) return 0;
    return tmst_legacy_of_variant(id, v);
}

/* <...>/<Name>-Native-TTT1-arcade-P<6..8>.<ext> (a native's), <...>/<Name>-TTT1-arcade-
 * P<6..8>.<ext> (a guest's): ours, costume k's file of that extension (NULL without it:
 * the Expanded then goes without, as for a costume of its own lacking that file). A
 * guest's only once its entry was read (fighter(): the Skin Selector asks before the
 * Expanded reads the model). */
FILE *tmst_legacy_fopen(const char *path, const char *mode) {
    static const char mark[] = "-TTT1-arcade-P", native[] = "-Native";
    if (!path || !mode || mode[0] != 'r') return NULL;
    const char *at = strstr(path, mark);
    if (!at) return NULL;
    const char *digit = at + sizeof mark - 1, *ext = digit + 1;
    if (*digit < '6' || *digit > '8' || *ext != '.' || !ext[1] || !tmst_legacy_on()) return NULL;
    size_t nl = sizeof native - 1;
    int is_native = (size_t)(at - path) >= nl && !memcmp(at - nl, native, nl);
    const char *end = is_native ? at - nl : at, *base = end;
    while (base > path && base[-1] != '/' && base[-1] != '\\') base--;
    size_t len = (size_t)(end - base);
    Fighter *list = is_native ? natives : guests, *f = NULL;
    unsigned count = is_native ? NATIVES : GUESTS;
    for (unsigned i = 0; i < count && !f; i++)
        if (list[i].scanned && list[i].name[0] && strlen(list[i].name) == len && !memcmp(list[i].name, base, len)) f = &list[i];
    int k = costume_of(f, (unsigned)(*digit - '1'));
    if (!k) return NULL;
    char mine[4200];
    ours(mine, sizeof mine, f->name, k, ext + 1);
    FILE *file = open_real(mine);
    static unsigned char told[NATIVES + GUESTS][TMST_LEGACY_MAX];
    int e = !strcmp(ext + 1, "3dm") ? 0 : !strcmp(ext + 1, "tim") ? 1 : !strcmp(ext + 1, "relocs") ? 2 :
            !strcmp(ext + 1, "face") ? 3 : !strcmp(ext + 1, "acc") ? 4 : 5;
    unsigned at_index = (unsigned)(f - list) + (is_native ? 0u : (unsigned)NATIVES);
    if (!(told[at_index][k - 1] >> e & 1)) {
        told[at_index][k - 1] |= (unsigned char)(1u << e);
        tmst_log("legacy: %s's LEGACY %d: %s %s", f->name, k, file ? "hands over" : "has no", mine);
    }
    return file;
}

/* The Expanded's own draws (the CPU's under CPU COSTUME, the random cell's, the
 * Tournament's and the Skin Selector's lists) see no costume of ours. */
#ifdef TMST_HAS_LEGACY_MODELS
extern int __real_tekken3_ttt1_native_variant_file(unsigned id, unsigned v);
int __wrap_tekken3_ttt1_native_variant_file(unsigned id, unsigned v) {
    if (tmst_legacy_of_variant(id, v)) return 0;
    return __real_tekken3_ttt1_native_variant_file(id, v);
}
#endif

static void activate(void) {
    activated = tmst_guard("tmst.costumes.legacy", TMST_NEED_ACTIVATION);
    if (!activated) return;
#if defined(TMST_HAS_STAGE_ENGINE) && defined(TMST_HAS_LEGACY_MODELS)
    ready = 1;
    tmst_log("legacy: package on (its LEGACY rows need the Skin Selector on too)");
#else
    tmst_log("legacy: this Expanded has no stage engine's fopen or TTT1 variants P6..P8: the pack stays off");
#endif
}

PSX_MOD_CONSTRUCTOR(tmst_register_legacy) {
    (void)psx_mod_register_activation_plugin("tmst.costumes.legacy", activate);
}
