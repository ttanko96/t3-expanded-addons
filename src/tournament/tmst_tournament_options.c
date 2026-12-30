/* tmst.tournament, tmst.challenge: TOURNAMENT and CHALLENGE in GAME OPTION's mode box
 * (tmst_tournament_options.h).
 *
 * The box (measured, docs/handoffs/handoff_menu_colors.md): a white
 * rectangle (246, 40) 98 x 116, a black one in it (247, 42) 96 x 112, and
 * eight sprites 96 x 14 of the options overlay's pre-drawn lines (4-bit,
 * VRAM (704, 0), line i at v 14 i, on the screen at (247, 42 + 14 i)): ARCADE,
 * VS, TEAM BATTLE, TIME ATTACK, SURVIVAL, TEKKEN BALL, TEKKEN FORCE,
 * PRACTICE. A line's lamp is its palette (row 505): dim (480, 505), lit each
 * mode's own (Time Attack's the white one, (352, 505)). The lines' background
 * is their colour 15 (16, 16, 16), their colour 0 see-through; the letters
 * stand on a grid of 8 pixels.
 *
 * Here, for that drawing only (the visitor): the box taller by the lines of
 * the modes that are on, its inside the lines' background, the eight lines
 * higher. One more line: from (246, 30), 98 x 130, the lines 14 apart as the
 * game's. Two: the lines 13 apart (only their dark outlines meet), from
 * (246, 26), 98 x 135, clear of the rows under it. Our lines are in the
 * lines' own letters (cut from them; no line has a G or an H: drawn here in
 * their manner), one picture under the eight: lit, the white palette in the
 * mode's main-menu colour; dim, the dim palette. Both modes play as Team
 * Battle: lit where its line is lit, but for the rows a mode sets itself. */
#include "tmst_tournament_options.h"
#include "tmst_core.h"
#include "tmst_compat.h"
#include "tmst_overlay.h"
#include "mod_plugins.h"
#include <string.h>

enum { SCREEN = 0x800ae204, OPTIONS = 5, MENU = 4, LEVEL = 0x800ec020, GAME_OPTION = 1,
       CURSOR = 0x800ead58, ROWS_AT = CURSOR + 0x20, ROW_BYTES = 20,
       LINES_PAGE = 704 / 64, LINE_W = 96, LINE_H = 14, LINES = 8, TEAM_BATTLE_LINE = 2,
       DIM_CLUT = (505 << 6) | (480 / 16), WHITE_X = 352, DIM_X = 480, CLUT_Y = 505,
       BOX_X = 246, BOX_Y = 40, BOX_W = 98, BOX_H = 116,
       LINES_X = BOX_X + 1 + (BOX_W - 2 - LINE_W) / 2, INSIDE = 0x101010,
       CELL = 8, NAME_LEN = 10, OUR_W = NAME_LEN * CELL, OUR_X = BOX_X + 1 + (BOX_W - 2 - OUR_W) / 2,
       NAMES = 2, OUR_H = NAMES * LINE_H };
/* Each letter's cell in the lines (u, v). */
static const struct { char c; unsigned char u, v; } cells[] = {
    {'T', 0, 84}, {'E', 8, 84}, {'N', 40, 84}, {'O', 64, 84}, {'R', 72, 84},
    {'U', 24, 56}, {'A', 24, 0}, {'M', 28, 28}, {'C', 40, 98}, {'L', 72, 56},
};
/* The letters no line has, as the lines' colours (1 the brightest, b the outline, . the background). */
static const struct { char c; const char *rows[LINE_H]; } drawn[] = {
    {'H', {"bbb.bbb.", "a12aa14b", "911ba14b", "911b914b", "811b924b", "8116624b", "7111114b",
           "5122214b", "519a915b", "518b916b", "518ba16b", "518ba15b", "518.a17.", "bbb.bbb."}},
    {'G', {".0bbbbb.", "0a41113b", "b413668b", "a318000.", "a319....", "a22a....", "a13a.bbb",
           "a13a611b", "913a911b", "913ab14b", "812a014b", "a314614b", "b721114b", ".bbbbbb."}},
};
/* The rows whose Team Battle lamp a mode does not follow, its own lamp. The
 * tournament: the rounds to win are its own (dim); Tekken 2's stages are its
 * Tekken 1 and 2 tournaments' (lit). A challenge: one round, its stage and its
 * rivals' clothes are fixed (dim). */
typedef struct { const char *title; int lit; } OwnRow;
static const struct { const char *name; uint32_t colour; OwnRow own[4]; } modes[NAMES] = {
    { "TOURNAMENT", 0xE8C030, {{ "FIGHT COUNT", 0 }, { "TEKKEN 2 STAGES", 1 }} },               /* old gold */
    { "CHALLENGE", 0xB87333, {{ "FIGHT COUNT", 0 }, { "STAGES", 0 }, { "CPU COSTUME", 0 }} },   /* copper */
};

