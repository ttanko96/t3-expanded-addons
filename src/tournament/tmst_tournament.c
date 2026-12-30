/* tmst.tournament: the King of Iron Fist Tournament, a mode of its own.
 *
 * TOURNAMENT MODE, the main menu's row under TEKKEN FORCE MODE
 * (src/core/tmst_menu.c), opens the Team Battle grid: the team size prompt is
 * answered for the player (1 against 1), and the grid's lower part shows the
 * five tournaments (src/tournament/tmst_tournament_pools.c): up / down choose,
 * CROSS takes an open one, CIRCLE leaves to the menu. Then the grid is the
 * tournament's: the fighters outside its pool, and its final boss, are grey
 * and refused as the grid refuses a fighter already in the team (the player
 * block's availability mask, ANDed at every pad read, on whichever page L2 /
 * R2 show), and the confirm buttons are swallowed on them; SELECT goes back to
 * the list. The fighter chosen, the bracket is drawn (src/tournament/
 * tmst_bracket.c): 16 fighters, the boss apart.
 *
 * The matches. Each is the Team Battle's 1 against 1, the CPU's member the
 * player's opponent in the bracket: written as the game hands the member to
 * the fighters (0x8004F0E4, chained), the CPU's team size held at 0 until the
 * fight so the Expanded's team draw leaves it alone. Its AI level rises with
 * the round (0x800AE211, within the menu's difficulty); the rounds to win
 * (two, the bosses their own: match_rounds) are written where the Arcade
 * puts GAME OPTION's; each round full life for both. A boss with a second
 * form is a CPU team of two (Kazuya, then Devil). The fight's HUD reads
 * TOURNAMENT MODE, its opening words the tournament's name, its team figures
 * are the Arcade's round lamps. The TEAM BATTLE RESULTS tell who won (never
 * shown: covered, skipped, their music silent); the way back to the grid is
 * driven under the tournament's screens (src/tournament/
 * tmst_tournament_screens.c: the bracket, the next match, CHAMPION or
 * TOURNAMENT OVER), the next fight starting on the player's CROSS.
 *
 * With Unified Character Select on (tmst_unified_select_active), its grid
 * gets the same rule through tmst_unified_select_set_allowed.
 *
 * Progress: tournament.txt beside the memory card
 * (src/tournament/tmst_tournament_progress.c). */
#include "tmst_core.h"
#include "tmst_compat.h"
#include "tmst_ui_font.h"
#include "tmst_overlay.h"
#include "tmst_title_font.h"
#include "tmst_menu.h"
#include "tmst_challenge.h"
#include "tmst_music.h"
#include "tmst_input.h"
#include "tmst_pause.h"
#include "tmst_spu.h"
#include "tmst_bracket.h"
#include "tmst_tournament_pools.h"
#include "tmst_tournament_progress.h"
#include "tmst_tournament_stages.h"
#include "tmst_tournament_art.h"
#include "tmst_tournament_screens.h"
#include "tmst_tournament_story.h"
#include "tmst_tournament_options.h"
#include "tmst_tournament_cine.h"
#include "tmst_tournament_costume.h"
#include "tmst_costume.h"
#include "tmst_files.h"
#include "tmst_legacy.h"
#include "../skins/tmst_skins_rows.h"
#include "cpu_state.h"
#include "mod_plugins.h"
#include "memcard.h"
#include "savestate.h"
#include "psx_sdl.h"
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#ifdef _WIN32
#include <windows.h>
#else
#include <dirent.h>
#include <strings.h>
#endif

/* The Expanded's TTT1 roster (weak: absent without it). */
extern const char *tekken3_guest_key(unsigned id) __attribute__((weak));
extern unsigned tekken3_ttt1_grid_character(unsigned cell) __attribute__((weak));
/* Its DR characters (Expanded 1.6.0, IDs 41..): DR character j of an ID, else
 * -1; a key's ID, -1 for a locked one (shown darkened, never chosen nor drawn). */
extern int tekken3_dr_character(unsigned id) __attribute__((weak));
extern int tekken3_guest_id(const char *key) __attribute__((weak));
extern int tekken3_ttt1_selector_page(void) __attribute__((weak));
/* The Expanded's MOVESET card and the CPU's moves (weak too; the second's
 * result, an int up to 1.6.0, is never read). */
extern int tekken3_native_moves_available(unsigned id) __attribute__((weak));
extern const char *tekken3_native_moves_assign(unsigned slot, unsigned id, unsigned toss) __attribute__((weak));
/* A guest that switches movesets on a button (Unknown). */
extern int tekken3_guest_switches_on_button(unsigned player) __attribute__((weak));
/* A native drawn by its TTT1 model with a triangle (RP) model of its own: R1
 * gives its third costume (src/tekken3_native_moves.c turn_keys; issue #14). */
extern int tekken3_ttt1_native_rp_model(unsigned id) __attribute__((weak));

enum { SCREEN = 0x800ae204, PHASE = 0x800ae224, MODE = 0x800afa88, MENU = 4, GRID = 10, TEAM_BATTLE = 2,
       TEKKEN_FORCE = 8, STOCK_GRID = 0x80022768, THIRD_COSTUMES = 0x80097ef4,
       GRID_BLOCK = 0x800b8d70, BLOCK_STRIDE = 172, B_X = 8, B_Y = 12, B_MASK = 36, B_SIZE = 40, B_COUNT = 44,
       B_CHOICES = 56, SIZE_PROMPT = 1, CHOOSING = 2, EMPTY = 88,
       STOCK = 21, TRUE_OGRE = 20, GUEST_FIRST = 23, GUEST_MAX = 32, KUMA = 11, EDDY = 8, MAX_FIGHTERS = 64, KEY = 24 };
enum { B_SELECT = TMST_PAD_SELECT, B_START = TMST_PAD_START, B_UP = TMST_PAD_UP, B_RIGHT = TMST_PAD_RIGHT,
       B_DOWN = TMST_PAD_DOWN, B_LEFT = TMST_PAD_LEFT, B_L2 = TMST_PAD_L2, B_R2 = TMST_PAD_R2,
       B_TRIANGLE = TMST_PAD_TRIANGLE, B_CIRCLE = TMST_PAD_CIRCLE, B_CROSS = TMST_PAD_CROSS, B_SQUARE = TMST_PAD_SQUARE,
       B_R1 = TMST_PAD_R1, B_FACE = B_TRIANGLE | B_CIRCLE | B_CROSS | B_SQUARE };
enum { VIEW_OFF, VIEW_LIST, VIEW_GRID, VIEW_PICKED };

static const char *const stock_keys[STOCK] = {"paul","law","lei","king","yoshimitsu","nina","hwoarang","xiaoyu",
    "eddy","jin","julia","kuma","bryan","heihachi","ogre","mokujin","gunjack","gon","anna","drb","trueogre"};
/* The bracket's names (DOCTOR B.: the user's, issue #14). */
static const char *const stock_names[STOCK] = {"PAUL PHOENIX","FOREST LAW","LEI WULONG","KING","YOSHIMITSU",
    "NINA WILLIAMS","HWOARANG","LING XIAOYU","EDDY GORDO","JIN KAZAMA","JULIA CHANG","KUMA","BRYAN FURY",
    "HEIHACHI MISHIMA","OGRE","MOKUJIN","GUN JACK","GON","ANNA WILLIAMS","DOCTOR B.","TRUE OGRE"};

static int on;                         /* the feature, at activation */

/* ---- the roster this install has ------------------------------------------- */
typedef struct { char key[KEY]; char name[40]; unsigned id, costume; int dr; } Fighter;
static Fighter roster[MAX_FIGHTERS];
static int roster_n;

/* The guests' full names (the user's list, 2026-11-02); others: their label. */
static const char *const full_names[][2] = {
    {"kazuya", "KAZUYA MISHIMA"}, {"jun", "JUN KAZAMA"}, {"michelle", "MICHELLE CHANG"}, {"baek", "BAEK DOO SAN"},
    {"armorking", "ARMOR KING"}, {"bruce", "BRUCE IRVIN"}, {"kunimitsu", "KUNIMITSU"}, {"jack2", "JACK-2"},
    {"lee", "LEE CHAOLAN"}, {"ganryu", "GANRYU"}, {"pjack", "PROTOTYPE JACK"}, {"devil", "DEVIL"}, {"angel", "ANGEL"},
    {"roger", "ROGER"}, {"alex", "ALEX"}, {"tetsujin", "TETSUJIN"}, {"wang", "WANG JINREI"}, {"unknown", "UNKNOWN"},
    {"tiger", "TIGER JACKSON"}, {"feng", "FENG WEI"}, {"lili", "EMILIE DE ROCHEFORT"}};
static const char *full_name(const char *key) {
    for (size_t i = 0; i < sizeof full_names / sizeof full_names[0]; i++)
        if (!strcasecmp(full_names[i][0], key)) return full_names[i][1];
    return NULL;
}
/* A guest's name: its full name, else <game>/mods/ttt1/<Key>-T3-label.txt (a
 * DR character's <Key>-DR-label.txt, issue #39), whatever the key's case. */
static void guest_label(const char *key, int dr, char *out, size_t size) {
    const char *family = dr ? "DR" : "T3";
    snprintf(out, size, "%s", key);
    if (full_name(key)) { snprintf(out, size, "%s", full_name(key)); return; }
    const char *base = SDL_GetBasePath();
    char dir[4200]; snprintf(dir, sizeof dir, "%smods/ttt1", base ? base : "./");
#if !defined(PSX_SDL3)
    if (base) SDL_free((void *)base);
#endif
    char path[4400] = "";
#ifdef _WIN32
    char pattern[4300]; snprintf(pattern, sizeof pattern, "%s\\%s-%s-label.txt", dir, key, family);
    WIN32_FIND_DATAA fd; HANDLE h = FindFirstFileA(pattern, &fd);       /* case-insensitive on Windows */
    if (h != INVALID_HANDLE_VALUE) { snprintf(path, sizeof path, "%s\\%s", dir, fd.cFileName); FindClose(h); }
#else
    DIR *d = opendir(dir); struct dirent *e;
    char want[96]; snprintf(want, sizeof want, "%s-%s-label.txt", key, family);
    while (d && (e = readdir(d))) if (!strcasecmp(e->d_name, want)) { snprintf(path, sizeof path, "%s/%s", dir, e->d_name); break; }
    if (d) closedir(d);
#endif
    FILE *f = path[0] ? fopen(path, "rb") : NULL;
    if (f) {
        char line[96];
        if (fgets(line, sizeof line, f)) {
            char *s = line; while (isspace((unsigned char)*s)) s++;
            size_t n = strlen(s); while (n && isspace((unsigned char)s[n - 1])) s[--n] = 0;
            if (*s) snprintf(out, size, "%s", s);
        }
        fclose(f);
    }
    for (char *p = out; *p; p++) *p = (char)toupper((unsigned char)*p);
}
static int is_dr(unsigned id) { return tekken3_dr_character && tekken3_dr_character(id) >= 0; }
static void add_fighter(const char *key, const char *name, unsigned id, unsigned costume) {
    if (roster_n >= MAX_FIGHTERS || strlen(key) >= KEY) return;
    Fighter *f = &roster[roster_n++];
    snprintf(f->key, KEY, "%s", key); snprintf(f->name, sizeof f->name, "%s", name); f->id = id; f->costume = costume;
    f->dr = is_dr(id);
}
/* The stock fighters, Panda (Kuma's second costume) and Tiger (Eddy's third),
 * the Expanded's guests: read once, when the grid first opens (the guests'
 * roster is made at the game's start). */
static void build_roster(void) {
    if (roster_n) return;
    for (unsigned id = 0; id < STOCK; id++) {
        add_fighter(stock_keys[id], stock_names[id], id, 0);
        art_register_face(stock_keys[id], (int)id, 0);
    }
    add_fighter("panda", "PANDA", KUMA, 1);
    add_fighter("tiger", full_name("tiger"), EDDY, 2);
    for (unsigned id = GUEST_FIRST; tekken3_guest_key && id < GUEST_FIRST + GUEST_MAX; id++) {
        const char *key = tekken3_guest_key(id);
        if (!key) break;
        /* A DR character only as its DR page lets choose it: a locked one (not
         * finished) never (issue #39). */
        if (is_dr(id) && (!tekken3_guest_id || tekken3_guest_id(key) < 0)) continue;
        char name[40]; guest_label(key, is_dr(id), name, sizeof name);
        add_fighter(key, name, id, 0);
        art_register_face(key, -1, is_dr(id));
    }
    art_register_face("panda", -1, 0); art_register_face("tiger", -1, 0);
    int dr = 0;
    for (int i = 0; i < roster_n; i++) dr += roster[i].dr;
    tmst_log("tournament: %d fighters in the roster, %d of them DR (the Free Tournament's only)", roster_n, dr);
}
static int roster_find(const char *key) {
    for (int i = 0; key && i < roster_n; i++) if (!strcmp(roster[i].key, key)) return i;
    return -1;
}
static const char *stock_key(unsigned id) {
    if (id < STOCK) return stock_keys[id];
    return id >= GUEST_FIRST && tekken3_guest_key ? tekken3_guest_key(id) : NULL;
}

/* ---- the tournaments ---------------------------------------------------------- */
static TmstProgress progress;
static char progress_file[4200];
static void progress_path(void) {
    const char *card = NULL;
    progress_file[0] = 0;
    const char *test = getenv("TMST_TOURNAMENT_PROGRESS");          /* a test's own file */
    if (test && *test) { snprintf(progress_file, sizeof progress_file, "%s", test); return; }
    if (memcard_debug_info(0, &card, NULL, NULL, NULL) || !card || !*card) return;
    const char *slash = strrchr(card, '/'), *back = strrchr(card, '\\');
    if (back && (!slash || back > slash)) slash = back;
    int n = slash ? (int)(slash - card) : 1;
    snprintf(progress_file, sizeof progress_file, "%.*s/tournament.txt", n, slash ? card : ".");
}

/* Fighter i in tournament t: a DR character only where the tournament takes
 * them, the Free Tournament (issue #39). */
static int in_tourney(int t, int i) {
    const TmstTourney *d = tmst_tourney(t);
    return i >= 0 && i < roster_n && tmst_tourney_has(t, roster[i].key) && (!roster[i].dr || d->dr);
}
/* A tournament's fighters in this install (roster indices; the boss's second
 * form never in the bracket), its boss's index (-1 drawn at the start, -2
 * missing). Returns how many. */
static int pool_of(int t, int *pool, int *boss) {
    const TmstTourney *d = tmst_tourney(t);
    int n = 0;
    for (int i = 0; i < roster_n; i++)
        if (in_tourney(t, i) && !(d->boss2 && !strcmp(d->boss2, roster[i].key))) pool[n++] = i;
    *boss = d->boss ? roster_find(d->boss) : -1;
    if (d->boss && *boss < 0) *boss = -2;
    return n;
}
/* Playable here: its boss there and 15 others besides the player. */
static int playable(int t) {
    int pool[MAX_FIGHTERS], boss, n = pool_of(t, pool, &boss);
    return boss != -2 && n - (boss >= 0) - 1 >= TMST_BRACKET_SLOTS - 1;
}
/* A key in tournament t that the player may take (the boss and its second
 * form are not). */
static int allowed_key(int t, const char *key) {
    const TmstTourney *d = tmst_tourney(t);
    return key && in_tourney(t, roster_find(key)) && !(d->boss && !strcmp(d->boss, key)) &&
           !(d->boss2 && !strcmp(d->boss2, key));
}
/* A grid cell's fighter (any costume): allowed when one of its identities is. */
static int allowed_id(int t, unsigned id) {
    if (allowed_key(t, stock_key(id))) return 1;
    if (id == KUMA) return allowed_key(t, "panda");
    if (id == EDDY) return allowed_key(t, "tiger");
    return 0;
}
/* The identity a pick is in this tournament: Kuma's second costume is Panda,
 * Eddy's third Tiger, where the tournament has them apart. */
static const char *pick_key(int t, unsigned id, unsigned costume) {
    const char *key = stock_key(id);
    if (id == KUMA && (costume == 1 || !allowed_key(t, key)) && allowed_key(t, "panda")) return "panda";
    if (id == EDDY && (costume == 2 || !allowed_key(t, key)) && allowed_key(t, "tiger")) return "tiger";
    return key;
}

/* ---- the screen ---------------------------------------------------------------- */
static struct {
    int pending, active, view, exiting;
    int armed;                                /* the buttons released since the view changed */
    int sel;                                  /* the list's row */
    int tourney;                              /* the tournament being played */
    unsigned frames, left_at;
    uint16_t previous;
    unsigned version;
} tm;
static TmstBracket bracket, run_bracket;    /* run_bracket: as drawn, for Challenge Mode's RETRY */
static int menu_row = -1, release_wait;
static int tournament_row = -1, challenge_row = -1, challenge;
static int tournament_on, challenge_on;     /* the two features, at activation; `on`: either */

static int team_grid(void) { return psx_mod_read_word(SCREEN) == GRID && psx_mod_read_word(MODE) == TEAM_BATTLE; }
static uint32_t block(int p) { return GRID_BLOCK + (uint32_t)p * BLOCK_STRIDE; }
static unsigned grid_character(unsigned cell) {
    if (tekken3_ttt1_grid_character) return tekken3_ttt1_grid_character(cell);
    return cell < 22 ? psx_mod_read_byte(STOCK_GRID + cell * 6 + 4) / 4 : 22;
}
static unsigned cursor_fighter(void) {
    unsigned x = psx_mod_read_word(block(0) + B_X), y = psx_mod_read_word(block(0) + B_Y);
    return x < 7 && y < 6 ? grid_character(y * 7 + x) : 0xffff;
}

static void begin(void) {
    challenge = 0; menu_row = tournament_row;
    tm.pending = 1; tm.active = 0; tm.exiting = 0;
    tmst_log("tournament: chosen in the main menu");
}
static void exit_to_menu(void) {
    tm.exiting = 1; tm.version++;
    if (menu_row >= 0) tmst_menu_select_next_time(menu_row);
    tmst_log("tournament: back to the main menu");
}
static int unified_allowed(unsigned id, unsigned costume) { (void)costume; return allowed_id(tm.tourney, id); }
static int unified(void) { return tmst_unified_select_active && tmst_unified_select_active(); }

/* The grid's availability, the tournament's way: the fighters of the page
 * on screen outside its pool lose their bit (the game greys and refuses
 * them). Bits of the other page are left as the Expanded set them. */
static void restrict_grid(int t) {
    if (unified()) return;
    uint32_t b = block(0), mask = psx_mod_read_word(b + B_MASK), keep = mask;
    int page = tekken3_ttt1_selector_page ? tekken3_ttt1_selector_page() : 0;
    if (page == 1 || page == 2) {
        /* The Tag page's guests, the DR page's characters (their bits share
         * Jin..True Ogre's there, issue #39): each page its own. */
        for (unsigned id = GUEST_FIRST; tekken3_guest_key && id < GUEST_FIRST + GUEST_MAX && tekken3_guest_key(id); id++)
            if (is_dr(id) == (page == 2) && !allowed_id(t, id)) mask &= ~(1u << (id & 31));
    } else {
        for (unsigned id = 0; id < STOCK; id++) if (!allowed_id(t, id)) mask &= ~(1u << id);
    }
    if (mask != keep) psx_mod_write_word(b + B_MASK, mask);
}

static int t1_order[TMST_T1_STAGES];        /* the Tekken 1 Tournament's stages, this run's order */
static int start_bracket(unsigned id, unsigned costume) {
    int t = tm.tourney, pool[MAX_FIGHTERS], boss, n = pool_of(t, pool, &boss);
    int player = roster_find(pick_key(t, id, costume));
    if (player < 0) { tmst_log("tournament: the pick (ID %u, costume %u) is not in the roster", id, costume); return 0; }
    uint32_t seed = (uint32_t)time(NULL) ^ (tm.frames * 2654435761u) ^ (uint32_t)player << 16;
    if (boss < 0) {                                       /* the Free Tournament: a boss drawn, never the player */
        TmstBracket draw = {.rng = seed | 1};
        do boss = pool[tmst_bracket_draw(&draw, (unsigned)n)]; while (boss == player);
        seed = draw.rng;
    }
    if (!tmst_bracket_new(&bracket, player, boss, pool, n, seed)) {
        tmst_log("tournament: %s has too few fighters here", tmst_tourney(t)->name); return 0;
    }
    /* The Tekken 1 Tournament's stages, a run's order (tmst_tournament_stages.h). */
    tmst_t1_stage_order(seed ^ 0x5bd1e995u, t1_order);
    tmst_log("tournament: %s, %s against the field, %s waits in the Grand Final", tmst_tourney(t)->name,
             roster[player].name, roster[boss].name);
    for (int s = 0; s < TMST_BRACKET_SLOTS; s += 2)
        tmst_log("tournament:   %-2d %s vs %s", s / 2 + 1, roster[bracket.slot[s]].name, roster[bracket.slot[s + 1]].name);
    return 1;
}

/* ---- the matches ------------------------------------------------------------------ */
/* The teams (0x800AFA88 + 89, 13 bytes a player: the members, +9 the members
 * lost, +12 the size), the fighters' IDs and costumes, the CPU's AI level
 * (the stage of the difficulty table, 0..9: Team Battle's own is 9), the
 * fighters' records (the rounds won at +0x44, life 16.16 at +0x3F4, its
 * maximum at +0x3F8), the fight's rounds to win less one. */
enum { TEAMS = 0x800afae1, TEAM_STRIDE = 13, T_LOST = 9, T_SIZE = 12, FIGHTERS = 0x800add5c, COSTUMES = 0x800add98,
       AI_LEVEL = 0x800ae211, DIFFICULTY = 0x800ae208, ROUNDS = 0x800afaa8,
       RECORD = 0x800a9228, RECORD_STRIDE = 0x188c, ROUNDS_WON = 0x44, LIFE = 0x3f4, LIFE_MAX = 0x3f8,
       FIGHT = 8, LOADING = 11, RESULTS = 12, TITLE = 16, BOOT_LOADING = 1, AFTER_FIGHT = 18, ROUND_SETTLE = 60, ATTRACT = 6, RESULTS_READS = 2,
       CPU_MEMBER_RETURN = 0x800b0a7c };
enum { FLOW_NONE, FLOW_MATCH, FLOW_BETWEEN };             /* a match to fight; the way back to the next */
enum { NEXT_MATCH, ELIMINATED, CHAMPION, QUIT, CHOOSE_SIDE };   /* CHOOSE_SIDE: Challenge Mode's next fixed duel */
enum { STEP_SETTLE, STEP_PAGE, STEP_CURSOR, STEP_COSTUME, STEP_CARD };
/* The cover's screens: the story (T1, T2, T3), the opening draw, the round's winners going up, the
 * wait for START (and the question to leave), the zoom onto the next match,
 * the match view (the loading screen), the champion's or the end's. */
enum { SCR_NONE, SCR_DRAW, SCR_RESULT, SCR_WAIT, SCR_ASK, SCR_ZOOM, SCR_MATCH, SCR_END, SCR_STORY };
enum { STORY_SPEED_NUM = 3, STORY_SPEED_DEN = 10 };      /* the story's text, pixels a frame */
enum { DRAW_STEP = 6, RESULT_WAIT = 30, RESULT_MOVE = 48, ZOOM_FRAMES = 30, ZOOM_MAX = 190, MATCH_HOLD = 90,
       CHALLENGE_GUARD = 30 };
static const unsigned char round_level[TMST_BRACKET_ROUNDS] = {1, 3, 5, 7, 9};
static const char *const round_names[TMST_BRACKET_ROUNDS] = {"FIRST ROUND", "QUARTER FINAL", "SEMI FINAL", "FINAL",
                                                             "GRAND FINAL"};
static const uint16_t costume_button[4] = {B_SQUARE, B_CROSS, B_TRIANGLE, B_CIRCLE};
static struct {
    int flow, outcome;
    int match, opponent;                      /* the bracket's match, the opponent's roster index */
    int second, member;                       /* the boss's second form (-1 none), the CPU member placed */
    unsigned pick;                            /* the player's fighter, ID * 4 + costume */
    uint16_t key;                             /* the button that picked it (issue #14), 0 not known */
    int life_set, size_held, ai_saved, ai_was;    /* life_set: the fight begun (both lives full) */
    int fight_over;                           /* the fight's end seen (covered from there) */
    int cover, confirmed;                     /* the black cover up; START pressed on it */
    int stalled; unsigned watch_key, watch_since;   /* the cover lifted: nothing moved under it */
    int step, tries; unsigned step_at;        /* the grid, picked for the player */
    uint16_t hold, previous;                  /* the buttons pressed for the player; the last read */
    int scr; unsigned scr_at;                 /* the cover's screen, since when */
    int story_done;                           /* the story's text at its end (CROSS starts the draw) */
    uint32_t shown, fresh;                    /* matches drawn decided; decided this round (going up) */
    int loading_seen;                         /* this match's loading screen came */
    int loading_vs; unsigned loading_at;      /* its VS picture drawn (the grid's last lists before), since when */
    int loading_ok; unsigned loading_vs_at;   /* its portraits checked (vs_portraits_good) or given up on; since when drawn */
    unsigned rounds_won, round_end;           /* both fighters' rounds won; the frame a round ended, 0 none */
    int want, want_now, card_now;             /* the MOVESET card (moves_count's choices, 0 Tekken 3's): the player's
                                               * choice; where the Expanded's card stands; where it is turned to */
    int unlocked;                             /* the tournament the win opened, -1 none */
} mt = {.match = -1, .opponent = -1, .second = -1, .unlocked = -1};

