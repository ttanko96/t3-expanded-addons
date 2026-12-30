/* Lines in the selector's title font (its screens only: 10, 9 and Team
 * Battle's), as Challenge Mode's: one colour, or gold and silver lit in bands,
 * drawn from the arcade HUD's finer cells where the Expanded has them.
 * Tournament Mode's, the Challenge's and the Jukebox's. */
#ifndef TMST_TITLE_FONT_H
#define TMST_TITLE_FONT_H

#include "tmst_overlay.h"

typedef enum { TMST_TITLE_WHITE, TMST_TITLE_GOLD, TMST_TITLE_SILVER, TMST_TITLE_YELLOW, TMST_TITLE_GREEN } TmstTitleMetal;
/* A character's cell (-1 none; 0 is the O), and a texel of it (u | v << 8). */
int tmst_title_glyph(char c);
uint32_t tmst_title_uv(int cell, int du, int dv);
/* A line from x, `size` in hundredths of the font's (13 units a letter);
 * capitals, digits, ! ? : and . , ' - / ( ). Returns its width. `level`: of 128 of
 * its light. Centred: on the screen, smaller where it would leave the 4:3. */
int tmst_title_say(TmstPrims *k, const char *s, int x, int y, int size, TmstTitleMetal m);
int tmst_title_say_dim(TmstPrims *k, const char *s, int x, int y, int size, TmstTitleMetal m, int level);
void tmst_title_centred(TmstPrims *k, const char *s, int y, int size, TmstTitleMetal m);
int tmst_title_width(const char *s, int size);
/* A mark the font lacks: a leaning bar in a black edge (0xBBGGRR). */
void tmst_title_mark(TmstPrims *k, uint32_t top, uint32_t low, int x, int y, int w, int h, int lean);
/* The metals' light down a letter, by its row (24), and its tint in `m`. */
typedef struct { int v; uint32_t rgb; } TmstTitleBand;
enum { TMST_TITLE_BANDS = 5 };
extern const TmstTitleBand tmst_title_bands[TMST_TITLE_BANDS + 1];
uint32_t tmst_title_metal(TmstTitleMetal m, uint32_t rgb);

/* The buttons at the screen's foot, under a rule (`line`, 0xBBGGRR): each a
 * word in gold, or a pictogram of the UI font (`icon` its colour, ARGB), and
 * what it does in white; centred, closer where they would not fit. The rule
 * is clear of a list's last line (to 442), the line of the visible bottom (468). */
enum { TMST_TITLE_HINT_TOP = 444, TMST_TITLE_LINE = 0x5a4a6a };
#define TMST_TITLE_CROSS 0xff7aa7ffu
#define TMST_TITLE_CIRCLE 0xffff6b6bu
typedef struct { const char *button; uint32_t icon; const char *label; } TmstTitleHint;
void tmst_title_hints(TmstPrims *k, uint32_t line, const TmstTitleHint *h, int n);

#endif
