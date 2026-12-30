#pragma once
#include "tmst_overlay.h"

void challenge_open(const char *progress_path);
int challenge_menu(int direction, int confirm, int back);
void challenge_home(void);
void challenge_scroll(int delta);
/* The choices under a finished run's result. */
enum { CHALLENGE_WAIT, CHALLENGE_RETRY, CHALLENGE_NEXT, CHALLENGE_MENU };
int challenge_result_input(int direction, int confirm, int back);
int challenge_next(void);
void challenge_draw(int result);
void challenge_health(void);
/* The rival's K.O. now would miss the goal; it came (he is left standing). */
int challenge_ko_misses(void);
void challenge_ko_missed(void);
int challenge_passed(void);
void challenge_preload(const char *key);
const char *challenge_title(void);
void challenge_start(void);
void challenge_roster(int (*lookup)(const char *));
/* Whether a stage is switched on and made (tmst_fixed_stage_ready): the REWARDS page's OFF. */
void challenge_stages(int (*ready)(int kind, int stage));
/* The BONUS stage of this number is unlocked by the medals' points. */
int challenge_stage_open(int stage);
int challenge_opponent(int drawn);
uint16_t challenge_buttons(uint16_t buttons);
/* The rival's string is on: his buttons, the AI held off (every fight frame). */
int challenge_rival_pad(uint16_t *buttons);
void challenge_frame(void);
void challenge_hud(void);
/* NIGHTMARE: how much of the fight's light is gone (0..255), over the whole screen. */
int challenge_darkness(void);
int challenge_finish(int won, const char *key, const char *name);
const char *challenge_player(void);
/* ... and its own clothes (a row of the Skin Selector, as challenge_dress). */
int challenge_wear(int *cat, int *number);
/* The challenge's fixed stage (TMST_TSTAGE_*, 0 none) and its rival's row of the
 * Skin Selector (TMST_CAT_*; 0 none). */
int challenge_stage(int *stage);
int challenge_dress(int *cat, int *number);
/* The CPU's level in this fight, 0: the tournament's first round's. */
int challenge_level(void);
int challenge_difficulty(void);
int challenge_side(void);