static const char *fighter_name(int i) { return i >= 0 && i < roster_n ? roster[i].name : "?"; }
static const char *fighter_key(int i) { return i >= 0 && i < roster_n ? roster[i].key : ""; }
/* On the screens the player is the costume picked: Kuma's second is Panda,
 * Eddy's third Tiger, also in a tournament that has them as one fighter. */
static int player_alt(void) {
    unsigned id = mt.pick >> 2, costume = mt.pick & 3;
    return id == KUMA && costume == 1 ? 1 : id == EDDY && costume == 2 ? 2 : 0;
}
static const char *screen_key(int i) {
    if (i >= 0 && i == bracket.player && player_alt()) return player_alt() == 1 ? "panda" : "tiger";
    return fighter_key(i);
}
static const char *screen_name(int i) {             /* Tiger by his full name, as the roster's (issue #14) */
    if (i >= 0 && i == bracket.player && player_alt()) return player_alt() == 1 ? "PANDA" : full_name("tiger");
    return fighter_name(i);
}
static const ScreenRoster screen_roster = {screen_key, screen_name};
extern int tmst_fixed_stage_ready(int kind, int stage) __attribute__((weak));     /* src/tekken2/tmst_tekken2_stages.c */
static int challenge_read;                          /* the Challenge's save read since the start */
/* Whether a BONUS stage (its number) is unlocked, for the STAGE line. The save
 * is read on the first call unless CHALLENGE MODE has read it; it then follows the runs. */
int tmst_bonus_stage_open(int stage) {
    if (!challenge_read) {
        progress_path();
        if (!progress_file[0]) return 0;            /* no card yet: asked again */
        challenge_open(progress_file);
        challenge_read = 1;
    }
    return challenge_stage_open(stage);
}
static void begin_challenge(void) {
    if (challenge && mt.flow == FLOW_BETWEEN) return; /* Automatic return through MENU. */
    challenge = 1; menu_row = challenge_row;
    tm.pending = 1; tm.active = 0; tm.exiting = 0;
    progress_path();
    challenge_roster(roster_find);
    challenge_stages(tmst_fixed_stage_ready);
    challenge_open(progress_file);
    challenge_read = progress_file[0] != 0;
}
/* The mode's copy of GAME OPTION's difficulty: a Challenge's own for its
 * fight, the player's back after it. */
static int difficulty_was = -1;
static void hold_difficulty(int own) {
    if (own < 0) {
        if (difficulty_was >= 0) psx_mod_write_half(DIFFICULTY, (uint16_t)difficulty_was);
        difficulty_was = -1;
        return;
    }
    int now = psx_mod_read_half(DIFFICULTY);
    if (difficulty_was < 0) difficulty_was = now;
    if (now != own) psx_mod_write_half(DIFFICULTY, (uint16_t)own);
}
static void restore_ai_level(void) {
    hold_difficulty(-1);
    if (mt.ai_saved) psx_mod_write_byte(AI_LEVEL, (uint8_t)mt.ai_was);
    mt.ai_saved = 0;
}
static void end_tournament(const char *why) {
    if (mt.flow != FLOW_NONE) tmst_log("tournament: over (%s)", why);
    restore_ai_level();
    mt.flow = FLOW_NONE; mt.cover = 0; mt.stalled = 0; mt.hold = 0; mt.match = mt.opponent = -1;
    tmst_overlay_backdrop(0, 0);
}
/* The CPU's level for the match: its round's, a Gauntlet's own. */
static unsigned match_level(void) {
    int own = challenge ? challenge_level() : 0;
    return own ? (unsigned)own : round_level[tmst_bracket_round(mt.match)];
}
static void intro_new_match(void);
static void arm_match(void) {
    intro_new_match();
    mt.match = tmst_bracket_player_match(&bracket);
    mt.opponent = tmst_bracket_opponent(&bracket);
    if (challenge) mt.opponent = challenge_opponent(mt.opponent);
    if (mt.match < 0 || mt.opponent < 0) { end_tournament("no match left"); return; }
    mt.flow = FLOW_MATCH; mt.life_set = 0; mt.fight_over = 0; mt.stalled = 0; mt.loading_seen = 0;
    /* Left from the pause (RESET), the main menu comes back on our row, not
     * TEAM BATTLE's (issue #14). */
    if (menu_row >= 0) tmst_menu_select_next_time(menu_row);
    mt.loading_vs = 0; mt.loading_ok = 0; mt.loading_vs_at = 0; mt.loading_at = 0; mt.round_end = 0; mt.member = 0;
    const TmstTourney *d = tmst_tourney(tm.tourney);
    mt.second = mt.match == TMST_GRAND_FINAL && d->boss2 ? roster_find(d->boss2) : -1;
    int r = tmst_bracket_round(mt.match);
    tmst_log("tournament: match %d, %s: %s vs %s (AI level %u)", mt.match + 1, round_names[r],
             fighter_name(bracket.player), fighter_name(mt.opponent), match_level());
}

/* The CPU's members: the opponent, and in the Grand Final of a boss with a
 * second form that form too (Kazuya, then Devil: a team of two, a round
 * each). */
static int team_size(void) { return mt.second >= 0 ? 2 : 1; }
/* The rounds to win, less one (the fight's 0x800AFAA8): two (the user's
 * choice, not GAME OPTION's FIGHT COUNT); a boss with a second form a round
 * each, Unknown (who heals) one, the Free Tournament's drawn boss three. */
static unsigned match_rounds(void) {
    if (challenge || team_size() > 1) return 0;
    if (mt.match == TMST_GRAND_FINAL && tm.tourney == TMST_TOURNEY_TTT) return 0;
    if (mt.match == TMST_GRAND_FINAL && tm.tourney == TMST_TOURNEY_FREE) return 2;
    return 1;
}
static const Fighter *member_fighter(int i) { return &roster[i && mt.second >= 0 ? mt.second : mt.opponent]; }
/* The opponents in the player's costume (the user's request, 2026-11-20;
 * tmst_tournament_costume.h): the button that picked the player's fighter
 * (issue #14's key; without one the pick's costume), as a TMST_KEY_. */
extern int tekken3_ttt1_native_variant_file(unsigned id, unsigned v) __attribute__((weak));
extern unsigned tekken3_guest_costume_files(unsigned id) __attribute__((weak));
static int player_key(void) {
    uint16_t k = mt.key;
    if (k & B_R1) return TMST_KEY_R1;
    if (k & B_TRIANGLE) return TMST_KEY_TRIANGLE;
    if (k & B_CIRCLE) return TMST_KEY_CIRCLE;
    if (k & B_CROSS) return TMST_KEY_CROSS;
    if (k & B_SQUARE) return TMST_KEY_SQUARE;
    unsigned c = mt.pick & 3;
    return c == 1 ? TMST_KEY_CROSS : c == 2 ? TMST_KEY_R1 : TMST_KEY_SQUARE;
}
static int native_has(unsigned v, void *ctx) {
    return tekken3_ttt1_native_variant_file && tekken3_ttt1_native_variant_file(*(const unsigned *)ctx, v);
}
/* An opponent's skins (the Skin Selector's EXTRA, F5): the Expanded's of its
 * ID, none for Panda and Tiger (fighters of their own here). */
static int opponent_extras(const Fighter *f, int *skins, unsigned *costumes) {
    if (f->id >= STOCK || !strcmp(f->key, "panda") || !strcmp(f->key, "tiger")) return 0;
    return tmst_skins_extras(f->id, skins, costumes, TMST_SKIN_EXTRAS_MAX);
}
/* The Legacy Costume Pack on: a boss's own costume in its tournament
 * (tmst_costume_boss, issue #42), over the player's category or key. 0: none,
 * or its Legacy files are not there (dressed as the other opponents). */
static int boss_costume(const Fighter *f, TmstCostume *c) {
    unsigned id = f->id;
    int cat, number;
    if (!tmst_costume_boss(tm.tourney, f->key, &cat, &number) || !tmst_legacy_on()) return 0;
    if (cat == TMST_CAT_LEGACY) {
        int v = tmst_legacy_variant(id, number);
        if (v < 0) return 0;
        *c = (TmstCostume){v, 0, 0, -1};
    } else if (id < STOCK)
        *c = tmst_costume_native_cat(cat, number, f->key, native_has, &id, (int)(psx_mod_read_word(THIRD_COSTUMES) >> id & 1), 0, 0);
    else *c = tmst_costume_guest_cat(cat, number, tekken3_guest_costume_files ? tekken3_guest_costume_files(id) : 1u, 0, 0);
    return 1;
}
/* A challenge's row of the Skin Selector on a fighter. A Legacy costume that is
 * not there (the pack off): T3 P1, a guest's first. */
static TmstCostume challenge_costume(const Fighter *f, int cat, int number) {
    unsigned id = f->id;
    if (cat == TMST_CAT_LEGACY) {
        int v = tmst_legacy_variant(id, number);
        if (v >= 0) return (TmstCostume){v, 0, 0, -1};
        cat = TMST_CAT_T3; number = 1;
    }
    return tmst_costume_row(cat, number, f->key, id >= STOCK, native_has, &id,
                            tekken3_guest_costume_files ? tekken3_guest_costume_files(id) : 1u);
}
/* A Mission's rival in its own clothes, whatever the player wears. 0: none set. */
static int mission_costume(const Fighter *f, TmstCostume *c) {
    int cat, number;
    if (!challenge || !challenge_dress(&cat, &number)) return 0;
    *c = challenge_costume(f, cat, number);
    return 1;
}
/* A LEGACY DUEL's first fighter (slot 0, whoever plays him) in his own clothes,
 * over any earlier pick on the Skin Selector's panel. 0: not him. */
static int duel_costume(unsigned slot, unsigned id, TmstCostume *c) {
    int cat, number;
    if (!on || !challenge || slot || mt.flow == FLOW_NONE || !challenge_player() || !challenge_wear(&cat, &number)) return 0;
    int i = roster_find(challenge_player());
    if (i < 0 || roster[i].id != id) return 0;
    *c = challenge_costume(&roster[i], cat, number);
    return 1;
}
int tmst_tournament_dresses(unsigned slot, unsigned id) {
    TmstCostume c;
    return duel_costume(slot, id, &c);
}
/* An opponent's TTT1 model (a native's; -1 none) and game costume; *skin
 * (may be NULL) its skin, -1 none. */
static TmstCostume opponent_costume_skin(const Fighter *f, int *skin) {
    unsigned id = f->id;
    TmstCostume own;
    if (skin) *skin = -1;
    if (mission_costume(f, &own) || boss_costume(f, &own)) return own;
    /* CPU COSTUME = RANDOM (the user's request, 2026-12-13), the Free Tournament alone: one of
     * all of the opponent's rows, drawn for the match (this run's seed: another run, another
     * draw); Panda and Tiger (fighters of their own here) as before. */
    if (tm.tourney == TMST_TOURNEY_FREE && tmst_skins_cpu_random() && strcmp(f->key, "panda") && strcmp(f->key, "tiger")) {
        static unsigned seed;
        if (!seed) seed = ((unsigned)rand() * 2246822519u) ^ (unsigned)time(NULL) ^ 1u;
        unsigned costume, draw = ((unsigned)(mt.match + 1) * 2654435761u) ^ (id * 40503u) ^ seed;
        int variant, drawn_skin, ps1;
        if (tmst_skins_random_costume(id, draw, &costume, &variant, &drawn_skin, &ps1)) {
            TmstCostume c = {variant, costume, ps1, -1};
            if (skin) *skin = drawn_skin;
            return c;
        }
    }
    /* The Skin Selector on: the player's category (the panel's row), not the key. */
    int cat, number;
    if (tmst_skins_on() && tmst_skins_choice(0, mt.pick >> 2, &cat, &number)) {
        if (id < STOCK) {
            int skins[TMST_SKIN_EXTRAS_MAX]; unsigned costumes[TMST_SKIN_EXTRAS_MAX];
            int extras = cat == TMST_CAT_EXTRA ? opponent_extras(f, skins, costumes) : 0;
            /* The Legacy Costume Pack's (Panda and Tiger, fighters of their own here: none). */
            if (cat == TMST_CAT_LEGACY && strcmp(f->key, "panda") && strcmp(f->key, "tiger")) extras = tmst_legacy_count(id);
            /* the draw kept for the match: one extra a fighter and match */
            unsigned draw = ((unsigned)(mt.match + 1) * 2654435761u) ^ (id * 40503u);
            TmstCostume c = tmst_costume_native_cat(cat, number, f->key, native_has, &id,
                                                    (int)(psx_mod_read_word(THIRD_COSTUMES) >> id & 1), extras, draw >> 8);
            if (cat == TMST_CAT_LEGACY && c.extra >= 0 && c.extra < extras) {   /* its costume's own TTT1 variant */
                c.variant = tmst_legacy_variant(id, c.extra + 1); c.costume = 0; c.ps1 = 0; c.extra = -1;
                return c;
            }
            if (c.extra >= 0 && c.extra < extras) {          /* its skin, over its costume, on the PS1 model */
                c.costume = costumes[c.extra]; c.ps1 = 1;
                if (skin) *skin = skins[c.extra];
            }
            return c;
        }
        /* A guest's Legacy costumes (P.Jack's, 2026-12-01): one drawn for the match, its own
         * files (costume 5..7, in `variant`; the game's costume stays its P1). */
        int legacies = cat == TMST_CAT_LEGACY ? tmst_legacy_count(id) : 0;
        unsigned draw = ((unsigned)(mt.match + 1) * 2654435761u) ^ (id * 40503u);
        TmstCostume c = tmst_costume_guest_cat(cat, number, tekken3_guest_costume_files ? tekken3_guest_costume_files(id) : 1u,
                                               legacies, draw >> 8);
        if (c.extra >= 0 && c.extra < legacies) c.variant = tmst_legacy_variant(id, c.extra + 1);
        c.extra = -1;
        return c;
    }
    if (id < STOCK)
        return tmst_costume_native(player_key(), f->key, native_has, &id, (int)(psx_mod_read_word(THIRD_COSTUMES) >> id & 1));
    return tmst_costume_guest(player_key(), tekken3_guest_costume_files ? tekken3_guest_costume_files(id) : 1u);
}
static TmstCostume opponent_costume(const Fighter *f) { return opponent_costume_skin(f, NULL); }
static unsigned member_costume(const Fighter *f) { return opponent_costume(f).costume; }
/* The member due: the first, or (a team of two) the next once one is lost. */
static int member_due(void) {
    int due = psx_mod_read_byte(TEAMS + TEAM_STRIDE + T_LOST);
    return due >= team_size() ? team_size() - 1 : due;
}
/* The fight's stage (tmst_core.h): the CPU's member due, its home in this
 * tournament (src/tournament/tmst_tournament_stages.c). School: the game's
 * own record for its ID and costume names the school arena (Xiaoyu's,
 * Jin's school outfit; 0x80097D40 + (ID * 4 + costume) * 4, arena at +10). */
enum { RECORDS = 0x80097d40, RECORD_ARENA = 10, SCHOOL_ARENA = 7, ARENA = 0x800adc84, ARENA_COPY = 0x800afaa2 };
extern int tmst_tekken1_stages_ready(void) __attribute__((weak));     /* src/tekken2/tmst_tekken2_stages.c */
extern int tmst_fixed_stage_ready(int kind, int stage) __attribute__((weak));     /* the same */
enum { JIN_ARENA = 8 };
static int due_stage(const Fighter *f, int *stage, int *school) {
    *school = 0;
    int fixed = challenge ? challenge_stage(stage) : TMST_TSTAGE_NONE;     /* a Mission's own */
    if (fixed != TMST_TSTAGE_NONE) {
        /* Its stage switched off, or not made here: Jin's Tekken 3 stage (the user, 2026-12-27). */
        if (fixed != TMST_TSTAGE_T3 && !(tmst_fixed_stage_ready && tmst_fixed_stage_ready(fixed, *stage))) {
            *stage = JIN_ARENA;
            return TMST_TSTAGE_T3;
        }
        return fixed;
    }
    if (f->id < STOCK) {
        /* The costume it wears (the player's button's), not the roster's:
         * Xiaoyu's and Jin's third (R1, Start) is the school's. */
        uint32_t record = psx_mod_read_word(RECORDS + (f->id * 4 + member_costume(f)) * 4);
        *school = record >> 24 == 0x80 && psx_mod_read_byte(record + RECORD_ARENA) == SCHOOL_ARENA;
    }
    /* The Tekken 1 Tournament on Tekken 1's stages (Tekken 1 Stages', its
     * part on): this run's order, a stage a match (the player's k-th the
     * order's k-th); Heihachi his Tekken 2 Pagoda. Without them its Tekken 2 list. */
    if (tm.tourney == TMST_TOURNEY_T1 && tmst_tekken1_stages_ready && tmst_tekken1_stages_ready() && mt.match >= 0)
        return tmst_t1_tourney_stage(f->key, t1_order[tmst_bracket_round(mt.match) % TMST_T1_STAGES], stage);
    return tmst_tourney_stage(tm.tourney, f->key, *school, stage);
}
static int in_match(void) {
    return on && mt.flow == FLOW_MATCH && mt.opponent >= 0 && psx_mod_read_word(MODE) == TEAM_BATTLE;
}
/* tmst_core.h: the skin the match's opponent `id` wears (the player's EXTRA). */
int tmst_tournament_skin(unsigned id) {
    if (!in_match()) return -1;
    for (int i = 0; i < team_size(); i++) {
        const Fighter *f = member_fighter(i);
        if (f->id != id) continue;
        int skin;
        opponent_costume_skin(f, &skin);
        return skin;
    }
    return -1;
}
/* Tekken 3's Arcade piece for its Console XA "xa-NN" (issue #9): the game's
 * music table (0x80024FD0, 32 entries of two bytes: Console, Arcade; 0x80 a
 * CD track), the entry whose Console byte it is, its Arcade byte; as the
 * Jukebox's find_default, a CD track stays in t3-console. NULL none. */
static const char *t3_arcade_piece(const char *console, const char **cat) {
    static char name[16];
    unsigned xa;
    if (!console || sscanf(console, "xa-%u", &xa) != 1) return NULL;
    for (unsigned n = 0; n < 32; n++) {
        if (psx_mod_read_byte(0x80024fd0u + n * 4) != xa) continue;
        unsigned b = psx_mod_read_byte(0x80024fd0u + n * 4 + 2);
        if (b & 0x80) { snprintf(name, sizeof name, "cd-track-%u", b & 0x7f); *cat = "t3-console"; }
        else { snprintf(name, sizeof name, "xa-%02u", b); *cat = "t3-arcade"; }
        return name;
    }
    return NULL;
}
/* The fight's music (tmst_core.h): the CPU's member due, its piece in this
 * tournament (src/tournament/tmst_tournament_stages.c) in the version of the
 * fight's music (issue #9: GAME OPTION's BGM SELECT, RANDOM's draw included;
 * SILENT: the game starts no music, the Jukebox none either); the Jukebox
 * plays it. */
int tmst_tournament_fight_music(const char **key, const char **cat, const char **name) {
    if (!in_match()) return 0;
    const Fighter *f = member_fighter(member_due());
    int stage, school, kind = due_stage(f, &stage, &school), arcade = tmst_music_version() == TMST_MUSIC_ARCADE;
    *key = f->key;
    int own;
    *name = challenge && challenge_stage(&own) ? tmst_stage_own_music(f->key, kind, stage, arcade, cat)
                                               : tmst_tourney_music(tm.tourney, f->key, kind, stage, arcade, cat);
    if (arcade && *name && *cat && !strcmp(*cat, "t3-console")) {
        const char *a = t3_arcade_piece(*name, cat);
        if (a) *name = a;
        else tmst_log("tournament: no Arcade piece for %s, the Console's plays", *name);
    }
    return *name != NULL;
}
int tmst_tournament_fight_stage(unsigned mode, int *stage) {
    *stage = -1;
    if (!in_match() || mode != TEAM_BATTLE) return TMST_TSTAGE_NONE;
    const Fighter *f = member_fighter(member_due());
    int school, kind = due_stage(f, stage, &school);
    static const char *const kinds[] = {"none", "Tekken 2", "Tekken 3", "Tekken Tag", "Tekken 1", "Bonus"};
    tmst_log("tournament: %s's stage in %s: %s %d%s", f->name, tmst_tourney(tm.tourney)->name, kinds[kind], *stage,
             school ? " (school)" : "");
    return kind;
}
/* Member i on: in the fighters' IDs and costumes, its moves (a native's,
 * the CPU MOVESET row's). */
static void member_on(int i) {
    const Fighter *f = member_fighter(i);
    psx_mod_write_half(FIGHTERS + 2, (uint16_t)f->id);
    psx_mod_write_half(COSTUMES + 2, (uint16_t)member_costume(f));
    if (f->id < STOCK && tekken3_native_moves_assign) tekken3_native_moves_assign(1, f->id, 0);
    mt.member = i;
}
/* The CPU's member handed to the fighters (0x8004F0E4 from 0x800B0A40, a0 the
 * player, the frame the grid is left): the opponent instead, in the team, the
 * fighters' IDs and costumes, before the copy. The team's size 0 until the
 * fight: the Expanded's team draw (in the loading screen's VBlanks) passes
 * an empty team by. */
static void place_opponent(void) {
    for (int i = 0; i < team_size(); i++) {
        const Fighter *f = member_fighter(i);
        TmstCostume c = opponent_costume(f);
        psx_mod_write_byte(TEAMS + TEAM_STRIDE + (uint32_t)i, (uint8_t)(f->id * 4 + c.costume));
        tmst_log("tournament: the CPU's member %d is %s (ID %u, costume %u, TTT1 model %d; the player's key %d)", i + 1,
                 f->name, f->id, c.costume, c.variant, player_key());
        TmstCostume own;
        if (boss_costume(f, &own)) tmst_log("tournament: %s in the boss's own costume (the Legacy Costume Pack is on)", f->name);
    }
    member_on(0);
    psx_mod_write_byte(TEAMS + TEAM_STRIDE + T_SIZE, 0);
    mt.size_held = 1;
    if (!mt.ai_saved) { mt.ai_was = psx_mod_read_byte(AI_LEVEL); mt.ai_saved = 1; }
    psx_mod_write_byte(AI_LEVEL, match_level());
    hold_difficulty(challenge ? challenge_difficulty() : -1);
}
extern void __tmst_chain_func_8004F0E4(CPUState *cpu);
#ifdef TMST_BRIDGE_func_8004F0E4
extern void __real_func_8004F0E4(CPUState *cpu);
void __tmst_chain_func_8004F0E4(CPUState *cpu) { __real_func_8004F0E4(cpu); }
#endif
void __wrap_func_8004F0E4(CPUState *cpu) {
    if (on && mt.flow == FLOW_MATCH && mt.opponent >= 0 && (cpu->pc == 0 || cpu->pc == 0x8004f0e4) &&
        cpu->gpr[4] == 1 && cpu->gpr[31] == CPU_MEMBER_RETURN && psx_mod_read_word(MODE) == TEAM_BATTLE)
        place_opponent();
    __tmst_chain_func_8004F0E4(cpu);
}

/* Unknown's regeneration, as the Expanded gives it to her as the Arcade's
 * final boss (src/tekken3_ttt1_roster.c, the Arcade only): here for the CPU's
 * Unknown in a tournament's fights. The damage routine (fighter_damage_apply,
 * 0x8004439C, once a played frame for each fighter, not in the pause): at
 * its entry her life (+0x3F4, 16.16) gains 195 / 6000 of a point a frame (1.95
 * points a second) up to a ceiling each hit lowers by 60 % of its damage (40 %
 * of what she took comes back), not while her move has guard bits (actor
 * +0x66 & 0x18). Whole points only: T3's K.O. is a life of exactly 0. */
enum { REGEN_RATE = (195 << 16) / 6000, REGEN_SHARE = 40, ACTOR_GUARD = 0x66 };
static struct { int track; int32_t last, ceiling, fraction; } regen;
static void regenerate(uint32_t actor) {
    int32_t life = (int32_t)psx_mod_read_word(actor + LIFE), max = (int32_t)psx_mod_read_word(actor + LIFE_MAX);
    if (!regen.track || life > regen.last) { regen.track = 1; regen.ceiling = life; regen.fraction = 0; }
    else if (life < regen.last) regen.ceiling -= (int32_t)((int64_t)(regen.last - life) * (100 - REGEN_SHARE) / 100);
    if (regen.ceiling < life) regen.ceiling = life;
    if (regen.ceiling > max) regen.ceiling = max;
    if (life > 0 && life + 0x10000 <= regen.ceiling && !(psx_mod_read_half(actor + ACTOR_GUARD) & 0x18)) {
        regen.fraction += REGEN_RATE;
        if (regen.fraction >= 0x10000) {
            regen.fraction -= 0x10000; life += 0x10000;
            psx_mod_write_word(actor + LIFE, (uint32_t)life);
        }
    }
    regen.last = life;
}
extern void __tmst_chain_func_8004439C(CPUState *cpu);
#ifdef TMST_BRIDGE_func_8004439C
extern void __real_func_8004439C(CPUState *cpu);
void __tmst_chain_func_8004439C(CPUState *cpu) { __real_func_8004439C(cpu); }
#endif
/* A K.O. that misses the Challenge's goal is the player's loss, but the
 * routine starts the rival's fall itself (his life at 0, actor +0xDE). So for
 * that one pass his life and maximum are HELD higher, out of any hit's reach,
 * and put right at the routine's end (0x800448AC), before anything else sees
 * them. */
