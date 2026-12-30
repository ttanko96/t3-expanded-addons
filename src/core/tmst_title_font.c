/* The selector's title font in the mods' own colours: see tmst_title_font.h. */
#include "tmst_title_font.h"
#include "tmst_ui_font.h"
#include <string.h>

/* Page (832,0) 4 bpp, cells of 14 x 24 from u 172, six to a row: 1..9, A..Z,
 * !, ?, then . , - : and more (those but - taken); the white palette (352,505). In VRAM on the selector screens only. */
enum { CENTRE_X = 184, FONT_PAGE = 832 / 64, FONT_U = 172, GLYPH_W = 14, GLYPH_H = 24, ADVANCE = 13,
       WHITE_CLUT = (505 << 6) | (352 / 16),
       HINT_X0 = 10, HINT_X1 = 358, HINT_Y = TMST_TITLE_HINT_TOP + 4, HINT_SIZE = 60, HINT_LABEL_GAP = 9, HINT_GAP = 28 };
int tmst_title_glyph(char c) {
    if (c == '0') c = 'O';             /* the title font has no zero: its O (local 16) */
    if (c >= '1' && c <= '9') return c - '1';
    if (c >= 'A' && c <= 'Z') return 9 + c - 'A';
    return c == '!' ? 35 : c == '?' ? 36 : c == '.' ? 37 : c == ',' ? 38 : c == ':' ? 40 : -1;
}
uint32_t tmst_title_uv(int i, int du, int dv) {
    int u = FONT_U + i % 6 * GLYPH_W + du;
    return (uint32_t)(u > 255 ? 255 : u) | (uint32_t)(i / 6 * GLYPH_H + dv) << 8;
}
/* The Challenge's lines on the grid: the selector's letters again, from
 * their own page, so the Expanded draws the arcade HUD's finer cells of them
 * (any size, no picture of ours: the Skin Selector's preview may have the
 * only one). `size` in hundredths; the metals in bands, lit from above. */
uint32_t tmst_title_metal(TmstTitleMetal m, uint32_t rgb) {
    uint32_t r = rgb >> 16, g = rgb >> 8 & 255, b = rgb & 255;
    if (m == TMST_TITLE_SILVER) { r = 55 + g * 3 / 4; b = 85 + g * 2 / 3; g = 65 + g * 3 / 4; }
    return (b > 255 ? 255 : b) / 2 << 16 | (g > 255 ? 255 : g) / 2 << 8 | (r > 255 ? 255 : r) / 2;
}
static int say_advance(int size) { return (ADVANCE * size + 50) / 100; }
int tmst_title_width(const char *s, int size) { return (int)strlen(s) * say_advance(size); }
/* The marks the title font lacks: a leaning bar in a black edge. */
void tmst_title_mark(TmstPrims *k, uint32_t top, uint32_t low, int x, int y, int w, int h, int lean) {
    for (int edge = 1; edge >= 0; edge--) {
        tmst_prim_room(k, 8);
        tmst_prim_word(k, 0x38000000u | (edge ? 0 : top)); tmst_prim_word(k, tmst_xy(x + lean - edge, y - edge));
        tmst_prim_word(k, edge ? 0 : top); tmst_prim_word(k, tmst_xy(x + lean + w + edge, y - edge));
        tmst_prim_word(k, edge ? 0 : low); tmst_prim_word(k, tmst_xy(x - edge, y + h + edge));
        tmst_prim_word(k, edge ? 0 : low); tmst_prim_word(k, tmst_xy(x + w + edge, y + h + edge));
    }
}
/* A parenthesis: a bent bar, open to the right (dir 1) or left (-1). */
static void bracket(TmstPrims *k, uint32_t top, uint32_t low, int x, int y, int w, int h, int d, int dir) {
    int bend = w / 4 > 1 ? w / 4 : 1, in = x + (dir > 0 ? w / 3 : w / 3 + bend), out = in + dir * bend;
    const int px[4] = {out, in, in, out}, py[4] = {y, y + h / 4, y + h - h / 4, y + h};
    for (int edge = 1; edge >= 0; edge--)
        for (int i = 0; i < 3; i++) {
            int over = edge && i == 0, under = edge && i == 2;
            uint32_t a = edge ? 0 : i ? low : top, b = edge ? 0 : low;
            tmst_prim_room(k, 8);
            tmst_prim_word(k, 0x38000000u | a); tmst_prim_word(k, tmst_xy(px[i] - edge, py[i] - over));
            tmst_prim_word(k, a); tmst_prim_word(k, tmst_xy(px[i] + d + edge, py[i] - over));
            tmst_prim_word(k, b); tmst_prim_word(k, tmst_xy(px[i + 1] - edge, py[i + 1] + under));
            tmst_prim_word(k, b); tmst_prim_word(k, tmst_xy(px[i + 1] + d + edge, py[i + 1] + under));
        }
}
/* The metals' light down a letter, by its row. */
const TmstTitleBand tmst_title_bands[] = {
    {0, 0xffe399}, {5, 0xf3ae22}, {11, 0xfffacf}, {14, 0xbf7208}, {19, 0xffe98a}, {GLYPH_H, 0x764006}};