static unsigned frames, box_frame, team_battle_lit;
static unsigned page;                     /* the texture page the walk has reached */
static int here, shown;                   /* GAME OPTION on screen; our lines shown (1 + a bit a lit mode), 0 none */
static int ready;
static int on[NAMES], count;              /* the modes that are on */
static uint32_t lit_line[NAMES][OUR_W * LINE_H], dim_line[NAMES][OUR_W * LINE_H], picture[OUR_W * OUR_H];

static int pitch(void) { return count > 1 ? LINE_H - 1 : LINE_H; }
static int box_y(void) { return count > 1 ? 26 : 30; }
static int lines_y(void) { return box_y() + 2; }
static int inside_h(void) { return (LINES + count - 1) * pitch() + LINE_H; }

static uint32_t argb(uint16_t c, int alpha) {
    return (uint32_t)alpha << 24 | (uint32_t)(c & 31) << 19 | (uint32_t)(c >> 5 & 31) << 11 | (uint32_t)(c >> 10 & 31) << 3;
}
static uint32_t tinted(uint16_t c, uint32_t colour) {
    uint32_t out = 0xff000000u;
    for (int k = 0; k < 3; k++) {
        unsigned v = (unsigned)(c >> (5 * k) & 31) << 3, g = colour >> (8 * (2 - k)) & 0xff, t = v * g / 248;
        out |= (t > 255 ? 255u : t) << (8 * (2 - k));
    }
    return out;
}
/* A letter's colours, 0..15; an unknown one is background. */
static int letter(char c, unsigned char out[CELL * LINE_H]) {
    memset(out, 15, CELL * LINE_H);
    for (unsigned g = 0; g < sizeof cells / sizeof cells[0]; g++) {
        if (cells[g].c != c) continue;
        uint16_t rows[LINE_H * 2];
        if (!tmst_compat_vram_read(LINES_PAGE * 64 + cells[g].u / 4, cells[g].v, 2, LINE_H, rows)) return 0;
        for (int i = 0; i < CELL * LINE_H; i++) out[i] = rows[i / CELL * 2 + i % CELL / 4] >> (i % 4 * 4) & 15;
        return 1;
    }
    for (unsigned g = 0; g < sizeof drawn / sizeof drawn[0]; g++) {
        if (drawn[g].c != c) continue;
        for (int i = 0; i < CELL * LINE_H; i++) {
            char t = drawn[g].rows[i / CELL][i % CELL];
            out[i] = (unsigned char)(t == '.' ? 15 : t >= 'a' ? t - 'a' + 10 : t - '0');
        }
    }
    return 1;
}
/* Our lines from the letters (once, when the box was seen). */
static int build(void) {
    uint16_t white[16], dim[16];
    if (!tmst_compat_vram_read(WHITE_X, CLUT_Y, 16, 1, white) || !tmst_compat_vram_read(DIM_X, CLUT_Y, 16, 1, dim)) return 0;
    uint32_t bg = argb(dim[15], 255);
    for (int n = 0; n < NAMES; n++) {
        int len = (int)strlen(modes[n].name), x0 = (OUR_W - len * CELL) / 2;
        for (int i = 0; i < OUR_W * LINE_H; i++) lit_line[n][i] = dim_line[n][i] = bg;
        for (int i = 0; i < len; i++) {
            unsigned char cell[CELL * LINE_H];
            if (!letter(modes[n].name[i], cell)) return 0;
            for (int p = 0; p < CELL * LINE_H; p++) {
                int at = p / CELL * OUR_W + x0 + i * CELL + p % CELL;
                unsigned idx = cell[p];
                if (idx == 15) continue;
                lit_line[n][at] = idx ? tinted(white[idx], modes[n].colour) : 0;      /* 0: see-through */
                dim_line[n][at] = idx ? argb(dim[idx], 255) : 0;
            }
        }
    }
    tmst_log("tournament: GAME OPTION's mode lines built");
    return 1;
}
/* The lines of the modes that are on, one under the other. */
static void compose(int lit) {
    int row = 0;
    for (int n = 0; n < NAMES; n++) {
        if (!on[n]) continue;
        memcpy(picture + row * pitch() * OUR_W, lit >> n & 1 ? lit_line[n] : dim_line[n], sizeof lit_line[n]);
        row++;
    }
}

/* The row under the cursor: the modes' lamps, a bit each (their own, or Team Battle's). */
static int lamps(int team_battle) {
    uint32_t rows = psx_mod_read_word(ROWS_AT), cursor = psx_mod_read_half(CURSOR);
    uint32_t title = rows ? psx_mod_read_word(rows + cursor * ROW_BYTES + 4) : 0;
    int lit = 0;
    char s[32] = "";
    for (unsigned i = 0; title >= 0x80000000u && i < sizeof s; i++) if (!(s[i] = (char)psx_mod_read_byte(title + i))) break;
    s[sizeof s - 1] = 0;
    for (int n = 0; n < NAMES; n++) {
        int lamp = team_battle;
        for (const OwnRow *r = modes[n].own; r < modes[n].own + 4 && r->title; r++) if (!strcmp(s, r->title)) lamp = r->lit;
        if (on[n] && lamp) lit |= 1 << n;
    }
    return lit;
}