enum { HELD = 1000 << 16 };
static struct { int on; } held;
static void held_add(uint32_t by) {
    uint32_t foe = RECORD + RECORD_STRIDE;
    psx_mod_write_word(foe + LIFE_MAX, psx_mod_read_word(foe + LIFE_MAX) + by);
    psx_mod_write_word(foe + LIFE, psx_mod_read_word(foe + LIFE) + by);
}
static void held_back(void) {
    uint32_t foe = RECORD + RECORD_STRIDE;
    held.on = 0;
    int missed = (int32_t)psx_mod_read_word(foe + LIFE) <= HELD;
    if (missed) psx_mod_write_word(foe + LIFE, HELD + (1 << 16));
    held_add(0u - HELD);
    if (missed) { tmst_log("tournament: a knockout short of the goal, the rival stays up"); challenge_ko_missed(); }
}
void __wrap_func_8004439C(CPUState *cpu) {
    int playing = challenge && mt.flow == FLOW_MATCH && (cpu->pc == 0 || cpu->pc == 0x8004439c) &&
                  (cpu->gpr[4] == RECORD || cpu->gpr[4] == RECORD + RECORD_STRIDE) &&
                  psx_mod_read_word(SCREEN) == FIGHT && psx_mod_read_half(PHASE) == 8;
    if (playing && cpu->gpr[4] == RECORD) challenge_frame();
    if (playing && held.on) held_back();             /* the pass before never came back */
    if (playing && cpu->gpr[4] == RECORD + RECORD_STRIDE && challenge_ko_misses()) {
        held.on = 1;
        held_add(HELD);
    }
    if (on && !challenge && mt.flow == FLOW_MATCH && (cpu->pc == 0 || cpu->pc == 0x8004439c) &&
        cpu->gpr[4] == RECORD + RECORD_STRIDE && psx_mod_read_word(MODE) == TEAM_BATTLE &&
        tekken3_guest_switches_on_button && tekken3_guest_switches_on_button(1))
        regenerate(cpu->gpr[4]);
    __tmst_chain_func_8004439C(cpu);
    /* Not while the rival's life is HELD: the rules would take it for his own,
     * and its return for a hit. The next frame judges this one. */
    if (playing && !held.on) challenge_health();
}
/* The routine's end (0x800448AC, every way through it: the total damage kept,
 * the registers back): a function of its own in the generated code. */
extern void __tmst_chain_func_800448AC(CPUState *cpu);
#ifdef TMST_BRIDGE_func_800448AC
extern void __real_func_800448AC(CPUState *cpu);
void __tmst_chain_func_800448AC(CPUState *cpu) { __real_func_800448AC(cpu); }
#endif
void __wrap_func_800448AC(CPUState *cpu) {
    if (held.on) held_back();
    __tmst_chain_func_800448AC(cpu);
}

/* The announcer's round (issue #20): the round's opening (0x8003DA8C, each
 * frame of the fight's intro) calls the announcer (0x80040C00, a0 its
 * index) by the mode (0x800AFA88, its table at 0x8001A3D4): the Arcade
 * "ROUND" (0x103B), the round's number (half 0x8001A3BA + 2 x the round:
 * 0x1034 ONE ...) or "FINAL ROUND" (0x103A) once the round (0x80095484, from
 * 1) is the last there can be (half 0x800ADF3C), then "FIGHT" (0x103C);
 * Team Battle "FIGHT" alone. In a tournament's fights (Team Battle, in_match)
 * the Arcade's words come before the game's "FIGHT", on the Arcade's
 * frames of the opening's counter (0x80095460): the first round 61 and 100,
 * a later one 1 and 40. Team Battle outside a tournament stays as it is. */
enum { ROUND_INTRO = 0x8003da8c, ANNOUNCE = 0x80040c00, ROUND_NOW = 0x80095484, ROUND_LAST = 0x800adf3c,
       INTRO_COUNTER = 0x80095460, ROUND_NUMBERS = 0x8001a3ba, SAY_ROUND = 0x103b, SAY_FINAL = 0x103a,
       NESTED_RETURN = 0x80010000, ROUND_NUMBERS_N = 8 };
static void announce(CPUState *cpu, unsigned index) {
    uint32_t saved[32];
    memcpy(saved, cpu->gpr, sizeof saved);
    uint32_t pc = cpu->pc;
    cpu->gpr[4] = index; cpu->gpr[31] = NESTED_RETURN; cpu->pc = 0;
    psx_savestate_hold++;                     /* no save state inside the nested call (as the Expanded's) */
    psx_dispatch_call(cpu, ANNOUNCE, NESTED_RETURN);
    psx_savestate_hold--;
    memcpy(cpu->gpr, saved, sizeof saved);
    cpu->pc = pc;
}
static void announce_round(CPUState *cpu) {
    static unsigned said;                     /* (the fight's frame) of the last word said: once each */
    if (!in_match() || psx_mod_read_half(SCREEN) != FIGHT) return;
    unsigned round = psx_mod_read_word(ROUND_NOW), last = psx_mod_read_half(ROUND_LAST);
    unsigned t = psx_mod_read_word(INTRO_COUNTER), first = round == 1, index = 0;
    if (!round) return;
    if (t == (first ? 61u : 1u)) index = round >= last ? SAY_FINAL : SAY_ROUND;
    else if (t == (first ? 100u : 40u) && round < last && round <= ROUND_NUMBERS_N)
        index = psx_mod_read_half(ROUND_NUMBERS + 2 * round);
    if (!index) return;
    unsigned key = (psx_mod_read_half(0x800afa4c) << 16) ^ index;
    if (key == said) return;
    said = key;
    tmst_log("tournament: the announcer's %s (round %u of %u)", index == SAY_FINAL ? "FINAL ROUND" :
             index == SAY_ROUND ? "ROUND" : "number", round, last);
    announce(cpu, index);
}
extern void __tmst_chain_func_8003DA8C(CPUState *cpu);
#ifdef TMST_BRIDGE_func_8003DA8C
extern void __real_func_8003DA8C(CPUState *cpu);
void __tmst_chain_func_8003DA8C(CPUState *cpu) { __real_func_8003DA8C(cpu); }
#endif
void __wrap_func_8003DA8C(CPUState *cpu) {
    if (cpu->pc == 0 || cpu->pc == ROUND_INTRO) announce_round(cpu);
    __tmst_chain_func_8003DA8C(cpu);
}

/* ---- the boss intro ------------------------------------------------------------ */
/* Before the boss's second form (the CPU's team of two, its second member's
 * round: Kazuya, then Devil), once that round is loaded (the fight's screen,
 * phase INTRO_PHASE: Team Battle's next member has no intro of its own, the
 * round starts 0.3 s later); or before a Grand Final boss alone that has an
 * entry (Heihachi, Unknown), once the fight is loaded (phase ALONE_PHASE,
 * after the VS screen, a few frames before the round's title), a short
 * cinematic (src/tournament/
 * tmst_tournament_cine.c) in the Expanded's cinematic engine
 * (src/tekken3_cine.c): its .cine written from the boss's own TTT1 combat
 * pack (the player's install, mods/ttt1) into addons/tmst/workspace/
 * boss-intro, played with no one to take over, so the fight goes on where
 * it was (the engine puts back the phase, the fighters' places, the camera).
 * START skips it: at the start of one of the engine's frames (0x80050450 at
 * the fight frame's own stack: the engine is not halfway through a call of
 * the game's), the engine let go (tekken3_cine_abandon) and what it would
 * have put back put back here (the same: saved as it starts). The boss's
 * music leads in with it (tmst_jukebox_lead_in, the user's choice).
 * The parts' own sounds play with them (intro_mix). Bench:
 * TMST_BOSS_INTRO_PHASE, another phase to start in; TMST_BOSS_INTRO_CINE,
 * another .cine played instead. */
extern int tekken3_cine_play(const char *path, int pre, void (*on_done)(void)) __attribute__((weak));
extern int tekken3_cine_engine_active(void) __attribute__((weak));
extern void tekken3_cine_abandon(void) __attribute__((weak));
extern const char *tekken3_ttt1_asset_root(void) __attribute__((weak));
extern const char *tekken3_guest_moves_prefix_for(unsigned player) __attribute__((weak));
enum { INTRO_PHASE = 4, ALONE_PHASE = 7, FRAME_PIECE = 0x80050450, ACTORS = 0x800a9228, ACTOR_SIZE = 0x188c, FILL = 0x8009e73c,
       DARK = 0x800afaa0, CAM_MODE = 0x800a0400, CAM_MODE_SIZE = 0x80, CAM_OBJECT = 0x800a8c40, CAM_OBJECT_SIZE = 0xc0 };
static struct {
    int played_match, playing, skip;
    int swap;                                 /* the intro's character change (its frame), 0 none: no skip before it */
    int native_swap;                          /* a native boss it changes into (its ID), its moves put back after; -1 */
    uint16_t previous;                        /* the player's last read (a START held from before is no press) */
    uint32_t frame_sp;                        /* the fight frame's stack at 0x80050450 (none playing) */
    unsigned phase; uint32_t actor[2][12], fill[4], mode[CAM_MODE_SIZE / 4], object[CAM_OBJECT_SIZE / 4]; uint8_t dark;
    int cine_used;                            /* an intro took the engine's prepared cinematic (embu_restore) */
    int wolf;                                 /* the playing intro's entry wants Unknown's wolf */
} intro = {.played_match = -2, .native_swap = -1};
/* Unknown's wolf in her intro (src/compat/tmst_compat.c asks): while an
 * intro with `wolf` plays. Bench: TMST_WOLF_IN_CINE=1, in any cinematic
 * (the engine's TEKKEN3_CINE_TEST in Practice). */
int tmst_tournament_intro_wolf(void) {
    static int bench = -1;
    if (bench < 0) { const char *e = getenv("TMST_WOLF_IN_CINE"); bench = e && *e == '1'; }
    return bench || (intro.playing && intro.wolf);
}
/* The engine keeps one prepared cinematic (src/tekken3_cine.c `cine`), and
 * the attract's Embu rotation prepares its TTT Embu ahead (the turn chosen
 * as the attract is left for the title, src/tekken3_cine_trigger.c
 * `planned`), then plays whatever is prepared once the attract comes. A
 * player who leaves the title before it, plays a tournament with an intro
 * and comes back left that turn pending: the attract played the intro as
 * its Embu (1.5.0 and 1.5.1 alike, seen 2026-11-14). On the title or the
 * main menu after an intro, the rotation's .cine (triggers.txt's "attract
 * rotation=") prepared again, as it was. */
extern int tekken3_cine_prepare(const char *path) __attribute__((weak));
static void embu_restore(void) {
    if (!intro.cine_used || !tekken3_cine_prepare || !tekken3_ttt1_asset_root ||
        (tekken3_cine_engine_active && tekken3_cine_engine_active()))
        return;
    intro.cine_used = 0;
    const char *root = tekken3_ttt1_asset_root();
    if (!root) return;
    char dir[4200], path[4400], line[1200], name[1024] = "";
    snprintf(dir, sizeof dir, "%s/../ttt-cinematics", root);
    snprintf(path, sizeof path, "%s/triggers.txt", dir);
    FILE *f = fopen(path, "r");
    if (!f) return;
    while (!name[0] && fgets(line, sizeof line, f)) {
        const char *c = strstr(line, "cine=");
        if (!strncmp(line, "attract", 7) && strstr(line, "rotation=") && c) sscanf(c + 5, "%1023s", name);
    }
    fclose(f);
    if (!name[0]) return;
    snprintf(path, sizeof path, "%s/%s", dir, name);
    tmst_log("tournament: the attract's Embu (%s) %s after the intro", name,
             tekken3_cine_prepare(path) ? "prepared again" : "could not be prepared");
}
/* A match armed: its intro not played yet. The Grand Final is match 16 of
 * every tournament, so a mark kept from an earlier one left the next Grand
 * Finals of the same run without their intro (1.5.1 test: Heihachi's, then
 * neither Devil's nor True Ogre's). */
static void intro_new_match(void) { intro.played_match = -2; }
/* tmst_core.h: a native boss's files in its intro. The Expanded asks no one for
 * a cinematic's native model (its costume gives it: Heihachi, Ogre and True Ogre
 * came in their P1 there), so the files of its own costume are handed over
 * under that name (a guest's costume goes through model_hook there too). */
const char *tmst_tournament_intro_file(const char *path, char *out, unsigned size) {
    if (!intro.playing || mt.opponent < 0) return NULL;
    for (int i = 0; i < team_size(); i++) {
        const Fighter *f = member_fighter(i);
        TmstCostume c;
        if (f->id >= STOCK || !boss_costume(f, &c) || !tmst_costume_intro_path(path, f->key, c, out, size)) continue;
        const char *dot = strrchr(out, '.');
        if (dot && !strcmp(dot, ".3dm")) tmst_log("tournament: %s's intro in the boss's own costume: %s", f->name, out);
        return out;
    }
    return NULL;
}
static int intro_phase(int alone) {
    const char *e = getenv("TMST_BOSS_INTRO_PHASE");
    return e && *e ? atoi(e) : alone ? ALONE_PHASE : INTRO_PHASE;
}
/* The packs an intro's parts read (tmst_tournament_cine.h's TmstPackOf):
 * the boss's own (NULL: its moves' prefix, P2's: a guest's; a native's is
 * its entry's `own`, a stem) or another by its stem
 * ("Kazuya-TTT1"), mods/ttt1/<stem>-combat.jmv, read whole once while the
 * .cine is written. */
enum { PACKS_MAX = 4 };
static struct { char stem[64]; uint8_t *data; size_t size; } packs[PACKS_MAX];
static const uint8_t *intro_pack(const char *stem, size_t *size, void *ctx) {
    (void)ctx;
    const char *root = tekken3_ttt1_asset_root ? tekken3_ttt1_asset_root() : NULL;
    if (!stem) stem = tekken3_guest_moves_prefix_for ? tekken3_guest_moves_prefix_for(1) : NULL;
    if (!root || !stem || !*stem || strlen(stem) >= sizeof packs[0].stem) return NULL;
    int i = 0;
    for (; i < PACKS_MAX && packs[i].stem[0]; i++)
        if (!strcmp(packs[i].stem, stem)) { *size = packs[i].size; return packs[i].data; }
    if (i == PACKS_MAX) return NULL;
    snprintf(packs[i].stem, sizeof packs[i].stem, "%s", stem);   /* tried, found or not */
    char path[4200];
    FILE *f = snprintf(path, sizeof path, "%s/%s-combat.jmv", root, stem) < (int)sizeof path ? fopen(path, "rb") : NULL;
    if (!f) { tmst_log("tournament: no %s for the boss intro", path); return NULL; }
    long n = fseek(f, 0, SEEK_END) == 0 ? ftell(f) : -1;
    uint8_t *data = NULL;
    if (n > 32 && n < 64L * 1024 * 1024 && fseek(f, 0, SEEK_SET) == 0 && (data = malloc((size_t)n)) &&
        fread(data, 1, (size_t)n, f) != (size_t)n) { free(data); data = NULL; }
    fclose(f);
    packs[i].data = data; packs[i].size = data ? (size_t)n : 0;
    *size = packs[i].size;
    return data;
}
static void intro_packs_free(void) {
    for (int i = 0; i < PACKS_MAX; i++) { free(packs[i].data); packs[i].data = NULL; packs[i].size = 0; packs[i].stem[0] = 0; }
}
static void intro_save(void) {
    intro.phase = psx_mod_read_half(PHASE);
    for (unsigned p = 0; p < 2; p++)
        for (unsigned k = 0; k < 12; k++) intro.actor[p][k] = psx_mod_read_word(ACTORS + p * ACTOR_SIZE + k * 4);
    for (unsigned i = 0; i < 4; i++) intro.fill[i] = psx_mod_read_word(FILL + i * 16);
    intro.dark = psx_mod_read_byte(DARK);
    for (unsigned k = 0; k < CAM_MODE_SIZE / 4; k++) intro.mode[k] = psx_mod_read_word(CAM_MODE + k * 4);
    for (unsigned k = 0; k < CAM_OBJECT_SIZE / 4; k++) intro.object[k] = psx_mod_read_word(CAM_OBJECT + k * 4);
}
static void intro_restore(void) {
    psx_mod_write_half(PHASE, (uint16_t)intro.phase);
    for (unsigned p = 0; p < 2; p++)
        for (unsigned k = 0; k < 12; k++) psx_mod_write_word(ACTORS + p * ACTOR_SIZE + k * 4, intro.actor[p][k]);
    for (unsigned i = 0; i < 4; i++) psx_mod_write_word(FILL + i * 16, intro.fill[i]);
    psx_mod_write_byte(DARK, intro.dark);
    for (unsigned k = 0; k < CAM_MODE_SIZE / 4; k++) psx_mod_write_word(CAM_MODE + k * 4, intro.mode[k]);
    for (unsigned k = 0; k < CAM_OBJECT_SIZE / 4; k++) psx_mod_write_word(CAM_OBJECT + k * 4, intro.object[k]);
}
/* The intro's sounds (tmst_boss_intro_sounds: the parts' records' own): each
 * from its fighter's TTT1 sound pack (mods/ttt1/<stem>-sfx.jus, the
 * Expanded's tools/ttt1/sfx.py: "JUS1", 1, size, count, 44 100, then per
 * sound index, offset, frames, driver ID; mono 16-bit), read as the intro
 * starts, played by our mixer (src/core/tmst_spu.h) from its frame, at the
 * player's sound-effects volume, at the level the Expanded gives the TTT1
 * sounds (its 200 %, against the SPU's main volume about half). The
 * engine plays none of them: its records have no sounds. */
enum { CUES_MAX = 8, JUS_MAGIC = 0x3153554a };
static struct { int frame; int16_t *pcm; uint32_t frames; volatile int32_t pos; } cues[CUES_MAX];
static volatile int cue_count;
static uint32_t le32(const uint8_t *p) { return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }
/* Sound `index` of <stem>-sfx.jus (malloc'ed), NULL without it. */
static int16_t *jus_sound(const char *stem, unsigned index, uint32_t *frames) {
    const char *root = tekken3_ttt1_asset_root ? tekken3_ttt1_asset_root() : NULL;
    char path[4200];
    if (!root || !stem || snprintf(path, sizeof path, "%s/%s-sfx.jus", root, stem) >= (int)sizeof path) return NULL;
    FILE *f = fopen(path, "rb");
    uint8_t head[32];
    int16_t *pcm = NULL;
    if (!f) return NULL;
    if (fread(head, 1, sizeof head, f) == sizeof head && le32(head) == JUS_MAGIC && le32(head + 4) == 1 &&
        le32(head + 16) == 44100) {
        uint32_t count = le32(head + 12), size = le32(head + 8);
        for (uint32_t i = 0; i < count && i < 0x800; i++) {
            uint8_t e[16];
            if (fseek(f, 32 + (long)i * 16, SEEK_SET) || fread(e, 1, 16, f) != 16) break;
            if (le32(e) != index) continue;
            uint32_t offset = le32(e + 4), n = le32(e + 8);
            if (!n || offset > size || n > (size - offset) / 2 || fseek(f, (long)offset, SEEK_SET)) break;
            uint8_t *raw = malloc((size_t)n * 2);
            if (raw && fread(raw, 2, n, f) == n) {
                pcm = (int16_t *)raw;
                for (uint32_t k = 0; k < n; k++) pcm[k] = (int16_t)(raw[k * 2] | raw[k * 2 + 1] << 8);
                *frames = n;
            } else free(raw);
            break;
        }
    }
    fclose(f);
    return pcm;
}
static void intro_sounds_free(void) {
    cue_count = 0;
    for (int i = 0; i < CUES_MAX; i++) { free(cues[i].pcm); cues[i].pcm = NULL; cues[i].frames = 0; cues[i].pos = -1; }
}
static void intro_sounds_load(const TmstBossIntro *e) {
    TmstCineSound s[CUES_MAX];
    intro_sounds_free();
    int n = tmst_boss_intro_sounds(e, intro_pack, NULL, s, CUES_MAX), k = 0;
    const char *own = e->own ? e->own : tekken3_guest_moves_prefix_for ? tekken3_guest_moves_prefix_for(1) : NULL;
    for (int i = 0; i < n; i++) {
        uint32_t frames = 0;
        int16_t *pcm = jus_sound(s[i].stem ? s[i].stem : own, s[i].index, &frames);
        if (!pcm) { tmst_log("tournament: the intro's sound %u of %s not there", s[i].index, s[i].stem ? s[i].stem : own); continue; }
        cues[k].frame = s[i].frame; cues[k].pcm = pcm; cues[k].frames = frames; cues[k].pos = -1;
        tmst_log("tournament: the intro's sound %u of %s at its frame %d", s[i].index, s[i].stem ? s[i].stem : own, s[i].frame);
        k++;
    }
    cue_count = k;
}
extern int tekken3_cine_engine_frame(void) __attribute__((weak));
static void intro_mix(int16_t *out, int frames, int audible, int music_gain) {
    (void)music_gain;
    int f = intro.playing && tekken3_cine_engine_frame ? tekken3_cine_engine_frame() : -1, gain = tmst_spu_sfx_gain();
    for (int c = 0; c < cue_count; c++) {
        if (!cues[c].pcm) continue;
        if (cues[c].pos < 0) {
            if (f < cues[c].frame || f > cues[c].frame + 2) continue;   /* not yet, or skipped past */
            cues[c].pos = 0;
            tmst_log("tournament: the intro's sound at its frame %d", f);
        }
        if (!intro.playing) continue;                                    /* left: silent from here */
        for (int i = 0; i < frames && (uint32_t)cues[c].pos < cues[c].frames; i++, cues[c].pos++) {
            int32_t v = audible ? cues[c].pcm[cues[c].pos] * gain / 100 : 0;
            for (int k = 0; k < 2; k++) {
                int32_t m = out[i * 2 + k] + v;
                out[i * 2 + k] = (int16_t)(m > 32767 ? 32767 : m < -32768 ? -32768 : m);
            }
        }
    }
}
/* A native boss the intro changed into (the engine's `swap`: True Ogre)
 * comes back on its TTT1 moves (the engine's load_begin forces them,
 * tekken3_native_moves_force, so the poses play) and would fight on them:
 * the moves the tournament picked for it (member_on, the CPU MOVESET row)
 * again, as the game's own reload chooses them (tekken3_native_moves_reload;
 * an ID no native's in between, or it takes the forced choice for made).
 * Mid-fight the Expanded follows the change itself (its TTT1 combat's
 * follow_identity), before the round starts. */
extern void tekken3_native_moves_reload(unsigned p, unsigned id) __attribute__((weak));
enum { NO_NATIVE_ID = 0xffff };
static void intro_moves_back(void) {
    if (intro.native_swap < 0 || !tekken3_native_moves_reload) return;
    tekken3_native_moves_reload(1, NO_NATIVE_ID);
    tekken3_native_moves_reload(1, (unsigned)intro.native_swap);
    tmst_log("tournament: the boss (ID %d) on the moves picked for it again", intro.native_swap);
    intro.native_swap = -1;
}
static void boss_intro_tick(unsigned screen, int due) {
    if (intro.playing && !(tekken3_cine_engine_active && tekken3_cine_engine_active())) {
        intro.playing = 0; intro.skip = 0;
        tmst_log("tournament: the boss intro over");
        intro_moves_back();
    }
    /* The Grand Final's last member: the second form, or the boss alone
     * (only with an entry of its own: the Free Tournament's drawn one not). */
    int alone = team_size() == 1;
    if (!tekken3_cine_play || !tekken3_cine_abandon || mt.match != TMST_GRAND_FINAL || due != team_size() - 1 ||
        intro.played_match == mt.match || screen != FIGHT || psx_mod_read_half(PHASE) != (unsigned)intro_phase(alone))
        return;
    const Fighter *boss = member_fighter(due);
    const TmstBossIntro *e = tmst_boss_intro(boss->key);
    if (alone && !e->key) return;
    intro.played_match = mt.match;
    size_t size = 0;
    /* A native's pack is its entry's (its moves in the fight are not TTT1's). */
    if ((boss->id < STOCK && !e->own) || !intro_pack(e->own, &size, NULL)) {
        tmst_log("tournament: no TTT1 moves for %s, no intro", boss->name);
        intro_packs_free();
        return;
    }
    char dir[4200], path[4300];
    snprintf(dir, sizeof dir, "%s/addons/tmst/workspace/boss-intro", tmst_files_root());
    snprintf(path, sizeof path, "%s/%s.cine", dir, boss->key);
    /* The form it starts as (Kazuya, Ogre) in the player's costume too, as
     * the boss is (the user's request, 2026-11-20). */
    int start = e->start ? roster_find(e->start) : -1;
    unsigned start_costume = start >= 0 ? member_costume(&roster[start]) : 0;
    if (start >= 0) tmst_log("tournament: the intro starts as %s in costume %u", roster[start].name, start_costume);
    FILE *f = tmst_files_make_dirs(dir) ? fopen(path, "w") : NULL;
    int ok = f && tmst_boss_intro_write(f, e, intro_pack, NULL, psx_mod_read_half(FIGHTERS), psx_mod_read_half(COSTUMES),
                                        boss->id, member_costume(boss), start_costume);
    if (f && fclose(f)) ok = 0;
    if (ok) intro_sounds_load(e);
    intro_packs_free();
    if (!ok) { tmst_log("tournament: %s not written, no intro", path); return; }
    const char *bench = getenv("TMST_BOSS_INTRO_CINE");      /* bench: another .cine played instead */
    if (bench && *bench) snprintf(path, sizeof path, "%s", bench);
    intro_save();
    if (!tekken3_cine_play(path, 0, NULL)) { tmst_log("tournament: %s not played", path); return; }
    intro.cine_used = 1;
    intro.playing = 1; intro.skip = 0; intro.previous = 0; intro.swap = e->start ? e->swap : 0; intro.wolf = e->wolf;
    intro.native_swap = e->start && boss->id < STOCK ? (int)boss->id : -1;
    tmst_log("tournament: %s's intro (%s) at phase %d, %d frames", boss->name, e->key ? e->key : "the fallback",
             intro_phase(alone), e->frames);
    /* The boss's piece from the intro's first frame on (the Jukebox; the
     * game starts it only with the round). */
    /* BGM SELECT's SILENT: no music, the intro's either (issue #9). */
    if (tmst_music_version() == TMST_MUSIC_SILENT) tmst_log("tournament: the intro without music (BGM SELECT: SILENT)");
    else if (!tmst_jukebox_lead_in()) tmst_log("tournament: the intro without music (no Jukebox piece)");
}
#if TMST_HAS_CPU_COSTUME
/* The opponents' models (the player's costume): the Expanded asks
 * src/tekken3_native_moves.c for a native's TTT1 model (tekken3_ttt1_mod.c),
 * for the CPU's drawn one (the arena, tekken3_ttt1_roster.c) and for a CPU
 * guest's costume (CPU COSTUME, tekken3_ttt1_mod.c): for the CPU's member
 * of a tournament match, the player's button's, whatever CPU COSTUME says.
 * A native's only while the game's costume is the one written for it. */
