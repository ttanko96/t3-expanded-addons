/* tmst.tournament: the pictures of its screens, put together on the CPU.
 *
 * One canvas of 854 x 480 square pixels, the 16:9 screen (its middle 640 the
 * 4:3 one), shown over the game by the core's overlay (tmst_overlay.h). On
 * it: a background (addons/tmst/data/tournament/<name>.png, any size, made
 * to fit; the player may draw their own), the fighters' faces, lines, and
 * text in Tekken 3's title font.
 *
 * The game's things are measured in its screen units (368 across the 4:3
 * screen); on the canvas a unit is ART_UNIT_NUM / ART_UNIT_DEN pixels wide
 * and one pixel tall, as the player sees them.
 *
 * What comes from the game, read while it is in VRAM, never shipped:
 *   - the title font (the selector's: 1..9, A..Z, !; no 0), from the grid;
 *     its letters from the arcade HUD's finer cells where the install has
 *     them (mods/arcade-stages/hud-arcade.bin), in the font's own palette;
 *   - the stock fighters' grid icons (32 x 58), from the grid's own drawing;
 *   - the guests' icon and VS portrait (126 x 252), from their
 *     mods/ttt1/<Key>-T3-ui.jui (Panda's and Tiger's too), or the HD ones
 *     beside it where the install has them (Expanded 1.5.0 on:
 *     <Key>-T3-tile-hd.bin 64 x 116, <Key>-T3-portrait-hd.bin 168 x 252);
 *   - the stock fighters' VS portraits, from the loading screen's drawing,
 *     kept in addons/tmst/workspace/tournament/portraits/<key>.png for the
 *     next time (until then their icon stands in). */
#ifndef TMST_TOURNAMENT_ART_H
#define TMST_TOURNAMENT_ART_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

enum { ART_W = 854, ART_H = 480, ART_SAFE_X = 107, ART_SAFE_W = 640, ART_UNIT_NUM = 854, ART_UNIT_DEN = 490 };
typedef struct { uint32_t *px; int w, h; } ArtImage;          /* ARGB, alpha 0 = see-through */

extern uint32_t art_canvas[ART_W * ART_H];

/* ---- drawing on the canvas ---- */
/* The background `name` (data/tournament/<name>.png), or a plain dark one
 * when there is none. Loaded once. */
void art_background(const char *name);
void art_fill(int x, int y, int w, int h, uint32_t argb);              /* alpha blended */
void art_frame(int x, int y, int w, int h, int t, uint32_t argb);      /* a border t thick */
enum { ART_PLAIN = 0, ART_GREY = 1, ART_MIRROR = 2 };   /* modes, or'ed */
/* src scaled onto (x, y, w, h), bilinear; `alpha` 0..255 over it all. */
void art_blit(const ArtImage *src, int x, int y, int w, int h, int mode, int alpha);

/* ---- the title font ---- */
/* Read from VRAM (the selector's, on screen): 1 once it has been read. */
int art_font_capture(void);
int art_font_ready(void);
/* A line at (x, y): align 0 from x, 1 centred, 2 ending at x; `scale` in
 * hundredths (100: the selector's 14 x 24 units). `colour` 0: the font's own
 * gold; otherwise its light and dark in that colour (0xRRGGBB). A shadow
 * under it. Letters it lacks are spaces; 0 is drawn as O. Returns the width. */
/* In a line, the pad's buttons: a character of its own, a space after it. */
enum { ART_CROSS = 1, ART_CIRCLE, ART_TRIANGLE, ART_SQUARE };
#define ART_X ""
#define ART_O ""
int art_text(const char *s, int x, int y, int align, int scale, uint32_t colour);
/* Between art_letters_begin and _end (the tournament's screens) art_text
 * draws nothing on the canvas: its lines are kept for the caller, who draws
 * them over the picture by the GPU, sharp at any resolution, from the title
 * font as 4-bit cells: art_letters_strip's ART_STRIP_H rows of ART_W
 * halfwords. While the font has not been read art_text draws as ever. */