/* `level` of 128 of each part's light. */
static uint32_t dimmed(uint32_t bgr, int level) {
    return ((bgr >> 16 & 255) * (uint32_t)level >> 7) << 16 | ((bgr >> 8 & 255) * (uint32_t)level >> 7) << 8 |
           ((bgr & 255) * (uint32_t)level >> 7);
}
int tmst_title_say_dim(TmstPrims *k, const char *s, int x, int y, int size, TmstTitleMetal m, int level) {
    int advance = say_advance(size), w = (GLYPH_W * size + 50) / 100, h = (GLYPH_H * size + 50) / 100, x0 = x;
    /* One colour (0xBBGGRR), or lit in bands. */
    uint32_t plain = m == TMST_TITLE_WHITE ? 0xffffff : m == TMST_TITLE_YELLOW ? 0x20e0ff : m == TMST_TITLE_GREEN ? 0x8be357 : 0;
    uint32_t top = plain ? plain : tmst_title_metal(m, 0xffdc6c) * 2, low = plain ? plain : tmst_title_metal(m, 0xe0a028) * 2;
    top = dimmed(top, level); low = dimmed(low, level);
    tmst_prim_as_game(k, 1);
    for (; *s; s++, x += advance) {
        int d = h / 8 > 2 ? h / 8 : 2;
        if (*s == '\'') tmst_title_mark(k, top, top, x + w / 2 - 1, y + 1, d, h / 4, 0);
        else if (*s == '-') tmst_title_mark(k, top, low, x + 2, y + (h - d) / 2, w - 5, d, 0);
        else if (*s == '/') tmst_title_mark(k, top, low, x + 1, y + h / 12, d, h * 3 / 4, w / 2);
        else if (*s == '(' || *s == ')') bracket(k, top, low, x, y + 1, w, h * 7 / 8, h < 12 ? 1 : d, *s == '(' ? 1 : -1);
        int i = tmst_title_glyph(*s);
        if (i < 0) continue;
        int parts = plain ? 1 : TMST_TITLE_BANDS;
        for (int p = 0; p < parts; p++) {
            int v0 = plain ? 0 : tmst_title_bands[p].v, v1 = plain ? GLYPH_H : tmst_title_bands[p + 1].v;
            uint32_t a = plain ? (plain >> 1 & 0x7f7f7f) + (plain & 0x010101) : tmst_title_metal(m, tmst_title_bands[p].rgb), b = plain ? a : tmst_title_metal(m, tmst_title_bands[p + 1].rgb);
            a = dimmed(a, level); b = dimmed(b, level);
            int ya = y + v0 * h / GLYPH_H, yb = y + v1 * h / GLYPH_H;
            tmst_prim_room(k, 12);
            tmst_prim_word(k, 0x3c000000u | a);
            tmst_prim_word(k, tmst_xy(x, ya)); tmst_prim_word(k, tmst_title_uv(i, 0, v0) | (uint32_t)WHITE_CLUT << 16);
            tmst_prim_word(k, a);
            tmst_prim_word(k, tmst_xy(x + w, ya)); tmst_prim_word(k, tmst_title_uv(i, GLYPH_W, v0) | (uint32_t)FONT_PAGE << 16);
            tmst_prim_word(k, b);
            tmst_prim_word(k, tmst_xy(x, yb)); tmst_prim_word(k, tmst_title_uv(i, 0, v1));
            tmst_prim_word(k, b);
            tmst_prim_word(k, tmst_xy(x + w, yb)); tmst_prim_word(k, tmst_title_uv(i, GLYPH_W, v1));
        }
    }
    tmst_prim_as_game(k, 0);
    return x - x0;
}
int tmst_title_say(TmstPrims *k, const char *s, int x, int y, int size, TmstTitleMetal m) { return tmst_title_say_dim(k, s, x, y, size, m, 128); }
/* Centred, smaller where it would leave the 4:3 screen. */
void tmst_title_centred(TmstPrims *k, const char *s, int y, int size, TmstTitleMetal m) {
    while (size > 40 && tmst_title_width(s, size) > 348) size--;
    tmst_title_say(k, s, CENTRE_X - tmst_title_width(s, size) / 2, y, size, m);
}
/* The tint for an ARGB colour (0xBBGGRR, 128 = as the glyph is). */
static uint32_t hint_tint(uint32_t argb) {
    uint32_t r = (argb >> 16 & 255) * 128 / 255, g = (argb >> 8 & 255) * 128 / 255, b = (argb & 255) * 128 / 255;
    return b << 16 | g << 8 | r;
}
void tmst_title_hints(TmstPrims *k, uint32_t line, const TmstTitleHint *h, int n) {
    int w = 0, gap = HINT_GAP;
    tmst_prim_room(k, 3);
    tmst_prim_word(k, 0x60000000u | line);
    tmst_prim_word(k, tmst_xy(HINT_X0, TMST_TITLE_HINT_TOP)); tmst_prim_word(k, tmst_xy(HINT_X1 - HINT_X0, 1));
    for (int i = 0; i < n; i++)
        w += (h[i].icon ? tmst_ui_prim_width(h[i].button, 1) : tmst_title_width(h[i].button, HINT_SIZE)) + HINT_LABEL_GAP +
             tmst_title_width(h[i].label, HINT_SIZE);
    if (n > 1 && w + gap * (n - 1) > HINT_X1 - HINT_X0) gap = (HINT_X1 - HINT_X0 - w) / (n - 1);
    int x = CENTRE_X - (w + gap * (n - 1)) / 2;
    for (int i = 0; i < n; i++) {
        if (h[i].icon) x += tmst_ui_prim_text(k, x, HINT_Y, h[i].button, 1, hint_tint(h[i].icon));
        else x += tmst_title_say(k, h[i].button, x, HINT_Y, HINT_SIZE, TMST_TITLE_GOLD);
        x += HINT_LABEL_GAP;
        x += tmst_title_say(k, h[i].label, x, HINT_Y, HINT_SIZE, TMST_TITLE_WHITE) + gap;
    }
}