static const Fighter *cpu_member(unsigned slot, unsigned id) {
    if (!on || slot != 1 || mt.flow != FLOW_MATCH || mt.opponent < 0) return NULL;
    for (int i = 0; i < team_size(); i++)
        if (member_fighter(i)->id == id) return member_fighter(i);
    return NULL;
}
/* Each answer logged once a fighter and model (the log's "tournament: ... wears"). */
static void costume_told(const Fighter *f, const char *what, int value) {
    static unsigned last = 0xffffffffu;
    unsigned now = f->id << 8 | (unsigned)(value & 0xff);
    if (now == last) return;
    last = now;
    tmst_log("tournament: %s wears the player's key %d: %s %d", f->name, player_key(), what, value);
}
static int cpu_variant(unsigned slot, unsigned id, unsigned costume) {
    const Fighter *f = cpu_member(slot, id);
    if (!f) return -2;
    TmstCostume c = opponent_costume(f);
    if ((costume & 3) != c.costume) return -2;
    if (c.ps1) { costume_told(f, "PS1 model, costume", (int)c.costume); return -1; }   /* the Skin Selector's T3 */
    if (c.variant < 0) return -2;
    costume_told(f, "TTT1 model", c.variant);
    return c.variant;
}
/* Asked by the core (src/core/tmst_costume.c, which wraps the Expanded's three). */
static int model_hook(int kind, unsigned slot, unsigned id, unsigned value) {
    /* A duel's first fighter: his own clothes, the player's or (as P2) the
     * CPU's, who drives him only after loading: no CPU COSTUME over them. */
    TmstCostume duel;
    if (duel_costume(slot, id, &duel)) {
        static unsigned told = 0xffffffffu;
        unsigned now = id << 16 | (unsigned)(duel.variant & 0xff) << 8 | duel.costume;
        if (now != told) tmst_log("tournament: P1 (ID %u) wears the duel's own: TTT1 model %d, costume %u", id, duel.variant, duel.costume);
        told = now;
        if (kind == TMST_MODEL_CPU_GUEST) return duel.variant >= 5 ? duel.variant : (int)duel.costume;
        return duel.ps1 ? -1 : duel.variant;
    }
    if (kind != TMST_MODEL_CPU_GUEST) {
        int v = cpu_variant(slot, id, value);
        return v == -2 ? TMST_MODEL_PASS : v;
    }
    const Fighter *f = cpu_member(slot, id);
    if (!f || id < STOCK) return TMST_MODEL_PASS;
    TmstCostume legacy = opponent_costume(f);
    if (legacy.variant >= 5) { costume_told(f, "LEGACY costume", legacy.variant); return legacy.variant; }
    TmstCostume own;                          /* a boss's own (Kazuya's, Unknown's TTT P1) */
    if (mission_costume(f, &own)) { costume_told(f, "the Mission's costume", (int)own.costume); return (int)own.costume; }
    if (boss_costume(f, &own)) { costume_told(f, "the boss's own costume", (int)own.costume); return (int)own.costume; }
    /* RANDOM's (the Free Tournament): the costume drawn, not the player's key's. */
    if (tm.tourney == TMST_TOURNEY_FREE && tmst_skins_cpu_random()) {
        costume_told(f, "RANDOM costume", (int)legacy.costume);
        return (int)legacy.costume;
    }
    unsigned c = tmst_costume_guest(player_key(), value).costume;
    costume_told(f, "costume", (int)c);
    return (int)c;
}
#endif
/* The fight frame's piece after its pause check (src/tekken3_cine.c runs its
 * frames there): a skip at a frame's start. */
extern void __tmst_chain_func_80050450(CPUState *cpu);
#ifdef TMST_BRIDGE_func_80050450
extern void __real_func_80050450(CPUState *cpu);
void __tmst_chain_func_80050450(CPUState *cpu) { __real_func_80050450(cpu); }
#endif
void __wrap_func_80050450(CPUState *cpu) {
    if (cpu->pc == 0 || cpu->pc == FRAME_PIECE) {
        if (!intro.playing) intro.frame_sp = cpu->gpr[29];
        /* Not before the character change: the boss would stay the other
         * character's model (the START is kept till just after it). */
        else if (intro.skip && cpu->gpr[29] == intro.frame_sp && !cpu->gpr[2] &&
                 (!intro.swap || !tekken3_cine_engine_frame || tekken3_cine_engine_frame() > intro.swap + 1)) {
            tekken3_cine_abandon();
            intro_restore();
            intro.playing = 0; intro.skip = 0;
            tmst_log("tournament: the boss intro left, the fight goes on");
            intro_moves_back();
        }
    }
    __tmst_chain_func_80050450(cpu);
}

/* A match under way: the opponent kept through the loading screen, the
 * result at the results. */
/* Canon keeps the native matchup in order. As in VS Plus, route the
 * first controller through port two and put the AI on the opposite side.
 * Wait until the game has loaded the fighters. The grid also visits
 * screen 8 briefly, when switching sides would randomize the P1 fighter. */
enum { SIDE_HUMANS = 0x800ae1f8u, SIDE_MASK = 0x800adf10u, SIDE_AI = 0xc5 };
static struct {
    int active, borrowed;
    uint16_t buttons, human[2], mask;
    uint8_t ai[2];
} right_pad;
static void route_right(int enable) {
    if (!enable) {
        if (!right_pad.active) return;
        tmst_compat_pad_set(1,!right_pad.borrowed,0xffff);
        for (int i = 0; i < 2; i++) {
            psx_mod_write_half(SIDE_HUMANS+2*i,right_pad.human[i]);
            psx_mod_write_byte(RECORD+RECORD_STRIDE*i+SIDE_AI,right_pad.ai[i]);
        }
        psx_mod_write_half(SIDE_MASK,right_pad.mask);
        right_pad.active = 0;
        return;
    }
    if (!right_pad.active) {
        right_pad.buttons = 0xffff;
        right_pad.borrowed = tmst_compat_pad_connected(1) == 0 && tmst_compat_pad_set(1,1,0xffff);
        right_pad.mask = psx_mod_read_half(SIDE_MASK);
        for (int i = 0; i < 2; i++) {
            right_pad.human[i] = psx_mod_read_half(SIDE_HUMANS+2*i);
            right_pad.ai[i] = psx_mod_read_byte(RECORD+RECORD_STRIDE*i+SIDE_AI);
        }
        right_pad.active = 1;
    }
    for (int i = 0; i < 2; i++) {
        psx_mod_write_half(SIDE_HUMANS+2*i,(uint16_t)i);
        psx_mod_write_byte(RECORD+RECORD_STRIDE*i+SIDE_AI,(uint8_t)!i);
    }
    psx_mod_write_half(SIDE_MASK,2);
}
/* A Challenge's rival finishing a string: his record's input is the second
 * pad's meanwhile, the AI's again after it. */
static struct { int on, borrowed; uint16_t buttons; } rival_pad;
static void drive_rival(int enable) {
    uint16_t buttons = 0xffff;
    int play = enable && challenge_rival_pad(&buttons);
    if (!play && !rival_pad.on) return;
    if (!rival_pad.on) rival_pad.borrowed = tmst_compat_pad_connected(1) == 0;
    rival_pad.buttons = buttons;
    if (!tmst_compat_pad_set(1, play || !rival_pad.borrowed, buttons)) play = 0;
    rival_pad.on = play;
    psx_mod_write_byte(RECORD + RECORD_STRIDE + SIDE_AI, (uint8_t)!play);
}
static void match_tick(unsigned screen) {
    /* The CPU's Tekken 3 arena (TTT stage's arena), every VBlank until the
     * fight: the game's Team Battle loading writes its chooser's again. */
    int arena = tmst_stage_forced_arena();
    if (arena >= 0 && psx_mod_read_half(ARENA) != (uint16_t)arena) {
        psx_mod_write_half(ARENA, (uint16_t)arena);
        psx_mod_write_byte(ARENA_COPY, (uint8_t)arena);
    }
    int due = member_due();
    const Fighter *f = member_fighter(due);
    boss_intro_tick(screen, due);
    if (screen == LOADING && (psx_mod_read_half(FIGHTERS + 2) != f->id || mt.member != due)) {
        if (mt.member == due) tmst_log("tournament: the CPU's member was changed (ID %u), %s again", psx_mod_read_half(FIGHTERS + 2), f->name);
        else tmst_log("tournament: the CPU's next member, %s", f->name);
        psx_mod_write_byte(TEAMS + TEAM_STRIDE + (uint32_t)due, (uint8_t)(f->id * 4 + member_costume(f)));
        member_on(due);
    }
    /* The fight over (the winner's pose played to its end), its screen back
     * to phase 0 for a frame (or screen 18), the game loads the results
     * (screen 1): covered from there. Screen 18 has no display list: the
     * fight's last frame stands still (redrawn by the GL renderer as the
     * load changes VRAM) and nothing of ours is drawn on it. */
    if (mt.life_set && !mt.cover && (screen == BOOT_LOADING || screen == AFTER_FIGHT ||
                                     (screen == FIGHT && psx_mod_read_half(PHASE) == 0))) {
        mt.cover = 1; mt.fight_over = 1; mt.scr = SCR_NONE;
        tmst_log("tournament: the fight over (screen %u), covered", screen);
    }
    if (screen != LOADING && mt.size_held) { psx_mod_write_byte(TEAMS + TEAM_STRIDE + T_SIZE, (uint8_t)team_size()); mt.size_held = 0; }
    if (screen != FIGHT || psx_mod_read_half(PHASE) < 6) regen.track = 0;      /* between rounds: a new ceiling */
    /* The game sets its own level as the fight loads, and reads it again in
     * the fight: held. */
    /* The rounds (match_rounds), where the Arcade copies GAME OPTION's FIGHT
     * COUNT for the fight (0x800AFAA8; Team Battle's own is 0). */
    unsigned rounds = match_rounds();
    if ((screen == LOADING || screen == FIGHT) && psx_mod_read_byte(ROUNDS) != rounds) psx_mod_write_byte(ROUNDS, (uint8_t)rounds);
    unsigned level = match_level();
    if ((screen == LOADING || screen == FIGHT) && mt.ai_saved && psx_mod_read_byte(AI_LEVEL) != level)
        psx_mod_write_byte(AI_LEVEL, (uint8_t)level);
    if ((screen == LOADING || screen == FIGHT) && mt.ai_saved) hold_difficulty(challenge ? challenge_difficulty() : -1);
    if (screen == FIGHT) {
        uint32_t max = psx_mod_read_word(RECORD + LIFE_MAX), max2 = psx_mod_read_word(RECORD + RECORD_STRIDE + LIFE_MAX);
        unsigned won = psx_mod_read_byte(RECORD + ROUNDS_WON) + psx_mod_read_byte(RECORD + RECORD_STRIDE + ROUNDS_WON);
        if (!mt.life_set && max && max2 && psx_mod_read_word(RECORD + LIFE) == max) { mt.life_set = 1; mt.rounds_won = won; }
        /* A round won (counted at the KO): Team Battle's winner goes on with
         * the life left (and a little back), the fallen one full. Each round
         * full for both, as in the other modes: once both stand again (the
         * next round; a second after the time ran out). */
        /* Not for the boss's second form: the player goes on to it with the
         * life the first left (the user's choice). */
        if (mt.life_set && won != mt.rounds_won) { mt.rounds_won = won; if (team_size() == 1) mt.round_end = tm.frames | 1; }
        if (!challenge && mt.round_end && tm.frames - mt.round_end >= ROUND_SETTLE && psx_mod_read_word(RECORD + LIFE) &&
            psx_mod_read_word(RECORD + RECORD_STRIDE + LIFE)) {
            psx_mod_write_word(RECORD + LIFE, max); psx_mod_write_word(RECORD + RECORD_STRIDE + LIFE, max2);
            mt.round_end = 0;
            tmst_log("tournament: a new round, both lives full");
        }
    }
    if (screen == RESULTS) {
        int p1_lost = psx_mod_read_byte(TEAMS + T_LOST) != 0, p2_lost = psx_mod_read_byte(TEAMS + TEAM_STRIDE + T_LOST) != 0;
        int won = p2_lost && !p1_lost;
        if (challenge) {
            int fighter = challenge_side() ? mt.opponent : bracket.player;
            if (challenge_side()) won = p1_lost && !p2_lost;
            int more = challenge_finish(won, screen_key(fighter), screen_name(fighter));
            if (more) {
                tmst_bracket_player_result(&bracket, 1);
                mt.match = tmst_bracket_player_match(&bracket);
                mt.opponent = challenge_opponent(tmst_bracket_opponent(&bracket));
            }
            mt.outcome = more ? NEXT_MATCH : challenge_passed() ? CHAMPION : ELIMINATED;
            mt.flow = FLOW_BETWEEN; mt.confirmed = more; mt.cover = 1; mt.previous = 0;
            mt.scr = more ? SCR_NONE : SCR_END; mt.scr_at = tm.frames;
            tmst_menu_select_next_time(menu_row);
            return;
        }
        uint32_t decided = tmst_bracket_player_result(&bracket, won);
        /* Lost to the boss's second form (the first one down): it is the winner. */
        if (!won && mt.second >= 0 && p2_lost) bracket.winner[mt.match] = mt.second;
        mt.fresh = decided; mt.shown |= decided;
        for (int m = 0; m < TMST_BRACKET_MATCHES; m++)
            if (decided >> m & 1) {
                int a, b; tmst_bracket_fighters(&bracket, m, &a, &b);
                tmst_log("tournament:   match %d: %s beats %s", m + 1, fighter_name(bracket.winner[m]),
                         fighter_name(bracket.winner[m] == a ? b : a));
            }
        mt.outcome = !won ? ELIMINATED : tmst_bracket_champion(&bracket) >= 0 ? CHAMPION : NEXT_MATCH;
        if (!won) {
            mt.shown |= tmst_bracket_finish(&bracket);
            tmst_log("tournament: %s is out, %s wins the tournament", fighter_name(bracket.player),
                     fighter_name(tmst_bracket_champion(&bracket)));
        } else if (mt.outcome == CHAMPION) {
            tmst_log("tournament: %s wins %s", fighter_name(bracket.player), tmst_tourney(tm.tourney)->name);
            mt.unlocked = tmst_progress_win(&progress, tm.tourney);
            if (!tmst_progress_save(&progress, progress_file)) tmst_log("tournament: %s not written", progress_file);
            else tmst_log("tournament: progress written (won 0x%x)", progress.won);
        } else {
            mt.match = tmst_bracket_player_match(&bracket); mt.opponent = tmst_bracket_opponent(&bracket);
        }
        /* The cover from this very frame: the results are never seen. */
        mt.flow = FLOW_BETWEEN; mt.confirmed = 0; mt.cover = 1; mt.previous = 0; mt.scr = SCR_RESULT; mt.scr_at = tm.frames;
        if (menu_row >= 0) tmst_menu_select_next_time(menu_row);
        return;
    }
    /* Left without results (the pause's RESET): the tournament is dropped. */
    if (screen == TITLE || screen == MENU) {
        if (challenge) {
            /* Pause RESET. Drive the native transition back under the cover, without a result. */
            restore_ai_level();
            mt.flow = FLOW_BETWEEN; mt.outcome = QUIT; mt.confirmed = 1;
            mt.cover = 1; mt.scr = SCR_NONE; mt.previous = 0; mt.hold = 0;
            tmst_menu_select_next_time(menu_row);
        } else end_tournament("left the match");
    }
}

/* Between the matches: the cover from the results on (they are not shown:
 * CROSS on them, and the game goes straight back to the grid), the game
 * driven to the grid (else START in the attract loop: NAMCO PRESENTS, the
 * records, the demo; the menu's row), where the player's START is waited
 * for. The tournament over, the main menu is where it ends. */
static void between_tick(unsigned screen) {
    if (!mt.cover && !mt.stalled) {
        mt.cover = 1; mt.previous = 0;                   /* a button held from before is no press */
        mt.scr = SCR_RESULT; mt.scr_at = tm.frames;
    }
    mt.hold = 0;
    /* The results are not shown: START on them (from their phase 2, read at
     * 0x800EEEF8) continues, straight back to the grid (12, 8, 10). */
    if (screen == RESULTS && psx_mod_read_half(PHASE) >= RESULTS_READS) mt.hold = tm.frames / 4 & 1 ? 0 : B_START;
    if (psx_mod_read_word(MODE) == ATTRACT && screen != MENU && screen != BOOT_LOADING)
        mt.hold = tm.frames / 4 & 1 ? 0 : B_START;
    if (!challenge && screen == MENU && mt.outcome != NEXT_MATCH) {
        if (mt.confirmed) end_tournament("back to the main menu");
        return;
    }
    if (challenge && screen == TITLE) mt.hold = tm.frames / 4 & 1 ? 0 : B_START;
    if (screen == MENU && tmst_menu_highlighted(menu_row)) mt.hold = tm.frames / 4 & 1 ? 0 : B_CROSS;
}

/* What happens under the cover, logged as it changes; nothing changing for
 * ten seconds (but the wait for START) lifts the cover and lets the player's
 * buttons through with the mod's, to see where the way back stopped. */
static void between_watch(unsigned screen) {
    unsigned state = team_grid() ? psx_mod_read_word(block(0)) & 0xff : 0xff, phase = psx_mod_read_half(PHASE);
    unsigned key = screen | phase << 8 | state << 16 | (unsigned)(tm.view * 8 + mt.step) << 24;
    if (key != mt.watch_key) {
        mt.watch_key = key; mt.watch_since = tm.frames;
        tmst_log("tournament: between: screen %u phase %u mode %u grid %u view %d step %d", screen, phase,
                 psx_mod_read_word(MODE), state, tm.view, mt.step);
        return;
    }
    if (!mt.confirmed) mt.watch_since = tm.frames;      /* the player looking at the screens: no stop */
    if (mt.cover && screen != RESULTS && tm.frames - mt.watch_since > 600) {
        mt.cover = 0; mt.stalled = 1;
        unsigned id = mt.pick >> 2;
        unsigned cell = 0;
        while (cell < 21 && grid_character(cell) != id) cell++;
        tmst_log("tournament: the way back stopped (screen %u phase %u mode %u grid %u count %u view %d step %d "
                 "page %d cursor %u,%u pick 0x%x cell %u, menu row %d highlighted %d), the cover lifted", screen, phase,
                 psx_mod_read_word(MODE), state, psx_mod_read_word(block(0) + B_COUNT), tm.view, mt.step,
                 tekken3_ttt1_selector_page ? tekken3_ttt1_selector_page() : -1, psx_mod_read_word(block(0) + B_X),
                 psx_mod_read_word(block(0) + B_Y), mt.pick, cell, menu_row, tmst_menu_highlighted(menu_row));
    }
}

/* The MOVESET card's choices for a native (L1, 2026-11-12): Tekken 3's
 * moves, then each line of the Expanded's natives.txt for it, read as
 * src/tekken3_native_moves.c reads them (it has no call that says them): the
 * optional fourth column the source ("ttt1" without), "dr" only with the
 * Tekken 5 DR Content mod on, a line only with its <Name>-<SOURCE>-combat.jmv,
 * at most 4. Its card turns through them in that order, round. A source
 * we do not know shows as its own name. */
extern int tekken3_dr_content_enabled(void) __attribute__((weak));
enum { MOVES_MAX = 5, MOVES_NAME = 24 };
static struct { int read; unsigned char n[STOCK]; char name[STOCK][MOVES_MAX][MOVES_NAME]; } moves;
static void moves_read(void) {
    if (moves.read) return;
    moves.read = 1;
    for (unsigned id = 0; id < STOCK; id++) { moves.n[id] = 1; snprintf(moves.name[id][0], MOVES_NAME, "TEKKEN 3"); }
    const char *root = tekken3_ttt1_asset_root ? tekken3_ttt1_asset_root() : NULL;
    char path[1024], line[96];
    if (!root || snprintf(path, sizeof path, "%s/natives.txt", root) >= (int)sizeof path) return;
    FILE *f = fopen(path, "rb");
    if (!f) return;
    while (fgets(line, sizeof line, f)) {
        unsigned id, moveset; char key[32], source[24] = "ttt1";
        if (sscanf(line, "%u %31s %u %23s", &id, key, &moveset, source) < 3 || id >= STOCK || moves.n[id] >= MOVES_MAX) continue;
        if (!strcmp(source, "dr") && !(tekken3_dr_content_enabled && tekken3_dr_content_enabled())) continue;
        char tag[24], combat[1024];
        for (int i = 0; i < 24; i++) tag[i] = (char)toupper((unsigned char)source[i]);
        key[0] = (char)toupper((unsigned char)key[0]);
        if (snprintf(combat, sizeof combat, "%s/%s-%s-combat.jmv", root, key, tag) >= (int)sizeof combat) continue;
        FILE *c = fopen(combat, "rb");
        if (!c) continue;
        fclose(c);
        char *name = moves.name[id][moves.n[id]++];
        snprintf(name, MOVES_NAME, "%s", !strcmp(source, "ttt1") ? "TEKKEN TAG TOURNAMENT" : !strcmp(source, "dr") ? "TEKKEN 5 DR" : tag);
        tmst_log("tournament: %s's moveset %u: %s", key, (unsigned)moves.n[id] - 1, name);
    }
    fclose(f);
}
static int moves_count(unsigned id) { moves_read(); return id < STOCK ? moves.n[id] : 1; }
static const char *moves_name(unsigned id, int k) {
    return k > 0 && k < moves_count(id) ? moves.name[id][k] : "TEKKEN 3";
}

/* The player's fighter picked again on the grid: its page, the cursor on its
 * cell, its costume's button, the MOVESET card confirmed where it shows. */
static void pick_tick(void) {
    unsigned id = mt.pick >> 2, costume = mt.pick & 3, t = tm.frames - mt.step_at;
    int page = tekken3_ttt1_selector_page ? tekken3_ttt1_selector_page() : -1;
    mt.hold = 0;
    if (!mt.confirmed || psx_mod_read_word(block(0)) != CHOOSING || psx_mod_read_word(block(0) + B_COUNT)) return;
    if (mt.cover && (mt.scr == SCR_ZOOM || (mt.scr == SCR_MATCH && tm.frames - mt.scr_at < MATCH_HOLD))) return;
    switch (mt.step) {
    case STEP_SETTLE:
        if (t >= 20) { mt.step = STEP_PAGE; mt.step_at = tm.frames; }
        break;
    case STEP_PAGE:
        /* The Tag page for a guest, the DR page (2, R2 once more) for a DR
         * character (issue #39). */
        if (page >= 0 && page != (is_dr(id) ? 2 : id >= GUEST_FIRST)) {
            if (t < 4) mt.hold = B_R2;
            else if (t >= 24) mt.step_at = tm.frames;
        } else { mt.step = STEP_CURSOR; mt.step_at = tm.frames; }
        break;
    case STEP_CURSOR: {
        unsigned cell = 0;
        while (cell < 21 && grid_character(cell) != id) cell++;
        if (cell == 21 || ++mt.tries > 3) {
            tmst_log("tournament: %s not picked on the grid", fighter_name(bracket.player));
            tm.view = VIEW_LIST; tm.version++; tm.armed = 0; end_tournament("the fighter not picked");
            break;
        }
        psx_mod_write_word(block(0) + B_X, cell % 7); psx_mod_write_word(block(0) + B_Y, cell / 7);
        mt.step = STEP_COSTUME; mt.step_at = tm.frames;
        break;
    }
    case STEP_COSTUME:
        /* The player's own button (issue #14): the Expanded's model follows
         * the key, not the costume alone (square / triangle both costume 0,
         * triangle the RP model; R1 the third costume, triangle to the game). */
        if (t >= 6 && t < 10) mt.hold = mt.key ? mt.key : costume_button[costume];
        if (t >= 30) { mt.step = STEP_CARD; mt.step_at = tm.frames; }
        break;
    case STEP_CARD:                           /* the pick not taken yet: the card is up, on the player's moves */
        if (id < STOCK && tekken3_native_moves_available && tekken3_native_moves_available(id)) {
            /* RIGHT as often as the card is from the choice (4 frames down,
             * 4 up each), then CROSS. The card opens where the Expanded's
             * stands, within this native's choices. */
            int n = moves_count(id), now = mt.want_now < n ? mt.want_now : n - 1;
            int turns = ((mt.want - now) % n + n) % n;            if ((int)t < turns * 8 && t % 8 < 4) mt.hold = B_RIGHT;
            if ((int)t >= turns * 8 + 6 && (int)t < turns * 8 + 10) { mt.hold = B_CROSS; mt.want_now = mt.want; }
        }
        if (t >= 60) { mt.step = STEP_CURSOR; mt.step_at = tm.frames; }
        break;
    }
}