void tmst_tournament_options_tick(int tournament, int challenge) {
    on[0] = tournament != 0; on[1] = challenge != 0; count = on[0] + on[1];
    frames++;
    unsigned screen = psx_mod_read_word(SCREEN);
    int now = screen == OPTIONS && psx_mod_read_byte(LEVEL) == GAME_OPTION;
    if (!now) {
        if (here) {
            here = 0;
            if (shown) { tmst_overlay_hide_picture(); shown = 0; }
            if (screen != MENU) tmst_overlay_hide();      /* on the menu the core colours its rows */
        }
        return;
    }
    here = 1;
    tmst_overlay_show_prims();                            /* the visitor walks the box */
    if (frames - box_frame > 2) {
        if (shown) { tmst_overlay_hide_picture(); shown = 0; }
        return;
    }
    if (!ready && !(ready = build())) return;
    int lit = lamps(frames - team_battle_lit <= 2);
    if (shown != lit + 1 || !tmst_overlay_visible()) {
        compose(lit);
        tmst_overlay_show_ex(picture, OUR_W, (count - 1) * pitch() + LINE_H, OUR_X, lines_y() + LINES * pitch(), TMST_OVERLAY_BORROW);
        shown = lit + 1;
    }
}

/* ---- the box, for this drawing ---- */
static void rect(uint32_t a) {
    uint32_t xy = psx_mod_read_word(a + 4), wh = psx_mod_read_word(a + 8);
    if (xy == tmst_xy(BOX_X, BOX_Y) && wh == tmst_xy(BOX_W, BOX_H)) {
        tmst_overlay_patch_word(a + 4, tmst_xy(BOX_X, box_y()));
        tmst_overlay_patch_word(a + 8, tmst_xy(BOX_W, inside_h() + 4));
        box_frame = frames;
    } else if (xy == tmst_xy(BOX_X + 1, BOX_Y + 2) && wh == tmst_xy(BOX_W - 2, BOX_H - 4)) {
        tmst_overlay_patch_word(a, 0x60000000u | INSIDE);
        tmst_overlay_patch_word(a + 4, tmst_xy(BOX_X + 1, lines_y()));
        tmst_overlay_patch_word(a + 8, tmst_xy(BOX_W - 2, inside_h()));
    }
}
static void line(uint32_t a) {
    uint32_t xy = psx_mod_read_word(a + 4), uv = psx_mod_read_word(a + 8), wh = psx_mod_read_word(a + 12);
    int x = (int16_t)(xy & 0xffff), y = (int16_t)(xy >> 16), i = (y - (BOX_Y + 2)) / LINE_H;
    if ((page & 0x1f) != LINES_PAGE || wh != tmst_xy(LINE_W, LINE_H) || x != BOX_X + 1 || i < 0 || i >= LINES ||
        y != BOX_Y + 2 + i * LINE_H || (uv >> 8 & 0xff) != (uint32_t)(i * LINE_H))
        return;
    tmst_overlay_patch_word(a + 4, tmst_xy(LINES_X, lines_y() + i * pitch()));
    if (i == TEAM_BATTLE_LINE && (uv >> 16) != DIM_CLUT) team_battle_lit = frames;
}
void tmst_tournament_options_visit(uint32_t node) {
    if (!here || !count) return;
    unsigned words = psx_mod_read_word(node) >> 24;
    for (unsigned i = 1; i <= words;) {
        uint32_t a = node + i * 4, cmd = psx_mod_read_word(a) >> 24;
        unsigned size = 1;
        if (cmd == 0xe1) page = psx_mod_read_word(a) & 0x9ff;
        else if (cmd >= 0x20 && cmd < 0x40) {
            unsigned verts = cmd & 8 ? 4 : 3, per = 1 + ((cmd & 4) ? 1 : 0) + ((cmd & 0x10) ? 1 : 0);
            size = 1 + verts * per - ((cmd & 0x10) ? 1 : 0);
            if ((cmd & 4) && i + size - 1 <= words) page = psx_mod_read_word(a + ((cmd & 0x10) ? 20 : 16)) >> 16 & 0x9ff;
        } else if (cmd >= 0x40 && cmd < 0x60) {
            unsigned gouraud = (cmd & 0x10) != 0, w = 1;
            for (unsigned v = 0; i + w <= words; v++) {
                if (v && gouraud) w++;
                if (i + w > words) break;
                uint32_t xy = psx_mod_read_word(a + w * 4);
                if (v >= 2 && (cmd & 8) && (xy & 0xf000f000u) == 0x50005000u) break;
                w++;
                if (v == 1 && !(cmd & 8)) break;
            }
            size = w + ((cmd & 8) ? 1 : 0);
        } else if (cmd >= 0x60 && cmd < 0x80) {
            size = 2 + ((cmd & 4) ? 1 : 0) + ((cmd & 0x18) == 0 ? 1 : 0);
            if (i + size - 1 <= words) {
                if ((cmd & 0xfe) == 0x60) rect(a);
                else if ((cmd & 0xfc) == 0x64) line(a);
            }
        }
        i += size;
    }
}