typedef struct { char s[128]; int x, y, align, scale; uint32_t colour; } ArtLine;
enum { ART_LINES = 48, ART_STRIP_H = 32, ART_CELL_H = 24, ART_CELL_W = 20,   /* a cell's room: 12 to a page of 64 halfwords */
       ART_CELL_CROSS = 36, ART_CELL_CIRCLE = 37, ART_BUTTON_W = 24,
       ART_CELL_BIG = 38, ART_BIG_W = 32, ART_BIG_HALF = 20 };  /* each two cells: its upper and lower half */
void art_letters_begin(void);
void art_letters_end(void);
int art_lines(const ArtLine **lines);
const uint16_t *art_letters_strip(void);
/* A character's cell (-1 none: a space, a mark), its texel in the strip (from
 * its first page: u over all pages) and its width in texels. */
int art_letter_cell(char c);
int art_cell_u(int cell);
int art_cell_w(int cell);
/* The cell of c's upper half in the announcements' font (the arcade HUD's 32 x 40; the letters of VS and
 * CHAMPION only), its lower half's the next; -1 none. */
int art_big_cell(char c);
/* A line's palette, 16 halfwords in the strip at (*x, *y): the colour's as
 * art_text's, ART_SHADOW, a button's (its cell's texel 2 half see-through),
 * ART_METAL_INK: white in a black edge, for the metals' light over it. A
 * line's own: the Challenge's gold and silver, and the big letters in them. */
enum { ART_SHADOW = 0x1000000, ART_CROSS_INK, ART_CIRCLE_INK, ART_METAL_INK,
       ART_GOLD_INK, ART_SILVER_INK, ART_BIG_GOLD, ART_BIG_SILVER };
/* Such a line's flat colour, any other's as it is. */
uint32_t art_flat_ink(uint32_t colour);
void art_letters_palette(uint32_t colour, int *x, int *y);
/* Challenge lettering: white with a black stroke, preferring arcade sprites. */
int art_text_outlined(const char *s, int x, int y, int align, int scale);
enum ArtLettering { ART_GOLD, ART_SILVER, ART_GREEN, ART_RED, ART_BRONZE };
void art_label(const char *s, int x, int y, int align, int scale, enum ArtLettering lettering);
void art_gold_heading(const char *s, int x, int y, int scale);
int art_text_width(const char *s, int scale);

/* ---- faces ---- */
/* Register metadata only. A negative stock ID denotes guest assets. */
void art_register_face(const char *key, int stock_id, int dr);
int art_icon_captured(const char *key);
/* The icon (32 x 58 units) and the VS portrait of a roster key, or NULL. */
const ArtImage *art_icon(const char *key);
const ArtImage *art_portrait(const char *key);
/* The loading screen's kept portrait (never the stock HD one), or NULL. */
const ArtImage *art_portrait_cached(const char *key);
/* A guest's from its .jui (the name of the file's key, as tekken3_guest_key);
 * dr: a DR character's, <Key>-DR-* (issue #39). */
void art_load_guest(const char *key, int dr);
/* A stock fighter's (ID 0..20) HD tile and portrait of the Expanded 1.5.1,
 * where its setup made them: drawn in place of the grid's and the loading
 * screen's. Nothing before 1.5.1. */
void art_load_stock_hd(const char *key, unsigned id);
/* Texels of the lower VRAM as a picture: the texture page word (E1's bits
 * 0..8), the palette word, u, v, w x h; colour 0 is see-through. */
int art_read_texture(uint32_t tpage, uint32_t clut, int u, int v, int w, int h, ArtImage *out);
/* Kept as a key's icon / portrait (the art module owns `im` afterwards). */
void art_set_icon(const char *key, ArtImage *im);
void art_set_portrait(const char *key, ArtImage *im, int save);

/* The canvas as a PNG (the guides). */
int art_write_png(const char *path);

#ifdef __cplusplus
}
#endif
#endif