static int card_open;
static unsigned card_id;                      /* the native whose card is open */
static uint16_t grid_key;                     /* the last pick's button on the grid (issue #14), 0 none */
static uint16_t screen_input(uint16_t buttons) {
    uint16_t pressed = (uint16_t)~buttons, edges = pressed & tm.previous;    /* previous: last read's released bits */
    tm.previous = buttons;
    const uint16_t none = 0xffff;
    if (tm.exiting) return (uint16_t)~(B_START | B_SELECT);                 /* the game's own way out */
    /* The team size prompt, answered for the player: 1 against 1, pressed
     * for 4 frames, released for 4 (the pad may be read more than once a frame). */
    if (psx_mod_read_word(block(0)) == SIZE_PROMPT) {
        /* The cover waits for START, and for its release: Team Battle reads
         * START from the pad itself (0x80053968, not through the filters)
         * and on the grid it draws a random team. */
        if (mt.flow == FLOW_BETWEEN && (!mt.confirmed || !(mt.previous & B_START))) return none;
        psx_mod_write_word(block(0) + B_SIZE, 1); psx_mod_write_word(block(1) + B_SIZE, 1);
        return tm.frames / 4 & 1 ? none : (uint16_t)~B_CROSS;
    }
    if (mt.flow == FLOW_BETWEEN) return mt.stalled ? (uint16_t)(buttons & ~mt.hold) : (uint16_t)~mt.hold;   /* the player's fighter again */
    /* A view just changed: nothing of the button that changed it goes on. */
    if (!tm.armed) {
        if (pressed & (B_FACE | B_SELECT | B_START)) return none;
        tm.armed = 1;
    }
    if (tm.view == VIEW_LIST) {
        if (challenge) {
            int dir = edges & B_DOWN ? 1 : edges & B_UP ? -1 : edges & B_RIGHT ? 5 : edges & B_LEFT ? -5 : 0;
            int action = challenge_menu(dir, edges & B_CROSS, edges & B_CIRCLE);
            if (dir || (edges & (B_CROSS | B_CIRCLE))) tm.version++;
            if (action < 0) exit_to_menu();
            if (action > 0) {
                tm.tourney = TMST_TOURNEY_FREE; tm.view = VIEW_GRID;
                tm.version++; tm.armed = 0; grid_key = 0;
                if (unified() && tmst_unified_select_set_allowed) tmst_unified_select_set_allowed(unified_allowed);
            }
            return none;
        }
        int moved = tm.sel;
        if (edges & B_UP) moved = (tm.sel + TMST_TOURNEYS - 1) % TMST_TOURNEYS;
        if (edges & B_DOWN) moved = (tm.sel + 1) % TMST_TOURNEYS;
        if (moved != tm.sel) { tm.sel = moved; tm.version++; }
        if ((edges & B_CROSS) && tmst_progress_open(&progress, tm.sel) && playable(tm.sel)) {
            tm.tourney = tm.sel; tm.view = VIEW_GRID; tm.version++; tm.armed = 0; grid_key = 0;
            if (unified() && tmst_unified_select_set_allowed) tmst_unified_select_set_allowed(unified_allowed);
            tmst_log("tournament: %s chosen", tmst_tourney(tm.tourney)->name);
        }
        if (edges & B_CIRCLE) exit_to_menu();
        restrict_grid(tm.sel);                /* the grid above shows the highlighted tournament's fighters */
        return none;
    }
    if (tm.view == VIEW_GRID) {
        if (challenge && challenge_player()) return none;
        if (edges & B_SELECT && !card_open) {
            tm.view = VIEW_LIST; tm.version++; tm.armed = 0;
            if (unified() && tmst_unified_select_set_allowed) tmst_unified_select_set_allowed(NULL);
            return none;
        }
        restrict_grid(tm.tourney);
        uint16_t out = buttons | B_SELECT | B_START;
        unsigned under = cursor_fighter();
        /* R1, as the Expanded turns it (turn_keys): a native whose third
         * costume is unlocked (0x80097EF4) and that has a TTT1 RP model. */
        int r1 = under < STOCK && (psx_mod_read_word(THIRD_COSTUMES) >> under & 1) && tekken3_ttt1_native_rp_model &&
                 tekken3_ttt1_native_rp_model(under);
        uint16_t picks = (uint16_t)(edges & (B_FACE | (r1 ? B_R1 : 0)));
        if (pressed & B_SQUARE) picks &= (uint16_t)~B_TRIANGLE;     /* square with triangle: Devil Jin's */
        if (!unified() && (pressed & (B_FACE | B_R1)) && !allowed_id(tm.tourney, under)) out |= B_FACE | B_R1;   /* refused */
        /* The MOVESET card (natives with TTT1 moves): opened by the pick's
         * button, LEFT / RIGHT turn it, CROSS or START takes it, CIRCLE or
         * SELECT closes it, as the Expanded's (issue #14). The Expanded draws it over the team panel, under ours:
         * shown in ours (tournament_prims). */
        else if (card_open) {                 /* as the Expanded's card turns: round, kept when closed */
            int n = moves_count(card_id);
            out = buttons;                    /* START and SELECT go on to the Expanded's card */
            if (edges & B_RIGHT) { mt.card_now = (mt.card_now + 1) % n; tm.version++; }
            if (edges & B_LEFT) { mt.card_now = (mt.card_now + n - 1) % n; tm.version++; }
            if (edges & (B_CROSS | B_START)) { card_open = 0; tm.version++; mt.want = mt.want_now = mt.card_now; }
            else if (edges & (B_CIRCLE | B_SELECT)) { card_open = 0; tm.version++; mt.want_now = mt.card_now; grid_key = 0; }
        } else if (picks) {
            /* The pick's button, kept for the picks before each match
             * (pick_tick; issue #14): R1 first, else the lowest face bit, as
             * the Expanded's record_key. */
            grid_key = picks & B_R1 ? B_R1 : (uint16_t)(picks & -picks);
            if (under < STOCK && tekken3_native_moves_available && tekken3_native_moves_available(under)) {
                card_open = 1; card_id = under; tm.version++;
                mt.card_now = mt.want_now < moves_count(under) ? mt.want_now : moves_count(under) - 1;
            }
        }
        return out;
    }
    return buttons;                           /* picked: the MOVESET card and the game's own way on */
}

/* A run from its first match, the bracket drawn: the grid waits under the
 * cover, where pick_tick picks the player's fighter (mt.pick) again. */
static int story_load(int tourney);
static void begin_run(void) {
    mt.shown = mt.fresh = 0; mt.unlocked = -1;
    mt.match = tmst_bracket_player_match(&bracket); mt.opponent = tmst_bracket_opponent(&bracket);
    mt.flow = FLOW_BETWEEN; mt.outcome = NEXT_MATCH; mt.cover = 1; mt.confirmed = 0; mt.previous = 0;
    mt.story_done = 0;
    if (challenge) {
        run_bracket = bracket;
        challenge_start();
        mt.opponent = challenge_opponent(mt.opponent);
        mt.confirmed = 1; mt.scr = SCR_NONE;
    } else mt.scr = story_load(tm.tourney) ? SCR_STORY : SCR_DRAW;
    mt.scr_at = tm.frames; mt.step = STEP_SETTLE; mt.step_at = tm.frames; mt.tries = 0;
}
/* The choice under Challenge Mode's result. The game is on its way back to
 * the grid meanwhile: open already, it is given the fighter here; else as
 * it opens (tick), as between two matches. */
static void after_challenge(int action) {
    int again = action == CHALLENGE_RETRY;
    if (again) bracket = run_bracket;
    else if (action == CHALLENGE_NEXT) {
        if (challenge_next()) mt.outcome = CHOOSE_SIDE;
        else again = start_bracket(mt.pick >> 2, mt.pick & 3);
    }
    tmst_log("tournament: challenge %s", again ? "started again" : mt.outcome == CHOOSE_SIDE ? "side select" : "menu");
    if (!again) { mt.confirmed = 1; return; }
    begin_run();
    if (tm.active) { tm.view = VIEW_GRID; tm.sel = tm.tourney; tm.version++; }
}

/* The player's buttons on the cover: START (or CROSS) skips an animation,
 * then goes on; CIRCLE asks to leave the tournament (CROSS yes, CIRCLE no).
 * Under the cover the game has only the buttons pressed for it. */
static void cover_input(uint16_t buttons) {
    uint16_t edges = (uint16_t)~buttons & mt.previous;
    mt.previous = buttons;
    if (!mt.cover) return;
    int go = (edges & (B_START | B_CROSS)) != 0;
    if (challenge && mt.scr == SCR_END && !mt.confirmed) {
        if (tm.frames - mt.scr_at < CHALLENGE_GUARD) return;    /* the fight's last presses */
        if (edges & (B_DOWN | B_UP)) {
            challenge_scroll(edges & B_DOWN ? 1 : -1);
            tm.version++;
        }
        int action = challenge_result_input(edges & B_RIGHT ? 1 : edges & B_LEFT ? -1 : 0, go, edges & B_CIRCLE);
        if (edges & (B_RIGHT | B_LEFT)) tm.version++;
        if (action != CHALLENGE_WAIT) after_challenge(action);
        return;
    }
    if (mt.scr == SCR_STORY) {               /* START skips it; at its end CROSS (or START) starts the draw */
        if ((edges & B_START) || (mt.story_done && (edges & B_CROSS))) {
            tmst_log("tournament: the story %s", mt.story_done ? "read" : "skipped");
            mt.scr = SCR_DRAW; mt.scr_at = tm.frames;
        }
        return;
    }
    if ((mt.scr == SCR_DRAW || mt.scr == SCR_RESULT) && go) mt.scr_at = 0;     /* to its end */
    else if (mt.scr == SCR_WAIT && go) { mt.confirmed = 1; mt.scr = SCR_ZOOM; mt.scr_at = tm.frames; }
    else if (mt.scr == SCR_WAIT && (edges & B_CIRCLE)) { mt.scr = SCR_ASK; tm.version++; }
    else if (mt.scr == SCR_ASK && (edges & B_CROSS)) {
        mt.outcome = QUIT; mt.confirmed = 1; mt.scr = SCR_END;
        tmst_log("tournament: left by the player");
    } else if (mt.scr == SCR_ASK && (edges & B_CIRCLE)) mt.scr = SCR_WAIT;
    else if (mt.scr == SCR_END && go) mt.confirmed = 1;
}
static uint16_t input(int player, uint16_t buttons) {
    if (!on) return buttons;
    /* The boss intro: START skips it; nothing reaches the game meanwhile
     * (its pause would hold the cinematic). */
    if (intro.playing) {
        if (player == 0) {
            uint16_t edges = (uint16_t)~buttons & intro.previous;
            intro.previous = buttons;
            if ((edges & B_START) && !intro.skip) { intro.skip = 1; tmst_log("tournament: the boss intro skipped"); }
        }
        return 0xffff;
    }
    if (right_pad.active && psx_mod_read_word(SCREEN) == FIGHT) {
        if (player == 1) return right_pad.buttons;
        if (player == 0) {
            right_pad.buttons = buttons;
            /* A connected second slot may not be sampled (e.g. a P1
             * override). Feed it here too, before the next game poll. */
            tmst_compat_pad_set(1,1,right_pad.borrowed ? tmst_input_run(1,buttons) : buttons);
            return 0xffff;
        }
    }
    if (rival_pad.on && player == 1) return rival_pad.buttons;
    /* One player: the second pad does nothing till the Challenge is left. */
    if (challenge && player == 1 && (tm.active || mt.flow != FLOW_NONE)) return 0xffff;
    if (challenge && player == 0 && mt.flow == FLOW_MATCH && psx_mod_read_word(SCREEN) == FIGHT &&
        psx_mod_read_half(PHASE) == 8 && tmst_pause_kind() == TMST_PAUSE_NONE)
        return challenge_buttons(buttons);
    if (mt.flow == FLOW_BETWEEN && player == 0) cover_input(buttons);
    if (mt.flow == FLOW_BETWEEN && (mt.cover || mt.stalled) && !tm.active)
        return player != 0 ? 0xffff : mt.stalled ? (uint16_t)(buttons & ~mt.hold) : (uint16_t)~mt.hold;
    if (tm.active && tm.exiting && !team_grid()) release_wait = 1;
    if (tm.active && release_wait) return buttons | B_START | B_SELECT | B_CROSS | B_CIRCLE;
    if (!tm.active) {
        if (!release_wait) return buttons;
        const uint16_t keys = B_START | B_SELECT | B_CROSS | B_CIRCLE;
        if (player == 0 && (buttons & keys) == keys) release_wait = 0;
        return buttons | keys;
    }
    return player == 0 ? screen_input(buttons) : 0xffff;
}

/* ---- the drawing ------------------------------------------------------------------ */
/* As the Jukebox: the screen's name in the selector's own title font on a red
 * band over the Team Battle title, a half see-through dark panel over the
 * teams under the grid (the game's primitives there moved out of sight), and
 * a picture of 1024 x 392 texels on the screen's rows 284..480 in the
 * UI font (Fira Sans). The title font: page (832,0) 4 bpp, palette (336,505), cells
 * of 14 x 24 from u 172, six to a row: 1..9, A..Z, !. */
enum { CENTRE_X = 184, FONT_PAGE = 832 / 64, FONT_CLUT = (505 << 6) | (336 / 16),
       GLYPH_W = 14, GLYPH_H = 24, ADVANCE = 13, PANEL_TOP = 256, BANNER_TOP = 24, BANNER_H = 32,
       PANEL = 0x140c10, BANNER = 0x1018a8, HIDE_FROM_Y = 256, BACKDROP_W = 300,
       WHITE_CLUT = (505 << 6) | (352 / 16), FIGHT_X = 28, FIGHT_Y = 42 };
/* A line of the title font from x (align 0), centred on x (1) or ending at
 * x (2), scaled by num/den, tinted (0x808080 as it is). Characters it lacks
 * (0, punctuation) leave their room. In the game's own packets: the
 * Expanded draws the arcade HUD's finer cells of the letters. */
static int font_width(const char *s, int num, int den) {
    int n = (int)strlen(s);
    return n ? (n * ADVANCE + (GLYPH_W - ADVANCE)) * num / den : 0;
}
/* The game's letters have no apostrophe (JIN'S REVENGE): a stroke in a black edge. */
static void apostrophe(TmstPrims *k, int x, int y, uint32_t bgr) {
    for (int edge = 1; edge >= 0; edge--) {
        tmst_prim_room(k, 3);
        tmst_prim_word(k, 0x60000000u | (edge ? 0 : bgr));
        tmst_prim_word(k, tmst_xy(x - edge, y - edge));
        tmst_prim_word(k, tmst_xy(2 + 2 * edge, 4 + 2 * edge));
    }
}
static void font_line_in(TmstPrims *k, const char *s, int x, int y, int align, int num, int den, uint32_t tint,
                         uint32_t clut) {
    int advance = ADVANCE * num / den, w = GLYPH_W * num / den, h = GLYPH_H * num / den;
    x -= align == 1 ? font_width(s, num, den) / 2 : align == 2 ? font_width(s, num, den) : 0;
    tmst_prim_as_game(k, 1);
    for (; *s; s++, x += advance) {
        int i = tmst_title_glyph(*s);
        if (*s == '\'') apostrophe(k, x + w / 2 - 1, y + 1, 0xffffff);
        if (i < 0) continue;
        tmst_prim_room(k, 9);
        tmst_prim_word(k, 0x2c000000u | tint);
        tmst_prim_word(k, tmst_xy(x, y)); tmst_prim_word(k, tmst_title_uv(i, 0, 0) | clut << 16);
        tmst_prim_word(k, tmst_xy(x + w, y)); tmst_prim_word(k, tmst_title_uv(i, GLYPH_W, 0) | (uint32_t)FONT_PAGE << 16);
        tmst_prim_word(k, tmst_xy(x, y + h)); tmst_prim_word(k, tmst_title_uv(i, 0, GLYPH_H));
        tmst_prim_word(k, tmst_xy(x + w, y + h)); tmst_prim_word(k, tmst_title_uv(i, GLYPH_W, GLYPH_H));
    }
    tmst_prim_as_game(k, 0);
}
static void font_line(TmstPrims *k, const char *s, int x, int y, int align, int num, int den, uint32_t tint) {
    font_line_in(k, s, x, y, align, num, den, tint, FONT_CLUT);
}
/* The Skin Selector's arrow, pointing left (dir 1) or right (-1). */
static void say_arrow(TmstPrims *k, int x, int y, int dir) {
    for (int edge = 1; edge >= 0; edge--) {
        tmst_prim_room(k, 4);
        tmst_prim_word(k, 0x20000000u | (edge ? 0x101010 : 0x3040f0));
        tmst_prim_word(k, tmst_xy(x - 2 * edge * dir, y));
        tmst_prim_word(k, tmst_xy(x + (8 + 2 * edge) * dir, y - 6 - 3 * edge));
        tmst_prim_word(k, tmst_xy(x + (8 + 2 * edge) * dir, y + 6 + 3 * edge));
    }
}
static void flat(TmstPrims *k, uint32_t colour, int x, int y, int w, int h) {
    tmst_prim_room(k, 3);
    tmst_prim_word(k, 0x60000000u | colour); tmst_prim_word(k, tmst_xy(x, y)); tmst_prim_word(k, tmst_xy(w, h));
}
static void shaded_band(TmstPrims *k, int x0, int x1, int y, int h, uint32_t a, uint32_t b) {
    tmst_prim_room(k, 8);
    tmst_prim_word(k, 0x38000000u | a); tmst_prim_word(k, tmst_xy(x0, y));
    tmst_prim_word(k, b);               tmst_prim_word(k, tmst_xy(x1, y));
    tmst_prim_word(k, a);               tmst_prim_word(k, tmst_xy(x0, y + h));
    tmst_prim_word(k, b);               tmst_prim_word(k, tmst_xy(x1, y + h));
}
static int pic_on; /* A cover or a Challenge list is up. */
static int showing(void) { return tm.active && (tm.view == VIEW_LIST || tm.view == VIEW_GRID || tm.exiting); }
static const char *boss_name(int t);
static void hud_prims(TmstPrims *k);
static void hint_prims(TmstPrims *k);
/* Under the cover's picture: black, and the match in the UI font (Fira
 * Sans; scale 2: capitals 24 tall, 1: 12), seen only where the picture is
 * not (a screen without a list to draw on, the picture given up to the
 * stage engine). y: the line's top, the capitals 2 (1) below it, where the
 * old font's were centred. */
enum { BIG = 2, SMALL = 1, GOLD = 0x30a0c0, WHITE = 0x808080, GREY = 0x505050 };
static void cover_line(TmstPrims *k, int y, const char *s, int scale, uint32_t tint) {
    tmst_ui_prim_text(k, CENTRE_X - tmst_ui_prim_width(s, scale) / 2, y + scale, s, scale, tint);
}
static void cover_prims(TmstPrims *k) {
    flat(k, 0x000000, -128, 0, 624, 480);
    if (challenge || mt.flow == FLOW_MATCH || mt.outcome != NEXT_MATCH || mt.match < 0) return;   /* the fight just over: black */
    cover_line(k, 100, round_names[tmst_bracket_round(mt.match)], BIG, GOLD);
    cover_line(k, 170, fighter_name(bracket.player), BIG, WHITE);
    cover_line(k, 215, "VS", SMALL, GREY);
    cover_line(k, 245, fighter_name(mt.opponent), BIG, WHITE);
}
/* The Challenge's NIGHTMARE: the whole screen darkened by `dark` of 255, the
 * bars, the clocks and the wide screen's sides too (taken off the picture,
 * B - F; the Challenge's own picture lies under it, TMST_OVERLAY_UNDER). */
static void darkness(TmstPrims *k, int dark) {
    if (dark <= 0) return;
    tmst_prim_room(k, 4);
    tmst_prim_word(k, 0xe1000440u);
    tmst_prim_word(k, 0x62000000u | (uint32_t)dark * 0x010101u);
    tmst_prim_word(k, tmst_xy(-128, 0)); tmst_prim_word(k, tmst_xy(624, 480));
}
static void tournament_prims(TmstPrims *k) {
    if (challenge && !mt.cover && showing() && tm.view == VIEW_LIST) return;
    /* The loading screen: for its first frames the grid goes on drawing its
     * way out, black over it until a list holds the VS portraits (the
     * visitor walks a list before this builds our part of it). Then the
     * banner: the round, where the game writes FIGHT 1 (its letters gone,
     * fight_letters), in the font's white palette. */
    if (mt.flow == FLOW_MATCH && mt.match >= 0 && psx_mod_read_word(SCREEN) == LOADING) {
        if (!mt.loading_vs) { flat(k, 0x000000, -128, 0, 624, 480); return; }     /* still the grid's lists */
        font_line_in(k, challenge ? challenge_title() : round_names[tmst_bracket_round(mt.match)], FIGHT_X, FIGHT_Y, 0, 1, 1, 0x808080, WHITE_CLUT);
        return;
    }
    if (mt.cover) { cover_prims(k); return; }
    /* The fight's last list: built in the fight, handed to the GPU once the
     * game has left it (screen 18, then 1: no list more for a while, this
     * one standing still): black already. */
    unsigned now = psx_mod_read_word(SCREEN);
    if (mt.flow == FLOW_MATCH && mt.life_set && (now == AFTER_FIGHT || now == BOOT_LOADING)) {
        flat(k, 0x000000, -128, 0, 624, 480);
        return;
    }
    if (mt.flow == FLOW_MATCH && now == FIGHT) {
        if (challenge) darkness(k,challenge_darkness());
        hud_prims(k);
        return;
    }
    if (!showing()) return;                       /* another mod's picture */
    tmst_prim_room(k, 1);
    tmst_prim_word(k, 0xe1000600u | FONT_PAGE);
    if (challenge) {
        /* Opaque vertical navy gradient over Team Battle's burgundy panel. */
        tmst_prim_room(k, 8);
        tmst_prim_word(k, 0x38130402u); tmst_prim_word(k, tmst_xy(-128,PANEL_TOP));
        tmst_prim_word(k, 0x130402); tmst_prim_word(k, tmst_xy(496,PANEL_TOP));
        tmst_prim_word(k, 0x451906); tmst_prim_word(k, tmst_xy(-128,480));
        tmst_prim_word(k, 0x451906); tmst_prim_word(k, tmst_xy(496,480));
    } else {
        tmst_prim_room(k, 3);
        tmst_prim_word(k, 0x62000000u | PANEL); tmst_prim_word(k, tmst_xy(-128, PANEL_TOP)); tmst_prim_word(k, tmst_xy(624, 480 - PANEL_TOP));
    }
    int inner = 112;
    uint32_t banner = challenge ? 0xb05014 : BANNER;
    flat(k, banner, -128, BANNER_TOP, 128, BANNER_H);
    shaded_band(k, 0, CENTRE_X - inner, BANNER_TOP, BANNER_H, banner, 0x000000);
    flat(k, 0x000000, CENTRE_X - inner, BANNER_TOP, 2 * inner, BANNER_H);
    shaded_band(k, CENTRE_X + inner, 368, BANNER_TOP, BANNER_H, 0x000000, banner);
    flat(k, banner, 368, BANNER_TOP, 128, BANNER_H);
    if (challenge) tmst_title_centred(k, "CHALLENGE MODE", 28, 92, TMST_TITLE_WHITE);
    else tmst_title_centred(k, "TOURNAMENT MODE", 28, 100, TMST_TITLE_WHITE);
    char line[96];
    if (tm.view == VIEW_LIST || (tm.exiting && tm.view != VIEW_GRID)) {
        tmst_title_centred(k, "CHOOSE A TOURNAMENT", 262, 60, TMST_TITLE_WHITE);
        for (int t = 0; t < TMST_TOURNEYS; t++) {
            int y = 288 + t * 32, open = tmst_progress_open(&progress, t), ok = playable(t), chosen = t == tm.sel;
            if (chosen) {                              /* the highlight, see-through red */
                tmst_prim_room(k, 3);
                tmst_prim_word(k, 0x62000000u | (open && ok ? 0x2020a0u : 0x302830u));
                tmst_prim_word(k, tmst_xy(12, y - 3)); tmst_prim_word(k, tmst_xy(344, 31));
            }
            int level = !open ? 48 : !ok ? 72 : chosen ? 128 : 104;
            tmst_title_say_dim(k, tmst_tourney(t)->name, 22, y, 60, TMST_TITLE_GOLD, level);
            snprintf(line, sizeof line, "FINAL BOSS %s", open ? boss_name(t) : "");
            tmst_title_say_dim(k, line, 30, y + 16, 40, TMST_TITLE_WHITE, level);
            const char *state = !open ? "LOCKED" : !ok ? "NOT AVAILABLE" : (progress.won >> t & 1) ? "WON" : "";
            if (open && ok && *state) tmst_title_say_dim(k, state, 346 - tmst_title_width(state, 50), y + 2, 50, TMST_TITLE_GOLD, level);
            else if (*state) font_line(k, state, 346, y + 2, 2, 1, 2, !open ? 0x2020a0 : 0x484848);
        }
    } else if (tm.view == VIEW_GRID && card_open) {      /* the MOVESET card, as the Expanded's */
        int sway = (int)(tm.frames % 60 < 30 ? tm.frames % 60 : 60 - tm.frames % 60) / 8;
        if (challenge) {
            tmst_title_centred(k, "MOVESET", 271, 95, TMST_TITLE_GOLD);
            tmst_title_centred(k, moves_name(card_id, mt.card_now), 312, 80, TMST_TITLE_SILVER);
            int widest = 0;                    /* the arrows clear of every name, standing still */
            for (int i = 0; i < moves_count(card_id); i++) {
                int w = tmst_title_width(moves_name(card_id, i), 80);
                if (w > widest) widest = w;
            }
            widest = widest > 310 ? 155 : widest / 2;
            say_arrow(k, CENTRE_X - widest - 18 - sway, 321, 1);
            say_arrow(k, CENTRE_X + widest + 18 + sway, 321, -1);
            hint_prims(k);
            return;
        }
        tmst_title_centred(k, "MOVESET", 266, 60, TMST_TITLE_GOLD);
        tmst_title_centred(k, moves_name(card_id, mt.card_now), 300, 100, TMST_TITLE_SILVER);
        tmst_ui_prim_text(k, 14 - sway, 300, "<", 2, 0x3040f0);        /* the UI font's, as tall as the title's line */
        tmst_ui_prim_text(k, 342 + sway, 300, ">", 2, 0x3040f0);
    } else if (challenge && tm.view == VIEW_GRID) {
        tmst_title_centred(k, challenge_title(), 271, 95, TMST_TITLE_GOLD);
        tmst_title_centred(k, "CHOOSE YOUR FIGHTER", 312, 80, TMST_TITLE_SILVER);
    } else if (tm.view == VIEW_GRID) {
        tmst_title_centred(k, tmst_tourney(tm.tourney)->name, 266, 60, TMST_TITLE_GOLD);
        snprintf(line, sizeof line, "FINAL BOSS %s", boss_name(tm.tourney));
        tmst_title_centred(k, line, 300, 50, TMST_TITLE_WHITE);
        tmst_title_centred(k, "ONLY THE HIGHLIGHTED PLAYERS PARTICIPATE IN THIS TOURNAMENT", 330, 40, TMST_TITLE_WHITE);
    }
    hint_prims(k);
}

