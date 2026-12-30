/* tmst.tournament, tmst.challenge: TOURNAMENT and CHALLENGE in GAME OPTION's mode box.
 *
 * OPTION -> GAME OPTION shows, in a box at the top right, the modes the row
 * under the cursor affects (ARCADE ... PRACTICE, lit or dim). Tournament Mode
 * on, the box has a line TOURNAMENT (old gold); Challenge Mode on, a line
 * CHALLENGE (copper): lit where the row affects the mode, dim where not. Both
 * play as Team Battle: they follow its lamp, but for the rows they set
 * themselves. With neither the box is the game's. */
#ifndef TMST_TOURNAMENT_OPTIONS_H
#define TMST_TOURNAMENT_OPTIONS_H
#include <stdint.h>

/* Every VBlank, from the tournament's: which of the two modes are on. */
void tmst_tournament_options_tick(int tournament, int challenge);
/* From the tournament's visitor: the box's primitives moved and grown. */
void tmst_tournament_options_visit(uint32_t node);
#endif