/* The game's primitives lying wholly below the grid go off screen, but the
 * full-width backdrop (as the Jukebox). */
static int vertex_x(uint32_t w) { return (int16_t)(w & 0xffff); }
static int vertex_y(uint32_t w) { return (int16_t)(w >> 16); }
/* Each drawing primitive of a packet: its command, its corners' extent
 * (a rectangle's width from its size), moved off screen where fn says so. */
typedef int (*PrimFn)(unsigned cmd, int minx, int miny, int maxx, int maxy, int width);
static void each_prim(uint32_t node, PrimFn fn) {
    unsigned words = psx_mod_read_word(node) >> 24;
    for (unsigned i = 1; i <= words;) {
        uint32_t a = node + i * 4, cmd = psx_mod_read_word(a) >> 24;
        unsigned size = 1, pos[16], count = 0;
        int width = 0;
        if (cmd >= 0x20 && cmd < 0x40) {
            unsigned verts = cmd & 8 ? 4 : 3, gouraud = (cmd & 0x10) != 0, tex = (cmd & 4) != 0, w = 1;
            for (unsigned v = 0; v < verts; v++) {
                if (v && gouraud) w++;
                pos[count++] = w++;
                if (tex) w++;
            }
            size = w;
        } else if (cmd >= 0x60 && cmd < 0x80) {
            pos[count++] = 1;
            size = 2 + ((cmd & 4) ? 1 : 0) + ((cmd & 0x18) == 0 ? 1 : 0);
            if ((cmd & 0x18) == 0 && i + size - 1 <= words) width = (int)(psx_mod_read_word(a + (size - 1) * 4) & 0x3ff);
        } else if (cmd >= 0x40 && cmd < 0x60) {
            unsigned gouraud = (cmd & 0x10) != 0, w = 1;
            for (unsigned v = 0; i + w <= words && count < 16; v++) {
                if (v && gouraud) w++;
                if (i + w > words) break;
                uint32_t word = psx_mod_read_word(a + w * 4);
                if (v >= 2 && (cmd & 8) && (word & 0xf000f000u) == 0x50005000u) break;
                pos[count++] = w++;
                if (v == 1 && !(cmd & 8)) break;
            }
            size = w + ((cmd & 8) ? 1 : 0);
        }
        if (i + size - 1 > words) break;
        int minx = 4096, maxx = -4096, miny = 4096, maxy = -4096;
        for (unsigned v = 0; v < count; v++) {
            uint32_t word = psx_mod_read_word(a + pos[v] * 4);
            if (vertex_y(word) < miny) miny = vertex_y(word);
            if (vertex_y(word) > maxy) maxy = vertex_y(word);
            if (vertex_x(word) < minx) minx = vertex_x(word);
            if (vertex_x(word) > maxx) maxx = vertex_x(word);
        }
        if (count > 1) width = maxx - minx;
        if (count && fn(cmd, minx, miny, maxx, maxy, width))
            for (unsigned v = 0; v < count; v++) psx_mod_write_word(a + pos[v] * 4, tmst_xy(-512, -512));
        i += size;
    }
}
static int below_grid(unsigned cmd, int minx, int miny, int maxx, int maxy, int width) {
    (void)cmd; (void)minx; (void)maxx; (void)maxy;
    return miny >= HIDE_FROM_Y && width < BACKDROP_W;
}
static void hide_below_grid(uint32_t node) {
    if (showing()) each_prim(node, below_grid);
}
/* The loading screen's see-through white bands behind the names (Team
 * Battle's VS screen: untextured, semi-transparent quads, shaded, wide, below
 * the top banner): gone. */
static int vs_band(unsigned cmd, int minx, int miny, int maxx, int maxy, int width) {
    (void)minx; (void)maxx; (void)maxy;
    return cmd >= 0x28 && cmd < 0x40 && !(cmd & 4) && (cmd & 2) && miny >= FIGHT_Y + 38 && width >= 150;
}
/* The loading screen's FIGHT 1: sprites of the title font on the red band
 * at its top left (x 28.., y 42, the band 36..72 and its fade to x 216). */
static int fight_letters(unsigned cmd, int minx, int miny, int maxx, int maxy, int width) {
    (void)maxx; (void)maxy; (void)width;
    return (cmd & 0xfc) == 0x64 && miny >= FIGHT_Y - 6 && miny < FIGHT_Y + 30 && minx < 216;
}

/* The game greys only the cell under the cursor when its fighter is not
 * available (the icon routine's flag 0x20: the palette swapped for the
 * stock grey ramp at (256, 501), whose order the guests' palettes follow
 * too). Every cell outside the tournament greys the same way here: the
 * textured primitives of the grid's icons get the ramp's palette, for that
 * drawing only. Each textured primitive: its palette word's address, its
 * top-left corner and size. */
static int prim_log;                      /* TMST_TOURNAMENT_PRIMLOG: this frame's walk is logged */
typedef void (*TexturedFn)(uint32_t clut_at, int x, int y, int w, int h, unsigned op);
static uint32_t walk_tpage;               /* the texture page the walk has reached (E1, or a polygon's) */
static void each_textured(uint32_t node, TexturedFn fn) {
    unsigned words = psx_mod_read_word(node) >> 24;
    for (unsigned i = 1; i <= words;) {
        uint32_t a = node + i * 4, cmd = psx_mod_read_word(a) >> 24;
        unsigned size = 1;
        if (cmd == 0xe1) walk_tpage = psx_mod_read_word(a) & 0x9ff;
        if (cmd >= 0x20 && cmd < 0x40) {
            unsigned verts = cmd & 8 ? 4 : 3, gouraud = (cmd & 0x10) != 0, tex = (cmd & 4) != 0, w = 1;
            int minx = 4096, miny = 4096, maxx = -4096, maxy = -4096;
            if (!tex) w += verts + (gouraud ? verts - 1 : 0);      /* only its size matters */
            else for (unsigned v = 0; v < verts; v++) {
                if (v && gouraud) w++;
                if (i + w <= words) {
                    uint32_t xy = psx_mod_read_word(a + w * 4);
                    int x = vertex_x(xy), y = vertex_y(xy);
                    if (x < minx) minx = x; if (x > maxx) maxx = x; if (y < miny) miny = y; if (y > maxy) maxy = y;
                }
                w += 2;
            }
            size = w;
            if (tex && i + size - 1 <= words) {
                walk_tpage = psx_mod_read_word(a + ((cmd & 0x10) ? 20 : 16)) >> 16 & 0x9ff;
                fn(a + 8, minx, miny, maxx - minx, maxy - miny, cmd);
            }
        } else if (cmd >= 0x60 && cmd < 0x80) {
            size = 2 + ((cmd & 4) ? 1 : 0) + ((cmd & 0x18) == 0 ? 1 : 0);
            if ((cmd & 4) && i + size - 1 <= words) {
                uint32_t xy = psx_mod_read_word(a + 4);
                int w = (cmd & 0x18) == 0x08 ? 1 : (cmd & 0x18) == 0x10 ? 8 : (cmd & 0x18) == 0x18 ? 16 : (int)(psx_mod_read_word(a + 12) & 0x3ff);
                int h = (cmd & 0x18) == 0 ? (int)(psx_mod_read_word(a + 12) >> 16 & 0x1ff) : w;
                fn(a + 8, vertex_x(xy), vertex_y(xy), w, h, cmd);
            }
        } else if (cmd >= 0x40 && cmd < 0x60) {
            unsigned gouraud = (cmd & 0x10) != 0, w = 1;
            for (unsigned v = 0; i + w <= words; v++) {
                if (v && gouraud) w++;
                if (i + w > words) break;
                uint32_t word = psx_mod_read_word(a + w * 4);
                if (v >= 2 && (cmd & 8) && (word & 0xf000f000u) == 0x50005000u) break;
                w++;
                if (v == 1 && !(cmd & 8)) break;
            }
            size = w + ((cmd & 8) ? 1 : 0);
        }
        i += size;
    }
}
static void log_textured(uint32_t clut_at, int x, int y, int w, int h, unsigned op) {
    if (y < HIDE_FROM_Y)
        tmst_log("tournament: prim %02x at %d,%d %dx%d clut %04x page %04x rank %d", op, x, y, w, h,
                 psx_mod_read_word(clut_at) >> 16, op < 0x40 ? psx_mod_read_word(clut_at + 8) >> 16 : 0, tmst_overlay_rank());
}
/* The grid's table as the game reads it: the stock one (0x80022768), or
 * the Expanded's copy whose characters follow its page, which its LUI at
 * 0x80052E24 points at. 6 bytes a cell: x, y on the screen, ID * 4. */
static uint32_t grid_table(void) {
    uint32_t w = psx_mod_read_word(0x80052e24u);
    return (w >> 26) == 0x0f ? (w & 0xffffu) << 16 : STOCK_GRID;
}
enum { CELL_W = 36, CELL_H = 63, ICON_W = 32, ICON_H = 58, GREY_RAMP = 0x7d50, CELLS = 22, LOADING_SCREEN = 11,
       FIGHTERS_AT = 0x800add5c, COSTUMES_AT = 0x800add98, HELD_PORTRAIT = 0x80098106, NO_PORTRAIT = 0xff };
static int grey_tourney;
/* A stock fighter's icon read from VRAM the first time the grid draws it
 * (not greyed: the game's own grey ramp is not its palette). */
static void capture_icon(uint32_t clut_at, int x, int y, int w, int h, unsigned op) {
    if (op < 0x64 || op > 0x67 || w != ICON_W || h < 50 || h > ICON_H || y >= HIDE_FROM_Y) return;
    /* The Tag page draws its guests in the stock cells (the table keeps the
     * stock IDs): read on the Tekken 3 page only. True Ogre has no cell of
     * his own (a guest's face was kept for him): Ogre's stands in. */
    if (tekken3_ttt1_selector_page && tekken3_ttt1_selector_page() > 0) return;
    uint32_t table = grid_table(), uv = psx_mod_read_word(clut_at);
    if ((uv >> 16) == GREY_RAMP) return;
    for (unsigned c = 0; c < CELLS; c++) {
        int cx = (int16_t)psx_mod_read_half(table + c * 6), cy = (int16_t)psx_mod_read_half(table + c * 6 + 2);
        if (x < cx || x >= cx + CELL_W || y < cy || y >= cy + CELL_H) continue;
        unsigned id = psx_mod_read_half(table + c * 6 + 4) / 4;
        ArtImage im;
        if (id < STOCK && id != TRUE_OGRE && !art_icon_captured(stock_keys[id]) &&
            art_read_texture(walk_tpage, uv >> 16, (int)(uv & 255), (int)(uv >> 8 & 255), w, h, &im)) {
            art_set_icon(stock_keys[id], &im);
            tmst_log("tournament: %s's icon read from the grid", stock_keys[id]);
        }
        return;
    }
}
static void grey_icon(uint32_t clut_at, int x, int y, int w, int h, unsigned op) {
    if (op < 0x64 || op > 0x67 || w != ICON_W || h > ICON_H || y >= HIDE_FROM_Y) return;
    uint32_t table = grid_table();
    for (unsigned c = 0; c < CELLS; c++) {
        int cx = (int16_t)psx_mod_read_half(table + c * 6), cy = (int16_t)psx_mod_read_half(table + c * 6 + 2);
        if (x < cx || x >= cx + CELL_W || y < cy || y >= cy + CELL_H) continue;
        unsigned id = psx_mod_read_half(table + c * 6 + 4) / 4;
        if (!allowed_id(grey_tourney, id))
            tmst_overlay_patch_word(clut_at, (psx_mod_read_word(clut_at) & 0xffffu) | (uint32_t)GREY_RAMP << 16);
        return;
    }
}
/* The loading screen's VS portraits: 126 x 252, 8 bpp, drawn as four bands
 * of 64 rows (the last 60), each with a palette of its own (P1's in one
 * texture page, P2's in another). Every band seen, the picture is read back
 * from VRAM: a stock fighter's VS portrait for the screens, kept in the
 * add-on's workspace for the next time. */
enum { VS_W = 126, VS_H = 252, VS_BAND = 64 };
static struct { uint32_t tpage; uint16_t clut[4]; int u, seen, done; } vs[2];
static void capture_vs(uint32_t clut_at, int x, int y, int w, int h, unsigned op) {
    (void)y;
    if (op < 0x2c || op > 0x2f || w != VS_W || h > VS_BAND || (walk_tpage >> 7 & 3) != 1) return;
    uint32_t uv = psx_mod_read_word(clut_at);
    int band = (int)(uv >> 8 & 255) / VS_BAND, side = x + w / 2 < CENTRE_X ? 0 : 1;
    if (vs[side].seen && vs[side].tpage != walk_tpage) vs[side].seen = 0;
    vs[side].tpage = walk_tpage; vs[side].clut[band] = (uint16_t)(uv >> 16); vs[side].u = (int)(uv & 255);
    vs[side].seen |= 1 << band;
    if (vs[side].seen == 15) mt.loading_vs = 1;      /* a whole portrait: the VS screen (not the grid's PLEASE WAIT) */
}
/* A stock fighter's portrait read back from VRAM (NULL px: not readable). */
static int vs_read(int p, ArtImage *im) {
    *im = (ArtImage){0};
    im->px = calloc((size_t)VS_W * VS_H, sizeof(uint32_t)); im->w = VS_W; im->h = VS_H;
    int ok = im->px != NULL;
    for (int b = 0; b < 4 && ok; b++) {
        ArtImage band;
        int rows = b == 3 ? VS_H - 3 * VS_BAND : VS_BAND;
        ok = art_read_texture(vs[p].tpage, vs[p].clut[b], vs[p].u, b * VS_BAND, VS_W, rows, &band);
        if (ok) { memcpy(im->px + (size_t)b * VS_BAND * VS_W, band.px, sizeof(uint32_t) * VS_W * (size_t)rows); free(band.px); }
    }
    if (!ok) { free(im->px); im->px = NULL; }
    return ok;
}
/* The stock fighter whose own portrait the loading screen shows for p (-1:
 * a guest's, Panda's, Tiger's, which come from their .jui). */
static int vs_stock(int p) {
    unsigned id = psx_mod_read_half(FIGHTERS_AT + 2 * p), costume = psx_mod_read_half(COSTUMES_AT + 2 * p);
    return id >= STOCK || (id == KUMA && costume == 1) || (id == EDDY && costume == 2) ? -1 : (int)id;
}
/* Pixels (RGB, see-through as one) that differ, of the portrait's. */
static int vs_differ(const ArtImage *a, const ArtImage *b) {
    if (!a->px || !b->px || a->w != b->w || a->h != b->h) return a->w * a->h;
    int n = 0;
    for (int i = 0; i < a->w * a->h; i++) {
        uint32_t x = a->px[i] >> 24 ? a->px[i] & 0xffffff : 0x1000000u, y = b->px[i] >> 24 ? b->px[i] & 0xffffff : 0x1000000u;
        n += x != y;
    }
    return n;
}
/* Each loading-screen frame, both portraits read back once all their bands
 * were drawn: a portrait is good when it is the cached one (the game drew
 * its bands before the texels were in place, or over others' pixels, is
 * what the player saw broken), or, none cached, when it has held still for
 * VS_STILL frames: only then cached (never a broken one kept). */
/* VS_STILL: the loading screen lasts about 15 frames, a portrait reads the
 * same from its first whole read on (measured 2026-11-11): at 10 it was never
 * kept, the stock fighters had their grid icons on the screens (issue #3). */
enum { VS_STILL = 4, VS_SLACK = 200 };          /* pixels allowed to differ (of 31752) */
static struct { uint32_t sum; int still, good; } vs_check[2];
static int vs_portraits_good(void) {
    int good = 1;
    for (int p = 0; p < 2; p++) {
        if (vs_check[p].good) continue;
        if (vs[p].seen != 15) { good = 0; continue; }
        int id = vs_stock(p);
        if (id < 0) { vs_check[p].good = 1; continue; }
        ArtImage im;
        if (!vs_read(p, &im)) { good = 0; continue; }
        /* Another costume's (or an outfit mod's) portrait is not the cached
         * one: held still, it is good too, but not cached. */
        const ArtImage *cached = art_portrait_cached(stock_keys[id]);
        int same = cached && vs_differ(&im, cached) <= VS_SLACK;
        uint32_t sum = 2166136261u;
        for (int i = 0; i < VS_W * VS_H; i++) sum = (sum ^ im.px[i]) * 16777619u;
        vs_check[p].still = sum == vs_check[p].sum ? vs_check[p].still + 1 : 0;
        vs_check[p].sum = sum;
        vs_check[p].good = same || vs_check[p].still >= VS_STILL;
        if (vs_check[p].good && !cached) art_set_portrait(stock_keys[id], &im, 1);
        else free(im.px);
        if (vs_check[p].good) tmst_log("tournament: P%d's loading portrait (%s) %s", p + 1, stock_keys[id],
                                       same ? "is the cached one" : cached ? "held still (not the cached one)" : "held still, kept");
        good &= vs_check[p].good;
    }
    return good;
}
static void log_loading(uint32_t clut_at, int x, int y, int w, int h, unsigned op) {
    if (w >= 48 && h >= 48)
        tmst_log("tournament: loading prim %02x at %d,%d %dx%d uv %08x tpage %03x", op, x, y, w, h,
                 psx_mod_read_word(clut_at), walk_tpage);
}
/* The loading screen before a boss's second form (Devil, True Ogre): Team
 * Battle's lost member under its name, sliding in with it (y 369..433): its
 * icon greyed (one 32 x 58 sprite, Ogre's; a guest's in three, 32 x 10,
 * 24, 24, Kazuya's) and a mark over it (two 32 x 32 sprites, palette
 * 0x7F1D), in primitive lists of their own. Every 32-wide sprite there goes
 * (issue #14, measured: i14d.py; the names' letters are 24 wide, the
 * portraits 126). */
enum { LOST_W = 32, LOST_FROM_Y = 360 };
static void lost_member(uint32_t clut_at, int x, int y, int w, int h, unsigned op) {
    (void)x;
    if ((op & 0xfc) == 0x64 && w == LOST_W && y >= LOST_FROM_Y && (h == 10 || h == 24 || h == 32 || h == 58))
        psx_mod_write_word(clut_at - 4, tmst_xy(-512, -512));
}
/* The fight's HUD (Team Battle's): over P1's bar TEAM BATTLE, sprites of
 * the HUD's letters (10 x 16, every 9 units from x 37, y 24, the white
 * palette; CREDIT on the right in the yellow one). Its letters go, the
 * tournament's are drawn there (tournament_prims), on the page and palette
 * found. The letters' cells: A..J from u 0x9A, v 0xE0, K..Z from u 0x04,
 * v 0xF0, every 10. Under the bars each team's members, a figure each
 * (textured quads 10 x 24 at x 156 and 202, y 64, palette 0x7ED0; a lost
 * one's 0x7ED1, with a mark over it, a 10 x 21 sprite): they go
 * too, the rounds' lamps come instead, as the Arcade draws them (sprites
 * 15 x 18 at y 70 on page (832, 0), u 0xF0 v 0xA8, dark palette 0x7F19,
 * lit 0x7F18; P1's from x 151 leftwards, P2's from 202 rightwards, every
 * 14, the first won the innermost). */
enum { HUD_Y = 24, HUD_W = 10, HUD_H = 16, HUD_ADVANCE = 9, HUD_ROOM = 152, HUD_WHITE = 0x7e16, HUD_YELLOW = 0x7e15, HUD_CENTRE = 87,
       FIGURE_W = 10, FIGURE_H = 24, FIGURE_CLUT = 0x7ed0, FIGURE_LOST = 0x7ed1, MARK_H = 21,
       LAMP_DX = -5, LAMP_DY = 6, LAMP_W = 15, LAMP_H = 18, LAMP_STEP = 14, LAMP_UV = 0xa8f0, LAMP_TPAGE = 0x00d,
       LAMP_DARK = 0x7f19, LAMP_LIT = 0x7f18, LAMPS_MAX = 5,
       FIGHT_FRAMES = 0x800afa4c, BLINK_BIT = 16 };
static struct {
    int seen; unsigned frame; int x0, x1; uint32_t tpage, clut, yellow;   /* the title; frame: of the list seen */
    int figure[2]; unsigned figure_frame; int figure_x[2], figure_y, figure_rank;
    int won[2], blink[2]; uint32_t ko_life[2];    /* issue #4: a side's last lamp blinking; the loser's life at the KO */
} hud;
static void lamp_prims(TmstPrims *k);
static void hud_figure(uint32_t clut_at, int x, int y, int w, int h, unsigned op) {
    unsigned clut = psx_mod_read_word(clut_at) >> 16;
    if ((op & 0xfc) == 0x64 && w == FIGURE_W && h == MARK_H && clut == FIGURE_LOST) {     /* a lost member's mark */
        psx_mod_write_word(clut_at - 4, tmst_xy(-512, -512));
        return;
    }
    if ((op & 0xfc) != 0x2c || w != FIGURE_W || h != FIGURE_H || (clut != FIGURE_CLUT && clut != FIGURE_LOST)) return;
    int side = x + w / 2 >= CENTRE_X;
    if (hud.figure_frame != tm.frames) { hud.figure_frame = tm.frames; hud.figure[0] = hud.figure[1] = 0; }
    if (!hud.figure[side] || (side ? x < hud.figure_x[1] : x > hud.figure_x[0])) hud.figure_x[side] = x;
    hud.figure[side] = 1; hud.figure_y = y;
    int rank = tmst_overlay_rank();
    if (rank >= 0 && rank != hud.figure_rank) { hud.figure_rank = rank; tmst_overlay_set_rank_prims(rank, lamp_prims); }
    for (int v = 0; v < 4; v++) psx_mod_write_word(clut_at - 4 + (uint32_t)v * 8, tmst_xy(-512, -512));
}
static void big_letter(uint32_t clut_at, int x, int y, int w, int h, unsigned op);
/* The Challenge is for one player: the words that ask a second one in (PUSH
 * P2 START, FREE PLAY, CREDIT, blinking in the yellow palette over the CPU's
 * bar) go, the Mission's name is there instead (hud_title_prims). */
static int hud_call(uint32_t clut_at, int y, int w, int h, unsigned op) {
    unsigned clut = psx_mod_read_word(clut_at) >> 16;
    if (!challenge || (op & 0xfc) != 0x64 || w != HUD_W || h != HUD_H || y != HUD_Y || clut == HUD_WHITE) return 0;
    if (hud.yellow != clut) { hud.yellow = clut; tmst_log("tournament: the HUD's yellow palette is %x, page %x", clut, walk_tpage); }
    hud.tpage = walk_tpage;
    psx_mod_write_word(clut_at - 4, tmst_xy(-512, -512));
    return 1;
}
static void hud_title(uint32_t clut_at, int x, int y, int w, int h, unsigned op) {
    hud_figure(clut_at, x, y, w, h, op);
    big_letter(clut_at, x, y, w, h, op);
    if (hud_call(clut_at, y, w, h, op)) return;
    if ((op & 0xfc) != 0x64 || w != HUD_W || h != HUD_H || y != HUD_Y || x >= CENTRE_X ||
        (psx_mod_read_word(clut_at) >> 16) != HUD_WHITE)
        return;
    if (!hud.seen || hud.frame != tm.frames) { hud.seen = 1; hud.frame = tm.frames; hud.x0 = x; hud.x1 = x + w; }
    if (x < hud.x0) hud.x0 = x;
    if (x + w > hud.x1) hud.x1 = x + w;
    hud.tpage = walk_tpage; hud.clut = HUD_WHITE;
    psx_mod_write_word(clut_at - 4, tmst_xy(-512, -512));
}
static uint32_t hud_uv(char c) {
    return c <= 'J' ? (uint32_t)(0x9a + (c - 'A') * 10) | 0xe0u << 8 : (uint32_t)(0x04 + (c - 'K') * 10) | 0xf0u << 8;
}
/* The fight's opening words, TEAM BATTLE: letters of a big font, 24 x 40 on
 * page (896, 0) 4 bpp, eight to a row (A..H, I..P, Q..X, Y Z ! ? . ' 1 2,
 * 3..9 -), sprites every 22 at y 112 (palette 0x7E98) once in place, quads
 * twice that size as they zoom in (0x7E9A). When a list's letters say
 * TEAMBATTLE they go, and the tournament's name comes instead, in two lines
 * (TEKKEN 1 / TOURNAMENT), at their size and centre (hud_prims). */
enum { BIG_W = 24, BIG_H = 40, BIG_ADVANCE = 22, BIG_LINE = 44, BIG_MAX = 24 };
static const char big_chars[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ!?.'1234567890-";
static struct {
    unsigned frame; int n;
    struct { int x, y, w, h; char c; uint32_t at, tpage, clut; int quad; } l[BIG_MAX];
} big;
static char big_char(uint32_t uv) {
    int col = (int)(uv & 255) / BIG_W, row = (int)(uv >> 8 & 255) / BIG_H, i = row * 8 + col;
    if (col > 7 || i >= 39) return '?';
    return i < 30 ? big_chars[i] : i < 32 ? "12"[i - 30] : "3456789-"[i - 32];
}
static int big_index(char c) {
    if (c >= 'A' && c <= 'Z') return c - 'A';
    if (c >= '1' && c <= '2') return 30 + c - '1';
    if (c >= '3' && c <= '9') return 32 + c - '3';
    return -1;
}
static void big_letter(uint32_t clut_at, int x, int y, int w, int h, unsigned op) {
    if ((walk_tpage & 0x19f) != 0x00e || h <= 0 || abs(w * BIG_H - h * BIG_W) > BIG_W + BIG_H) return;   /* a pixel either way */
    int quad = (op & 0xfc) == 0x2c;
    if (!quad && (op & 0xfc) != 0x64) return;
    if (big.frame != tm.frames) { big.frame = tm.frames; big.n = 0; }
    if (big.n >= BIG_MAX) return;
    uint32_t uv = psx_mod_read_word(clut_at);
    big.l[big.n].x = x; big.l[big.n].y = y; big.l[big.n].w = w; big.l[big.n].h = h;
    big.l[big.n].c = big_char(uv); big.l[big.n].at = clut_at - 4; big.l[big.n].quad = quad;
    big.l[big.n].tpage = walk_tpage & 0x9ff; big.l[big.n].clut = uv >> 16;
    big.n++;
}
/* This list's letters on one line (the same y and size), left to right,
 * TEAMBATTLE (READY? may share the list): gone, the name drawn. */
static void big_prims(TmstPrims *k) {
    if (big.frame != tm.frames) return;
    char word[BIG_MAX + 1]; int order[BIG_MAX], n = 0, first = -1;
    for (int a = 0; a < big.n && first < 0; a++) {
        n = 0;
        for (int i = 0; i < big.n; i++)
            if (big.l[i].y == big.l[a].y && big.l[i].h == big.l[a].h && big.l[i].quad == big.l[a].quad) order[n++] = i;
        for (int i = 1; i < n; i++)
            for (int j = i; j > 0 && big.l[order[j]].x < big.l[order[j - 1]].x; j--) { int t = order[j]; order[j] = order[j - 1]; order[j - 1] = t; }
        for (int i = 0; i < n; i++) word[i] = big.l[order[i]].c;
        word[n] = 0;
        if (!strcmp(word, "TEAMBATTLE")) first = a;
    }
    if (first < 0) return;
    int x0 = 4096, x1 = -4096, y0 = 4096, y1 = -4096, w = big.l[first].w, h = big.l[first].h;
    uint32_t tpage = big.l[first].tpage, clut = big.l[first].clut;
    for (int i = 0; i < n; i++) {
        const typeof(big.l[0]) *l = &big.l[order[i]];
        if (l->x < x0) x0 = l->x; if (l->x + l->w > x1) x1 = l->x + l->w;
        if (l->y < y0) y0 = l->y; if (l->y + l->h > y1) y1 = l->y + l->h;
        if (l->quad) for (int v = 0; v < 4; v++) psx_mod_write_word(l->at + (uint32_t)v * 8, tmst_xy(-512, -512));
        else psx_mod_write_word(l->at, tmst_xy(-512, -512));
    }
    /* The name in two lines: what comes before TOURNAMENT, then TOURNAMENT. */
    char head[48]; const char *name = tmst_tourney(tm.tourney)->name, *t = strstr(name, " TOURNAMENT");
    snprintf(head, sizeof head, "%.*s", t ? (int)(t - name) : (int)strlen(name), name);
    const char *lines[2] = {head, t ? "TOURNAMENT" : ""};
    if (challenge) { lines[0] = "CHALLENGE"; lines[1] = "MODE"; }
    int adv = BIG_ADVANCE * w / BIG_W, gap = BIG_LINE * h / BIG_H, cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
    tmst_prim_as_game(k, 1);                      /* the arcade HUD's finer letters, as the game's own */
    tmst_prim_room(k, 1);
    tmst_prim_word(k, 0xe1000000u | tpage);
    for (int ln = 0; ln < 2; ln++) {
        int n = (int)strlen(lines[ln]), x = cx - ((n - 1) * adv + w) / 2, y = cy - gap / 2 - h / 2 + ln * gap;
        if (!*lines[1]) y = cy - h / 2;
        for (int i = 0; i < n; i++, x += adv) {
            int g = big_index(lines[ln][i]);
            if (g < 0) continue;
            uint32_t u = (uint32_t)(g % 8 * BIG_W), v = (uint32_t)(g / 8 * BIG_H);
            tmst_prim_room(k, 9);
            tmst_prim_word(k, 0x2d808080u);
            tmst_prim_word(k, tmst_xy(x, y));         tmst_prim_word(k, u | v << 8 | clut << 16);
            tmst_prim_word(k, tmst_xy(x + w, y));     tmst_prim_word(k, (u + BIG_W) | v << 8 | tpage << 16);
            tmst_prim_word(k, tmst_xy(x, y + h));     tmst_prim_word(k, u | (v + BIG_H) << 8);
            tmst_prim_word(k, tmst_xy(x + w, y + h)); tmst_prim_word(k, (u + BIG_W) | (v + BIG_H) << 8);
        }
        if (!*lines[1]) break;
    }
    tmst_prim_as_game(k, 0);
}

static void lamp(TmstPrims *k, int x, int y, int lit) {
    tmst_prim_room(k, 4);
    tmst_prim_word(k, 0x65808080u);
    tmst_prim_word(k, tmst_xy(x, y));
    tmst_prim_word(k, (uint32_t)LAMP_UV | (uint32_t)(lit ? LAMP_LIT : LAMP_DARK) << 16);
    tmst_prim_word(k, tmst_xy(LAMP_W, LAMP_H));
}
/* Issue #4: the Arcade's newly won lamp blinks (lit / dark, bit 4 of the
 * fight's frame counter 0x800AFA4C: 16 frames each) from the KO until the
 * fallen one's life comes back (the next round), at the match's last KO
 * till the fight's end (measured: i4a, i4b). The same here: a side's last
 * lamp blinks from its round won (the record's +0x44 up) until the other's
 * life is above what it was then. */
static void lamp_blink(void) {
    for (int side = 0; side < 2; side++) {
        int won = psx_mod_read_byte(RECORD + (uint32_t)side * RECORD_STRIDE + ROUNDS_WON);
        uint32_t loser = psx_mod_read_word(RECORD + (uint32_t)!side * RECORD_STRIDE + LIFE);
        if (!mt.life_set || won < hud.won[side]) hud.blink[side] = 0;          /* a new fight (or member) */
        else if (won > hud.won[side]) {
            hud.blink[side] = 1; hud.ko_life[side] = loser;
            tmst_log("tournament: P%d won a round, its lamp %d blinks", side + 1, won);
        }
        else if (hud.blink[side] && loser > hud.ko_life[side]) hud.blink[side] = 0;
        hud.won[side] = won;
    }
}
static void hud_title_prims(TmstPrims *k);
/* The lamps where the figures were, in the ordering table (a builder of
 * the figures' rank, seen in the frame before): behind the fighters as
 * they were, not over everything. The HUD's title too (issue #4: it was
 * drawn over the fighters; the game's TEAM BATTLE letters are at the
 * figures' rank, 1006, measured). */
static void lamp_prims(TmstPrims *k) {
    if (mt.flow != FLOW_MATCH || psx_mod_read_word(SCREEN) != FIGHT) return;
    hud_title_prims(k);
    lamp_blink();
    if (hud.figure_frame == tm.frames && (hud.figure[0] || hud.figure[1])) {
        int lamps = psx_mod_read_byte(ROUNDS) + 1, dark = !(psx_mod_read_half(FIGHT_FRAMES) & BLINK_BIT);
        if (lamps > LAMPS_MAX) lamps = LAMPS_MAX;
        tmst_prim_room(k, 1);
        tmst_prim_word(k, 0xe1000000u | LAMP_TPAGE);
        for (int side = 0; side < 2; side++) {
            if (!hud.figure[side]) continue;
            int won = hud.won[side];
            int x = side ? hud.figure_x[1] : hud.figure_x[0] + LAMP_DX, step = side ? LAMP_STEP : -LAMP_STEP;
            for (int i = 0; i < lamps; i++, x += step)
                lamp(k, x, hud.figure_y + LAMP_DY, i < won && !(i == won - 1 && hud.blink[side] && dark));
        }
    }
}
static void hud_prims(TmstPrims *k) { big_prims(k); }
/* A line of the HUD's letters centred on cx, narrower when it is longer than
 * the life bar under it (HUD_ROOM). */
static void hud_words(TmstPrims *k, const char *s, int cx, uint32_t clut) {
    int n = (int)strlen(s), full = (n - 1) * HUD_ADVANCE + HUD_W, width = full > HUD_ROOM ? HUD_ROOM : full;
    int x0 = cx - width / 2;
    for (int i = 0; i < n; i++) {
        int x = x0 + i * HUD_ADVANCE * width / full, w = HUD_W * width / full;
        if (s[i] == '\'') apostrophe(k, x + w / 2 - 1, HUD_Y + 2, clut == HUD_WHITE ? 0xffffff : 0x00c8ff);
        if (s[i] < 'A' || s[i] > 'Z') continue;
        uint32_t uv = hud_uv(s[i]);
        if (width == full) {
            tmst_prim_room(k, 4);
            tmst_prim_word(k, 0x65808080u);
            tmst_prim_word(k, tmst_xy(x, HUD_Y));
            tmst_prim_word(k, uv | clut << 16);
            tmst_prim_word(k, tmst_xy(HUD_W, HUD_H));
            continue;
        }
        uint32_t right = uv + HUD_W, low = (uint32_t)HUD_H << 8;
        if ((uv >> 8 & 255) + HUD_H > 255) low -= 1u << 8;               /* the sheet's last row */
        tmst_prim_room(k, 9);
        tmst_prim_word(k, 0x2d808080u);
        tmst_prim_word(k, tmst_xy(x, HUD_Y));             tmst_prim_word(k, uv | clut << 16);
        tmst_prim_word(k, tmst_xy(x + w, HUD_Y));         tmst_prim_word(k, right | hud.tpage << 16);
        tmst_prim_word(k, tmst_xy(x, HUD_Y + HUD_H));     tmst_prim_word(k, uv + low);
        tmst_prim_word(k, tmst_xy(x + w, HUD_Y + HUD_H)); tmst_prim_word(k, right + low);
    }
}
static void hud_title_prims(TmstPrims *k) {
    /* With the player on the right the game writes no title: the Challenge's
     * go by the figures under the bars, there in every list of the HUD. */
    int title = hud.seen && hud.frame == tm.frames;
    if (!title && !(challenge && hud.tpage && hud.figure_frame == tm.frames)) return;   /* the HUD not drawn in this list */
    int centre = title ? (hud.x0 + hud.x1) / 2 : HUD_CENTRE;
    tmst_prim_room(k, 1);
    tmst_prim_word(k, 0xe1000000u | hud.tpage);
    hud_words(k, challenge ? "CHALLENGE MODE" : "TOURNAMENT MODE", centre, HUD_WHITE);
    if (challenge) hud_words(k, challenge_title(), 2 * CENTRE_X - centre, hud.yellow ? hud.yellow : HUD_YELLOW);
}

static void grid_visitor(uint32_t node) {
    tmst_tournament_options_visit(node);                         /* GAME OPTION's mode box (its own screen) */
    if (psx_mod_read_word(SCREEN) == MENU) return;               /* its colour: the core's (tmst_menu_set_colour) */
    if (mt.flow == FLOW_MATCH && psx_mod_read_word(SCREEN) == FIGHT) { each_textured(node, hud_title); return; }
    if (psx_mod_read_word(SCREEN) == LOADING_SCREEN) {
        if (prim_log < 0) each_textured(node, log_loading);
        if (mt.flow == FLOW_MATCH && mt.match >= 0) {
            each_prim(node, fight_letters); each_prim(node, vs_band);
            if (mt.second >= 0) each_textured(node, lost_member);
        }
        each_textured(node, capture_vs);
    }
    if (challenge && tm.active && tm.view == VIEW_LIST && team_grid()) return;
    hide_below_grid(node);
    if (!showing() || !team_grid()) return;
    if (prim_log > 0) each_textured(node, log_textured);
    each_textured(node, capture_icon);
    if (unified() || (tm.view != VIEW_LIST && tm.view != VIEW_GRID)) return;
    grey_tourney = tm.view == VIEW_LIST ? tm.sel : tm.tourney;
    each_textured(node, grey_icon);
}

/* The buttons under the list, the grid or the MOVESET card, both modes' alike. */
static void hint_prims(TmstPrims *k) {
    uint32_t line = challenge && tm.view == VIEW_GRID ? 0xff9040 : TMST_TITLE_LINE;
    if (tm.view == VIEW_LIST || (tm.exiting && tm.view != VIEW_GRID)) {
        const TmstTitleHint h[] = {{"UP / DOWN", 0, "CHOOSE"}, {TMST_UI_ICON_CROSS, TMST_TITLE_CROSS, "CONFIRM"},
                          {TMST_UI_ICON_CIRCLE, TMST_TITLE_CIRCLE, "EXIT"}};
        tmst_title_hints(k, line, h, 3);
    } else if (card_open) {
        const TmstTitleHint h[] = {{"LEFT / RIGHT", 0, "CHANGE"}, {TMST_UI_ICON_CROSS, TMST_TITLE_CROSS, "TAKE"},
                          {TMST_UI_ICON_CIRCLE, TMST_TITLE_CIRCLE, "BACK"}};
        tmst_title_hints(k, line, h, 3);
    } else {
        /* L2 / R2 switch the Expanded's grid pages; one grid (Unified
         * Character Select), nothing to switch. */
        int pages = tekken3_ttt1_selector_page && tekken3_ttt1_selector_page() >= 0 && !unified();
        const TmstTitleHint h[] = {{"L2 / R2", 0, "PAGE"}, {TMST_UI_ICON_CROSS, TMST_TITLE_CROSS, "SELECT"}, {"SELECT", 0, "BACK"}};
        tmst_title_hints(k, line, pages ? h : h + 1, pages ? 3 : 2);
    }
}
static const char *boss_name(int t) {
    const TmstTourney *d = tmst_tourney(t);
    if (!d->boss) return "DRAWN AT THE START";
    int b = roster_find(d->boss);
    return b >= 0 ? roster[b].name : "NOT IN THIS INSTALL";
}
/* The panel: our primitives only (tournament_prims, its hints hint_prims). */
static void show_panel(void) { tmst_overlay_show_prims(); }

/* ---- the cover's screens ------------------------------------------------------------ */
/* The canvas over the 16:9 screen (490 units across, the 4:3 screen's 368 in
 * its middle), in upper VRAM borrowed: no stage loads on the menu, the title,
 * the grid nor the loading screen (the stage engine uploads once the fight
 * has begun, measured); where one does (the attract's demo) the picture
 * yields to it, and the black and the text under it show, till the next
 * screen. The tournament's lines are not on it: drawn over it from the
 * title font's cells kept under it (art_letters_begin), as sharp as the
 * grid's (the canvas has 480 rows; the arcade HUD's own cells of the font
 * have no place in the half beside it). */
enum { CANVAS_X = -61, CANVAS_W = 490 };
static int canvas_borrowed = -1;                 /* the screen it was shown on */
static struct { int x, y, w, h; } canvas_at;
static void canvas_letters(TmstPrims *k);
static void show_canvas(unsigned screen, int x, int y, int w, int h) {
    const unsigned flags = TMST_OVERLAY_BORROW | TMST_OVERLAY_YIELD;
    if ((int)screen != canvas_borrowed) { tmst_overlay_hide_picture(); canvas_borrowed = (int)screen; }
    canvas_at.x = x; canvas_at.y = y; canvas_at.w = w; canvas_at.h = h;
    if (challenge) tmst_overlay_show_scaled(art_canvas, ART_W, ART_H, x, y, w, h, flags);
    else tmst_overlay_show_lettered(art_canvas, ART_W, ART_H, x, y, w, h, flags, art_letters_strip(), ART_STRIP_H, canvas_letters);
    pic_on = 1;
}
/* A cell of the strip on a rectangle of the screen, in a palette of it. */
static void strip_cell(TmstPrims *k, int cell, int x, int y, int w, int h, uint32_t colour) {
    int rows = cell >= ART_CELL_BIG ? ART_BIG_HALF : ART_CELL_H;
    int rx, ry, px, py, u = art_cell_u(cell);
    tmst_overlay_raw_at(&rx, &ry);
    art_letters_palette(colour, &px, &py);
    uint32_t clut = 0x8000u | (uint32_t)(ry + py) << 6 | (uint32_t)(rx + px) / 16u;
    uint32_t tpage = (uint32_t)(rx / 64 + u / 256) | (uint32_t)(ry / 256) << 4 | 1u << 11;
    uint32_t u0 = (uint32_t)(u % 256), u1 = u0 + (uint32_t)art_cell_w(cell), v0 = (uint32_t)(ry % 256), v1 = v0 + (uint32_t)rows;
    tmst_prim_room(k, 9);
    tmst_prim_word(k, 0x2f808080u);                      /* raw texture, the shadow's texels half see-through */
    tmst_prim_word(k, tmst_xy(x, y));         tmst_prim_word(k, u0 | v0 << 8 | clut << 16);
    tmst_prim_word(k, tmst_xy(x + w, y));     tmst_prim_word(k, u1 | v0 << 8 | tpage << 16);
    tmst_prim_word(k, tmst_xy(x, y + h));     tmst_prim_word(k, u0 | v1 << 8);
    tmst_prim_word(k, tmst_xy(x + w, y + h)); tmst_prim_word(k, u1 | v1 << 8);
}
/* A letter's cell in the Challenge's metal: its bands of light, as tmst_title_say_dim's. */
static void strip_metal(TmstPrims *k, int cell, int x, int y, int w, int h, TmstTitleMetal m) {
    int rx, ry, px, py, u = art_cell_u(cell);
    tmst_overlay_raw_at(&rx, &ry);
    art_letters_palette(ART_METAL_INK, &px, &py);
    uint32_t clut = 0x8000u | (uint32_t)(ry + py) << 6 | (uint32_t)(rx + px) / 16u;
    uint32_t tpage = (uint32_t)(rx / 64 + u / 256) | (uint32_t)(ry / 256) << 4 | 1u << 11;
    uint32_t u0 = (uint32_t)(u % 256), u1 = u0 + (uint32_t)art_cell_w(cell), top = (uint32_t)(ry % 256);
    for (int p = 0; p < TMST_TITLE_BANDS; p++) {
        uint32_t a = tmst_title_metal(m, tmst_title_bands[p].rgb), b = tmst_title_metal(m, tmst_title_bands[p + 1].rgb);
        uint32_t v0 = top + (uint32_t)tmst_title_bands[p].v, v1 = top + (uint32_t)tmst_title_bands[p + 1].v;
        int ya = y + tmst_title_bands[p].v * h / GLYPH_H, yb = y + tmst_title_bands[p + 1].v * h / GLYPH_H;
        tmst_prim_room(k, 12);
        tmst_prim_word(k, 0x3c000000u | a); tmst_prim_word(k, tmst_xy(x, ya));     tmst_prim_word(k, u0 | v0 << 8 | clut << 16);
        tmst_prim_word(k, a);               tmst_prim_word(k, tmst_xy(x + w, ya)); tmst_prim_word(k, u1 | v0 << 8 | tpage << 16);
        tmst_prim_word(k, b);               tmst_prim_word(k, tmst_xy(x, yb));     tmst_prim_word(k, u0 | v1 << 8);
        tmst_prim_word(k, b);               tmst_prim_word(k, tmst_xy(x + w, yb)); tmst_prim_word(k, u1 | v1 << 8);
    }
}
/* The kept lines over the picture where it is on the screen, in whole screen
 * units: each letter as far from the last (but while the picture zooms). */
static int near_int(double v) { return (int)(v < 0 ? v - .5 : v + .5); }
static void canvas_letters(TmstPrims *k) {
    const ArtLine *l;
    int n = art_lines(&l), zoomed = canvas_at.w != CANVAS_W;
    for (; n > 0; n--, l++) {
        double fx = canvas_at.w * l->scale / (CANVAS_W * 100.), fy = canvas_at.h * l->scale / (ART_H * 100.), step = ADVANCE * fx;
        int len = (int)strlen(l->s), w = near_int(GLYPH_W * fx), h = near_int(GLYPH_H * fy);
        if (!zoomed) step = (int)step;
        double x0 = canvas_at.x + (double)l->x * canvas_at.w / ART_W, width = (len - 1) * step + w;
        int y = near_int(canvas_at.y + (double)l->y * canvas_at.h / ART_H);
        x0 -= l->align == 1 ? width / 2 : l->align == 2 ? width : 0;
        if (!zoomed) x0 = near_int(x0);
        uint32_t ink = l->colour ? art_flat_ink(l->colour) : 0xe8b830, bgr = (ink & 255) << 16 | (ink & 0xff00) | ink >> 16;
        int d = h / 6 > 2 ? h / 6 : 2, dw = d * 4 / 7 > 1 ? d * 4 / 7 : 1, foot = y + h * 7 / 8 - d;
        int metal_of = l->colour == ART_GOLD_INK || l->colour == ART_BIG_GOLD ? TMST_TITLE_GOLD :
                       l->colour == ART_SILVER_INK || l->colour == ART_BIG_SILVER ? TMST_TITLE_SILVER : -1, big = l->colour >= ART_BIG_GOLD;
        for (int i = 0; i < len; i++) big = big && art_big_cell(l->s[i]) >= 0;
        if (big) {                                            /* the big letters, about the line's middle */
            int bh = near_int(h * 13 / 24.) * 2, bw = near_int(bh * .6), gap = near_int(bw * .9);
            int left = near_int(x0 + width / 2 - ((len - 1) * gap + bw) / 2.);
            for (int i = 0; i < 2 * len; i++)
                strip_cell(k, art_big_cell(l->s[i / 2]) + i % 2, left + i / 2 * gap, y + (h - bh) / 2 + i % 2 * (bh / 2), bw, bh / 2, l->colour);
            continue;
        }
        for (int pass = 0; pass < 2; pass++)
            for (int i = 0; i < len; i++) {
                int x = near_int(x0 + i * step), cell = art_letter_cell(l->s[i]);
                char c = l->s[i];
                if (cell >= 0) {
                    if (!pass) strip_cell(k, cell, x + 1, y + (l->scale >= 80 ? 2 : 1), w, h, ART_SHADOW);
                    else if (metal_of >= 0) strip_metal(k, cell, x, y, w, h, (TmstTitleMetal)metal_of);
                    else strip_cell(k, cell, x, y, w, h, l->colour);
                }
                if (!pass) continue;
                if (c == ART_CROSS || c == ART_CIRCLE) {          /* over this cell and the next, on the letters' line */
                    int bh = h * 7 / 6, bw = near_int(bh * (double)CANVAS_W / ART_W);
                    strip_cell(k, c == ART_CROSS ? ART_CELL_CROSS : ART_CELL_CIRCLE, near_int(x + step - bw / 2.),
                               y + h - bh, bw, bh, c == ART_CROSS ? ART_CROSS_INK : ART_CIRCLE_INK);
                } else if (c == '.') tmst_title_mark(k, bgr, bgr, x + 1, foot, dw, d, 0);
                else if (c == ',') tmst_title_mark(k, bgr, bgr, x + 1, foot, dw, d * 2, 1);
                else if (c == '\'') tmst_title_mark(k, bgr, bgr, x + w / 2 - 1, y + 1, dw, h / 4, 0);
                else if (c == '-') tmst_title_mark(k, bgr, bgr, x + w / 8, y + (h - d) / 2, w * 5 / 8, d, 0);
            }
    }
}
/* The tournament's story (data/tournament/story/<id>.txt), read at its
 * start: 1 when it has one (the T1, T2 and T3 tournaments). */
static TmstStory story;
static int story_load(int tourney) {
    char path[4200], rel[200];
    snprintf(rel, sizeof rel, "data/tournament/story/%s.txt", tmst_tourney(tourney)->id);
    tmst_files_addon(path, sizeof path, rel);                  /* or the copy in mods/tmst-data */
    FILE *f = fopen(path, "rb");
    if (!f) return 0;
    static char text[TMST_STORY_TEXT];
    size_t n = fread(text, 1, sizeof text - 1, f);
    fclose(f);
    text[n] = 0;
    int ok = tmst_story_parse(&story, text);
    tmst_log("tournament: the story %s %s", path, ok ? "told" : "empty");
    return ok;
}
static void cover_screen(unsigned screen) {
    unsigned t = tm.frames - mt.scr_at;
    const char *tourney = tmst_tourney(tm.tourney)->name;
    ScreenProgress s = {&bracket, &screen_roster, tourney, mt.shown, 0, 256, mt.match, (tm.frames / 20 & 1) != 0,
                        TMST_BRACKET_SLOTS, (int)tm.frames, 0, NULL};
    int x = CANVAS_X, y = 0, w = CANVAS_W, h = ART_H;
    art_letters_begin();
    switch (mt.scr) {
    case SCR_STORY:
        s.next = -1; s.undrawn = 1;
        s.prompt = mt.story_done ? ART_X "  START THE DRAW" : "START  SKIP";
        if (screen_story(&s, &story, (int)(t * STORY_SPEED_NUM / STORY_SPEED_DEN))) mt.story_done = 1;
        break;
    case SCR_DRAW:
        s.next = -1; s.drawn = (int)(t / DRAW_STEP);
        if (s.drawn >= TMST_BRACKET_SLOTS) { s.drawn = TMST_BRACKET_SLOTS; mt.scr = SCR_WAIT; mt.scr_at = tm.frames; }
        screen_progress(&s);
        break;
    case SCR_RESULT: {
        if (!(tm.active && team_grid()) && screen != MENU) { mt.scr_at = tm.frames; t = 0; }   /* played once settled */
        int k = (int)t - RESULT_WAIT;
        s.next = -1; s.moving = (int)mt.fresh; s.moving_t = k <= 0 ? 0 : k >= RESULT_MOVE ? 256 : k * 256 / RESULT_MOVE;
        if (t > RESULT_WAIT + RESULT_MOVE + 20) {
            mt.scr = mt.outcome == NEXT_MATCH ? SCR_WAIT : SCR_END; mt.scr_at = tm.frames; mt.fresh = 0;
        }
        screen_progress(&s);
        break;
    }
    case SCR_WAIT:
        s.prompt = ART_X "  NEXT MATCH     " ART_O "  QUIT";
        screen_progress(&s);
        break;
    case SCR_ASK:
        s.prompt = "QUIT THE TOURNAMENT   " ART_X "  YES   " ART_O "  NO";
        screen_progress(&s);
        break;
    case SCR_ZOOM: {
        int fx, fy, z = 100 + (ZOOM_MAX - 100) * (int)(t > ZOOM_FRAMES ? ZOOM_FRAMES : t) / ZOOM_FRAMES;
        s.blink = 1;
        screen_progress(&s);
        screen_match_point(mt.match, &fx, &fy);
        int ux = CANVAS_X + fx * CANVAS_W / ART_W, p = (int)(t > ZOOM_FRAMES ? ZOOM_FRAMES : t);
        int cx = ux + (CENTRE_X - ux) * p / ZOOM_FRAMES, cy = fy + (ART_H / 2 - fy) * p / ZOOM_FRAMES;
        w = CANVAS_W * z / 100; h = ART_H * z / 100;
        x = cx - fx * w / ART_W; y = cy - fy * h / ART_H;
        if (t >= ZOOM_FRAMES) { mt.scr = SCR_MATCH; mt.scr_at = tm.frames; }
        break;
    }
    case SCR_MATCH:
        screen_match(&s, mt.match);
        break;
    case SCR_END:
        s.next = -1; s.prompt = mt.confirmed ? NULL : ART_X "  CONTINUE";
        if (mt.outcome == CHAMPION)
            screen_champion(&s, mt.unlocked >= 0 && mt.unlocked != tm.tourney ? tmst_tourney(mt.unlocked)->name : NULL);
        else screen_over(&s);
        break;
    default:
        art_letters_end();
        return;
    }
    art_letters_end();
    show_canvas(screen, x, y, w, h);
}

/* TMST_TOURNAMENT_GUIDE=<folder>: the screens' layouts over their
 * backgrounds as PNGs there (once the font is read), for drawing new ones. */
static void write_guides(void) {
    const char *dir = getenv("TMST_TOURNAMENT_GUIDE");
    static const char *const names[4] = {"progress", "match", "champion", "over"};
    if (!dir || !*dir) return;
    for (int i = 0; i < 4; i++) {
        char path[4200];
        snprintf(path, sizeof path, "%s/%s_guide.png", dir, names[i]);
        screen_guide(i);
        tmst_log("tournament: guide %s %s", path, art_write_png(path) ? "written" : "not written");
    }
}

/* ---- the frame -------------------------------------------------------------------- */
static void close_screen(void) {
    tm.left_at = 0; tm.active = 0; tm.view = VIEW_OFF; tmst_overlay_hide(); pic_on = 0;
    if (unified() && tmst_unified_select_set_allowed) tmst_unified_select_set_allowed(NULL);
    release_wait = tm.exiting;
    tmst_log("tournament: grid closed");
}
static void add_rows(void);
static void tick(void) {
    if (!on) return;
    add_rows();
    tmst_jukebox_player_tick();                      /* the tournament's piece without the Jukebox (issue #9.2) */
    tmst_tournament_options_tick(tournament_on, challenge_on);
    tmst_menu_vblank();
    tmst_overlay_vblank();
    tm.frames++;
    unsigned screen = psx_mod_read_word(SCREEN);
    drive_rival(challenge && !challenge_side() && mt.flow == FLOW_MATCH && psx_mod_read_word(SCREEN) == FIGHT &&
                psx_mod_read_half(PHASE) == 8 && tmst_pause_kind() == TMST_PAUSE_NONE);
    route_right(challenge && challenge_side() && mt.flow == FLOW_MATCH && mt.loading_seen && mt.life_set &&
                screen == FIGHT && psx_mod_read_word(MODE) == TEAM_BATTLE && !intro.playing);
    /* The Expanded's card starts on Tekken 3's moves again on every main
     * menu (tekken3_native_moves.c, screen MENU), also after a pause's RESET
     * or the list's way out: ours too (issue #14). */
    if (screen == MENU) mt.want_now = 0;
    if (screen == MENU || screen == TITLE) embu_restore();   /* before any attract */
    /* The grid opened from our row, or (between the matches) again straight
     * from the results, as the game does after a button there. */
    if ((tm.pending || (mt.flow == FLOW_BETWEEN && !tm.active)) && team_grid()) {
        tm.pending = 0; tm.active = 1; tm.view = VIEW_LIST; tm.exiting = 0; card_open = 0; tm.previous = 0xffff; tm.version++; tm.armed = 0;
        build_roster();
        if (!challenge) {
            progress_path();
            tmst_progress_load(&progress, progress_file);
            while (tm.sel > 0 && !(tmst_progress_open(&progress, tm.sel) && playable(tm.sel))) tm.sel--;
        }
        tmst_log("tournament: open (progress %s, won 0x%x)", progress_file[0] ? progress_file : "-", progress.won);
        if (mt.flow == FLOW_BETWEEN && mt.outcome == NEXT_MATCH) {
            tm.view = VIEW_GRID; tm.sel = tm.tourney; mt.step = STEP_SETTLE; mt.step_at = tm.frames; mt.tries = 0;
        }
    }
    /* Between the matches, on the grid once the size is given: the player's
     * fighter, or (the tournament over) the list. */
    if (mt.flow == FLOW_BETWEEN && tm.active && team_grid() && psx_mod_read_word(block(0)) == CHOOSING) {
        if (mt.outcome == NEXT_MATCH) pick_tick();
        else if (challenge) {
            if (mt.confirmed) {
                end_tournament("back to Challenge Mode");
                if (mt.outcome != CHOOSE_SIDE) challenge_home();
                tm.view = VIEW_LIST; tm.armed = 0; tm.previous = 0; tm.version++;
                if (unified() && tmst_unified_select_set_allowed) tmst_unified_select_set_allowed(NULL);
            }
        }
        else if (!tm.exiting) { tmst_log("tournament: done (%s), to the main menu", mt.outcome == QUIT ? "left" : "over"); exit_to_menu(); }
    }
    /* The grid's availability again after the Expanded's VBlank may have
     * written its own (both run each frame, in an order we do not know). */
    if (tm.active && (tm.view == VIEW_LIST || tm.view == VIEW_GRID) && team_grid() &&
        psx_mod_read_word(block(0)) != SIZE_PROMPT)
        restrict_grid(challenge ? TMST_TOURNEY_FREE : tm.view == VIEW_LIST ? tm.sel : tm.tourney);
    /* The fighter chosen (its choice stored, not the empty 88). */
    unsigned choice = psx_mod_read_word(block(0) + B_CHOICES);
    /* Fixed duels skip the interactive pick. Seed the existing automatic
     * repick path, which selects the correct stock, Tag or DR page. */
    int fixed = challenge && tm.active && tm.view == VIEW_GRID && mt.flow == FLOW_NONE && challenge_player();
    if (fixed) {
        int player = roster_find(challenge_player());
        if (player < 0) {
            tm.view = VIEW_LIST; tm.armed = 0; tm.version++;
            return;
        }
        int cat, number;
        unsigned costume = roster[player].costume;
        if (challenge_wear(&cat, &number)) costume = challenge_costume(&roster[player], cat, number).costume;
        choice = roster[player].id*4 + costume;
        mt.want = 0;
    }
    if (tm.active && tm.view == VIEW_GRID && (fixed || psx_mod_read_word(block(0) + B_COUNT) == 1) && choice != EMPTY &&
        (choice >> 2) < GUEST_FIRST + GUEST_MAX) {
        if (mt.flow == FLOW_BETWEEN) {
            tm.view = VIEW_PICKED; tm.version++;
            if (challenge && challenge_player() && choice >> 2 != mt.pick >> 2) {
                psx_mod_write_word(block(0) + B_COUNT,0);
                psx_mod_write_word(block(0) + B_CHOICES,EMPTY);
                psx_mod_write_word(block(0),SIZE_PROMPT);
                end_tournament("fixed fighter unavailable");
                tm.view = VIEW_LIST; tm.armed = 0;
                if (unified() && tmst_unified_select_set_allowed) tmst_unified_select_set_allowed(NULL);
                return;
            }
            if (choice != mt.pick) tmst_log("tournament: picked 0x%x again, not 0x%x", choice, mt.pick);
            arm_match();
        } else if (start_bracket(choice >> 2, choice & 3)) {
            /* The first pick undone at once (the grid leaves two frames
             * later), back to the size prompt: the grid waits under the
             * draw, and the player's fighter is picked again after START. */
            psx_mod_write_word(block(0) + B_COUNT, 0); psx_mod_write_word(block(0) + B_CHOICES, EMPTY);
            psx_mod_write_word(block(0), SIZE_PROMPT);       /* where START does nothing (above) */
            mt.pick = choice;
            mt.key = grid_key; grid_key = 0;
            tmst_log("tournament: the pick's button 0x%04x (issue #14)", mt.key);
            mt.want_now = mt.want;
            begin_run();
            tmst_log("tournament: the pick held for the draw (0x%x, %s moves)", choice, moves_name(choice >> 2, mt.want));
        } else {
            tm.view = VIEW_PICKED; tm.version++; pic_on = 0; tmst_overlay_hide();
        }
    }
    if (mt.flow == FLOW_MATCH) match_tick(screen);
    else if (mt.flow == FLOW_BETWEEN && !tm.active) between_tick(screen);
    if (mt.flow == FLOW_BETWEEN) between_watch(screen);
    if (mt.flow == FLOW_MATCH && screen == LOADING) {
        mt.loading_seen = 1;
        if (!mt.loading_at) mt.loading_at = tm.frames | 1;
        else if (!mt.loading_vs && tm.frames - mt.loading_at > 120) {     /* no VS portraits seen: shown anyway */
            mt.loading_vs = mt.loading_ok = 1; tmst_log("tournament: the loading screen's portraits not seen");
        }
    }
    /* The loading screen loads a player's portrait only when the one asked
     * for differs from the one held (0x80098106 + player): from the second
     * match on, the player's native fighter was never loaded again, and
     * what the fights had left in its place showed. Held as none from the
     * pick to the loading screen (not on it, where it would load again each
     * frame), as the Expanded does for its guests. */
    if (mt.flow == FLOW_MATCH && !mt.loading_seen && (screen == GRID || screen == FIGHT))
        for (unsigned p = 0; p < 2; p++)
            if (psx_mod_read_byte(HELD_PORTRAIT + p) != NO_PORTRAIT) psx_mod_write_byte(HELD_PORTRAIT + p, NO_PORTRAIT);
    if (screen == LOADING) {
        int good = vs_portraits_good();                   /* (outside the tournament it only fills the cache) */
        if (mt.flow == FLOW_MATCH && mt.loading_vs && !mt.loading_ok) {
            if (!mt.loading_vs_at) mt.loading_vs_at = tm.frames | 1;
            if (good) mt.loading_ok = 1;
            else if (tm.frames - mt.loading_vs_at > 90) {
                mt.loading_ok = 1; tmst_log("tournament: the loading screen's portraits not checked, shown anyway");
            }
        }
    } else { memset(vs, 0, sizeof vs); memset(vs_check, 0, sizeof vs_check); }
    static int preloaded;                    /* once per loading screen, its portraits already kept */
    if (screen != LOADING) preloaded = 0;
    else if (challenge && mt.flow == FLOW_MATCH && mt.loading_ok && !preloaded) {
        preloaded = 1;
        challenge_preload(screen_key(challenge_side() ? mt.opponent : bracket.player));
    }
    static unsigned room_screen, room_gen;              /* TMST_TOURNAMENT_ROOM: the upper half's free room logged */
    if (getenv("TMST_TOURNAMENT_ROOM") && (screen != room_screen || tmst_compat_high_vram_generation() != room_gen)) {
        room_screen = screen; room_gen = tmst_compat_high_vram_generation();
        static const int sizes[4][2] = {{854, 480}, {512, 480}, {427, 240}, {256, 256}};
        for (int k = 0; k < 4; k++) {
            int free_at = -1;
            for (int y = 512; y + sizes[k][1] <= 1024 && free_at < 0; y += 256)
                for (int x = 0; x + sizes[k][0] <= 1024; x += 64)
                    if (!tmst_compat_high_vram_taken(x, y, sizes[k][0], sizes[k][1])) { free_at = x + (y << 16); break; }
            tmst_log("tournament: room: screen %u gen %u %dx%d %s (%d,%d)", screen, room_gen, sizes[k][0], sizes[k][1],
                     free_at >= 0 ? "free" : "taken", free_at & 0xffff, free_at >> 16);
        }
    }
    /* The loading screen is the game's own VS screen: in it other things
     * than the stage engine upload into the upper VRAM half (TTT Hitspark's
     * images), not a place for the picture. Black until its VS portraits are
     * drawn (the grid draws its way out in its first frames) and their
     * texels are right (vs_portraits_good). The fight lifts it whatever
     * the loading screen got to (a short one ends before its portraits are
     * checked), until its end is seen: not by life_set, which match_tick
     * sets in the fight's first frame before this (the whole fight stayed
     * black and silent, issue #5). */
    if (mt.cover && mt.flow == FLOW_MATCH && ((screen == LOADING && mt.loading_ok) ||
                                              (screen == FIGHT && mt.loading_seen && !mt.fight_over))) {   /* the grid leaves through 8 for a frame */
        if (screen == FIGHT && !mt.loading_ok) tmst_log("tournament: the fight lifts the cover (the loading screen's portraits unchecked)");
        mt.cover = 0; mt.scr = SCR_NONE;
    }
    /* What the screens need from VRAM, while the grid shows it. */
    if (tm.active && team_grid() && !art_font_ready() && art_font_capture()) write_guides();
    /* On the way out the game goes on drawing the grid until the menu has
     * loaded: covered until then (3 seconds at most). */
    if (tm.active && tm.exiting && !team_grid() && screen != MENU && !mt.cover) {
        if (!tm.left_at) tm.left_at = tm.frames;
        if (tm.frames - tm.left_at < 180) { show_panel(); return; }
    }
    if (tm.active && !team_grid()) close_screen();
    static int covered;
    /* The cover is the whole screen: nothing linked after our chain over it
     * (the Expanded's CHARACTER SELECT header showed on the progress screen). */
    int challenge_list = challenge && !mt.cover && showing() && tm.view == VIEW_LIST;
    int challenge_result = challenge && mt.cover && mt.flow == FLOW_BETWEEN && mt.scr == SCR_END;
    tmst_overlay_cut_tail(mt.cover || challenge_list);
    if (mt.cover) {
        if (!covered) { tmst_overlay_hide_picture(); pic_on = 0; }
        tmst_overlay_backdrop(1, 0); tmst_overlay_show_prims(); covered = 1;
        /* The loading screen's first frames: black only (no picture there). */
        if (mt.flow == FLOW_MATCH && screen == LOADING) {
            if (pic_on) { tmst_overlay_hide_picture(); pic_on = 0; canvas_borrowed = -1; }
        } else if (!challenge) cover_screen(screen);
        else if (!challenge_result && pic_on) { tmst_overlay_hide_picture(); pic_on = 0; canvas_borrowed = -1; }   /* RETRY: the result off */
    } else {
        if (covered) {                        /* on the loading screen the primitives go on: its banner */
            covered = 0; canvas_borrowed = -1; tmst_overlay_backdrop(0, 0); pic_on = 0;
            if (mt.flow == FLOW_MATCH && screen == LOADING) tmst_overlay_hide_picture(); else tmst_overlay_hide();
        }
        if (showing()) show_panel();
        if (challenge && pic_on && !challenge_list) {
            tmst_overlay_hide_picture(); pic_on = 0; canvas_borrowed = -1;
        }
        /* The loading screen's VS portraits and the fight's HUD are read in
         * the visitor, which runs while something of ours is drawn. */
        static int watching_vs;
        if (mt.flow == FLOW_MATCH && (screen == LOADING || screen == FIGHT)) { tmst_overlay_show_prims(); watching_vs = 1; }
        else if (watching_vs) { watching_vs = 0; if (!showing()) tmst_overlay_hide(); }
    }
    if (challenge_list || challenge_result) {
        static unsigned drawn_version;
        static int drawn_font, drawn_result;
        if (!pic_on || !tmst_overlay_visible() || drawn_version != tm.version || drawn_font != art_font_ready() ||
            drawn_result != challenge_result || canvas_borrowed != (int)screen) {
            challenge_draw(challenge_result);
            show_canvas(screen, CANVAS_X, 0, CANVAS_W, ART_H);
            drawn_version = tm.version; drawn_font = art_font_ready(); drawn_result = challenge_result;
        }
    }
    if (challenge && mt.flow == FLOW_MATCH && screen == FIGHT && !mt.cover &&
        psx_mod_read_half(PHASE) == 8) challenge_hud();
    static int bench = -1;                    /* the grid's primitives, logged every n-th frame */
    if (bench < 0) { const char *e = getenv("TMST_TOURNAMENT_PRIMLOG"); bench = e && *e ? atoi(e) : 0; }
    prim_log = bench > 0 && showing() && tm.frames % (unsigned)bench == 0;
    if (bench > 0 && screen == LOADING && tm.frames % (unsigned)bench == 0) prim_log = -1;
    if (tm.pending && screen == MENU && psx_mod_read_half(PHASE) == 1) tm.pending = 0;   /* the menu again, never left */
}

/* The music the game starts: none from the fight's end to the grid (the
 * results' piece, heard under the cover while they are skipped). The
 * tournament's end (issue #29, the user's choice): won, the Result (music 2)
 * for the results' piece; lost, the results' own (music 6) let through; then
 * the grid's Fighter Select (1) not played: that piece goes on under the
 * screens. The game's music table and the Expanded's BGM SELECT (after us)
 * pick the Console or Arcade one, SILENT none. */
enum { MUSIC_SELECT = 1, MUSIC_RESULT = 2, MUSIC_RESULTS = 6 };
static int music(int id) {
    if (!on || mt.flow == FLOW_NONE) return id;
    unsigned screen = psx_mod_read_word(SCREEN);
    int end = !challenge && mt.flow == FLOW_BETWEEN && (mt.outcome == CHAMPION || mt.outcome == ELIMINATED);
    int quiet = mt.cover && (screen == RESULTS || screen == BOOT_LOADING || screen == FIGHT);
    int to = quiet ? -1 : id;
    if (end && screen == RESULTS && id == MUSIC_RESULTS) to = mt.outcome == CHAMPION ? MUSIC_RESULT : id;
    else if (end && id == MUSIC_SELECT) to = -1;
    tmst_log("tournament: music %d on screen %u%s", id, screen, to < 0 ? ", not played" : to != id ? ", the Result" : "");
    return to;
}

/* The rows of the features on, once both are known (the first VBlank): the
 * packages start in their names' order, Challenge Mode's first. */
static void add_rows(void) {
    static int added;
    if (added) return;
    added = 1;
    if (tournament_on) {
        tournament_row = tmst_menu_add_row_after("TOURNAMENT MODE", TEAM_BATTLE, TEKKEN_FORCE, begin);
        if (tournament_row < 0) tmst_log("tournament: no main-menu row (no room)");
        else tmst_menu_set_colour(tournament_row, 0xE8C030);                  /* old gold */
    }
    if (challenge_on) {
        challenge_row = tmst_menu_add_row_after("CHALLENGE MODE", TEAM_BATTLE, TEKKEN_FORCE, begin_challenge);
        if (challenge_row < 0) tmst_log("challenge: no main-menu row (no room)");
        else tmst_menu_set_colour(challenge_row, 0xB87333);                 /* copper */
    }
    menu_row = tournament_on ? tournament_row : challenge_row;
}
/* Tournament Mode and Challenge Mode, each its own package: the same fights
 * and screens under both, set up once. */
static int start_mode(const char *id) {
    if (!tmst_guard(id, TMST_NEED_ACTIVATION | TMST_NEED_VBLANK | TMST_NEED_GUEST_MEMORY | TMST_NEED_HIGH_VRAM)) return 0;
    if (on) return 1;
    on = 1;
    tmst_input_add_filter(input);
#if TMST_HAS_CPU_COSTUME
    tmst_costume_add_hook(model_hook);
#endif
    tmst_spu_add_mixer(intro_mix);
    tmst_music_add_hook(music);
    tmst_jukebox_player_on("Tournament Mode");       /* its pieces with the Jukebox off too (issue #9.2) */
    tmst_overlay_set_prims(tournament_prims);
    tmst_overlay_prepare();
    tmst_overlay_set_visitor(grid_visitor);
    return 1;
}
static void activate(void) { tournament_on = start_mode("tmst.tournament"); }
static void activate_challenge(void) { challenge_on = start_mode("tmst.challenge"); }
static void tick_challenge(void) { if (!tournament_on) tick(); }     /* one tick for both */

/* tmst_core.h: for the Skin Selector, which leaves the tournament's screens
 * alone but its grid. */
int tmst_tournament_allowed(unsigned id) { return !on || allowed_id(tm.tourney, id); }
int tmst_tournament_grid_state(void) {
    if (!on) return -1;
    if (tm.active && tm.view == VIEW_GRID && mt.flow != FLOW_BETWEEN && !tm.exiting && !release_wait) return 1;
    return tm.active || mt.flow != FLOW_NONE || release_wait ? 0 : -1;
}

PSX_MOD_CONSTRUCTOR(tmst_register_tournament) {
    (void)psx_mod_register_activation_plugin("tmst.tournament", activate);
    (void)psx_mod_register_vblank_plugin("tmst.tournament", tick);
    (void)psx_mod_register_activation_plugin("tmst.challenge", activate_challenge);
    (void)psx_mod_register_vblank_plugin("tmst.challenge", tick_challenge);
}
