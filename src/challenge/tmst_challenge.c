#include "tmst_challenge.h"
#include "tmst_files.h"
#include "tmst_png.h"
#include "tmst_input.h"
#include "tmst_tournament_art.h"
#include "tmst_tournament_costume.h"
#include "tmst_tournament_stages.h"
#include "mod_plugins.h"
#include <stdio.h>
#include <sys/stat.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif

enum { CANON = 3, MODES = 4, PER_MODE = 40, CANON_BASE = CANON*PER_MODE, CANON_COUNT = 40, TASKS = CANON_BASE+CANON_COUNT, RETIRED = 46, MAX_RECORDS = TASKS*64, FPS = 60, SIDE = 64, LARGE = 160, STRIP = 3 * SIDE, LINE = 24,
       P1 = 0x800a9228, STRIDE = 0x188c, HP = 0x3f4, MAX_HP = 0x3f8,
       /* The game's own: set as the announcer says FIGHT and the fighters answer
        * the pad, clear from the KO on; the round's clock, in frames, down to 0. */
       LIVE = 0x80095470, CLOCK = 0x800adbcc,
       /* Set: no round time, the big number is no number and stands still. */
       ENDLESS = 0x800954b0,
       /* A fighter's combo counter (half): 0 unless he is reeling from a hit. */
       REELING = 0x80,
       /* The side the game reads his pad for (byte): 0 on the left, back is left; 1 on the right. */
       ON_RIGHT = 0xc6,
       /* Where a fighter stands (words, signed); touching, two are some 950 apart, at the start 2100. */
       AT_X = 0xf68, AT_Z = 0xf70,
       PAUSED = 0x80095494,
       /* The move a fighter plays: its record, and the frame of it, from 1 up. */
       MOVE = 0x54, MOVE_FRAME = 0x58 };
enum Rule { SPEED, SERIES, RISING, GLASS, PERFECT, GUARD, RELAY, SHRINK, NO_REPEAT, DRAIN,
    SPRINT, FUR, FIRST_HIT, LEECH, LOW_FINISH, REGEN_HP, WINDOW_WIN, DEBT, TEN_HITS,
    BOTH_DRAIN, COUNTER_WIN, REFLECT_HP, KO_ONLY, SWAP_HP, OPEN_GUARD, ARMOR_HP,
    HALF_FAST, LEECHED, TINY_WIN, NO_LP, LATE_START, LEFT_ONLY, THREE_QUARTERS,
    REVERSE_PAD, THREE_HITS, ROULETTE, PRESSURE, PUNCH_PAD, WAIT_HIT, KICK_PAD, CLEAN_END,
    HALVE_HP, BOSS_TEST, SHIFT_PAD,
    REPS, BOMB, SURVIVE, DOUBLE_HP, BURST, BERSERK,
    QUARTERS, MOMENTUM, BARRAGE, RISK, HURRY, RP_ONLY,
    ANSWER, RK_ONLY, FOSSIL, DEATH_WISH, NO_BACK, COMBOS,
    NO_UP, QUICK_KO, NO_DOWN, NO_DOUBLE, CHAOS, BIG_KO,
    THIEF, SOAK, PENALTY, ALL_BUTTONS, PRICE, GUARDIAN,
    NIGHTMARE, HEAVY, FURNACE, OPENINGS, IMMORTAL, SPARE,
    OUTAGE, CONTRACT, CURSE, LAPS
};
typedef struct {
    const char *title, *goal;
    int fights, seconds[3];
    enum Rule rule;
    const char *foes[5];
    const char *player;                 /* a fixed duel's own fighter, and his clothes (as dress) */
    struct { int cat, number; } wear;
    /* A challenge's own place and its rivals' clothes, the same on every try (the
     * user's lists, 2026-12-24, -25 and, for the Modifiers, -27): the stage's kind
     * (TMST_TSTAGE_*, 0 none) and number, for each rival the Skin Selector's
     * row (TMST_CAT_*, its number, 0 none). */
    struct { int kind, number; } at;
    struct { int cat, number; } dress[5];
} Task;
/* The save's IDs never change their fight: 0..119 the three categories' triples, 120..165 the
 * former 46 Canon Fights (retired: their lines are kept as they are, and counted nowhere),
 * from 166 the LEGACY DUELS. */
static int disk_id(int id) { return id < CANON_BASE ? id : id+RETIRED; }
static int from_disk(int id) {
    if (id >= CANON_BASE) id = id < CANON_BASE+RETIRED ? -1 : id-RETIRED;
    return id < TASKS ? id : -1;
}
static int mode_size(int category) {
    return category == MODES ? TASKS : category == CANON ? CANON_COUNT : PER_MODE;
}
static int task_mode(int id) { return id < CANON_BASE ? id % CANON : CANON; }
static int task_row(int id) { return id < CANON_BASE ? id / CANON : id-CANON_BASE; }
static int task_id(int category, int row) { return category == CANON ? CANON_BASE+row : row*CANON+category; }
/* The GAUNTLETS' four tiers of ten, a rule each (the user's list, 2026-12-25). */
#define FULL_HP "FULL HP ON EACH FIGHT."
#define ONE_BAR "EACH WIN RESTORES SOME OF YOUR HP."
#define HP_DROPS "HP DROPS FROM 100 TO 75 TO 50 TO 25 PERCENT."
#define HARDER "DIFFICULTY RISES EACH FIGHT."
static const Task tasks[TASKS] = {
    {"QUICK STRIKE", "BEAT BAEK AS FAST AS YOU CAN.", 1, {10,20,35}, SPEED, {"baek"},
        .at = {TMST_TSTAGE_T2,20}, .dress = {{TMST_CAT_TTT,1}}}, /* Korean Temple */
    {"TRIPLE THREAT", "PAUL, BRYAN, BRUCE\n" FULL_HP, 3, {36,55,95}, SERIES, {"paul","bryan","bruce"},
        .at = {TMST_TSTAGE_TTT,0}, .dress = {{TMST_CAT_TTT,1}, {TMST_CAT_T3,2}, {TMST_CAT_TTT,1}}}, /* Paul */
    {"GLASS CANNON", "BOTH FIGHTERS START AT 10 PERCENT HP.", 1, {2,6,12}, GLASS, {"xiaoyu"},
        .at = {TMST_TSTAGE_T3,3}, .dress = {{TMST_CAT_TTT,2}}}, /* Xiaoyu */
    {"UNTOUCHABLE", "BEAT MOKUJIN WITHOUT TAKING DAMAGE.", 1, {12,25,40}, PERFECT, {"mokujin"},
        .at = {TMST_TSTAGE_T3,2}, .dress = {{TMST_CAT_T3,2}}}, /* Yoshimitsu */
    {"THE ZOO", "KUMA, ROGER, PANDA, ALEX, GON\n" FULL_HP, 5, {60,95,150}, SERIES, {"kuma","roger","panda","alex","gon"},
        .at = {TMST_TSTAGE_T2,17}, .dress = {{TMST_CAT_T3,1}, {TMST_CAT_TTT,1}, {TMST_CAT_T3,1}, {TMST_CAT_TTT,1}, {TMST_CAT_T3,2}}}, /* Beach */
    {"NO REPEATS", "THE SAME ATTACK BUTTON TWICE IN A ROW\nDEALS NO DAMAGE.", 1, {16,23,35}, NO_REPEAT, {"lei"},
        .at = {TMST_TSTAGE_T3,5}, .dress = {{TMST_CAT_TTT,2}}}, /* Lei */
    {"HEALTHY", "BEAT DOCTOR B. WITH AT LEAST\nHALF YOUR HP LEFT.", 1, {10,18,30}, GUARD, {"drb"},
        .at = {TMST_TSTAGE_T3,14}, .dress = {{TMST_CAT_T3,1}}}, /* Doctor B. */
    {"NEXT GEN DUO", "HWOARANG, JIN\n" FULL_HP, 2, {24,36,60}, SERIES, {"hwoarang","jin"},
        .at = {TMST_TSTAGE_T3,8}, .dress = {{TMST_CAT_TTT,2}, {TMST_CAT_T3,2}}}, /* Jin */
    {"SLOW BURN", "LOSE 10 HP PER SECOND, DOWN TO 1 HP.\nWIN THE FIGHT.", 1, {14,19,25}, DRAIN, {"michelle"},
        .at = {TMST_TSTAGE_T1,9}, .dress = {{TMST_CAT_TTT,3}}}, /* Szechwan */
    {"SPEED DRAGON", "BEAT LAW WITHIN 15 SECONDS.", 1, {6,10,15}, SPRINT, {"law"},
        .at = {TMST_TSTAGE_T3,1}, .dress = {{TMST_CAT_TTT,2}}}, /* Law */
    {"GIRL POWER", "NINA, JUN, XIAOYU, LILI, MICHELLE\n" FULL_HP, 5, {60,95,150}, SERIES, {"nina","jun","xiaoyu","lili","michelle"},
        .at = {TMST_TSTAGE_T1,0}, .dress = {{TMST_CAT_T3,2}, {TMST_CAT_TTT,3}, {TMST_CAT_TTT,3}, {TMST_CAT_TTT,1}, {TMST_CAT_LEGACY,1}}}, /* Windermere; Lili T5DR P1 */
    {"THICK FUR", "KUMA TAKES HALF DAMAGE UNTIL YOU LAND\n3 HITS IN A ROW. HIS HITS RESET THIS.", 1, {17,25,40}, FUR, {"kuma"},
        .at = {TMST_TSTAGE_T1,5}, .dress = {{TMST_CAT_T3,1}}}, /* King George Island */
    {"FIRST HIT", "DAMAGE NINA BEFORE SHE HITS YOU,\nTHEN WIN.", 1, {9,17,30}, FIRST_HIT, {"nina"},
        .at = {TMST_TSTAGE_T3,9}, .dress = {{TMST_CAT_T3,1}}}, /* Nina */
    {"OLD RIVALS", "PAUL, KUMA\n" FULL_HP, 2, {24,36,60}, SERIES, {"paul","kuma"},
        .at = {TMST_TSTAGE_T3,0}, .dress = {{TMST_CAT_T3,1}, {TMST_CAT_T3,1}}}, /* Paul */
    {"VAMPIRE", "START WITH 1 HP. DRAIN YOUR RIVAL.\nALL DAMAGE YOU DEAL BECOMES YOUR HP.", 1, {15,20,35}, LEECH, {"anna"},
        .at = {TMST_TSTAGE_T2,16}, .dress = {{TMST_CAT_T3,1}}}, /* Taj Mahal */
    {"ON THE EDGE", "DROP BELOW 20 PERCENT HP,\nTHEN BEAT KING.", 1, {26,36,45}, LOW_FINISH, {"king"},
        .at = {TMST_TSTAGE_T2,4}, .dress = {{TMST_CAT_LEGACY,1}}}, /* Church Sanctuary */
    {"JACK FACTORY", "P. JACK, JACK-2, GUN JACK\n" FULL_HP, 3, {36,55,95}, SERIES, {"pjack","jack2","gunjack"},
        .at = {TMST_TSTAGE_T2,8}, .dress = {{TMST_CAT_TTT,2}, {TMST_CAT_LEGACY,1}, {TMST_CAT_TTT,1}}}, /* Akihabara */
    {"REGENERATOR", "OGRE HEALS 15 HP EACH SECOND\nAFTER TWO SECONDS WITHOUT DAMAGE.", 1, {18,25,38}, REGEN_HP, {"ogre"},
        .at = {TMST_TSTAGE_T3,6}, .dress = {{TMST_CAT_T3,1}}}, /* Ogre */
    {"EXACT FINISH", "BEAT LEI BETWEEN 15 AND 20 SECONDS.", 1, {16,18,20}, WINDOW_WIN, {"lei"},
        .at = {TMST_TSTAGE_TTT,5}, .dress = {{TMST_CAT_T3,2}}}, /* Lei */
    {"WILLIAMS", "NINA, ANNA\n" FULL_HP, 2, {24,36,60}, SERIES, {"nina","anna"},
        .at = {TMST_TSTAGE_T1,7}, .dress = {{TMST_CAT_LEGACY,1}, {TMST_CAT_LEGACY,1}}}, /* Venezia */
    {"BLOOD DEBT", "EACH 2 SECONDS WITHOUT DEALING\nDAMAGE COSTS YOU 5 PERCENT HP.", 1, {14,21,35}, DEBT, {"kazuya"},
        .at = {TMST_TSTAGE_T1,2}, .dress = {{TMST_CAT_LEGACY,1}}}, /* Acropolis */
    {"TEN STRIKES", "BEAT PAUL IN AT MOST TEN\nDAMAGING HITS.", 1, {10,18,30}, TEN_HITS, {"paul"},
        .at = {TMST_TSTAGE_T2,3}, .dress = {{TMST_CAT_TTT,2}}}, /* New York City */
    {"MISHIMA HIGH", "XIAOYU, JIN, PANDA\n" FULL_HP, 3, {36,55,95}, SERIES, {"xiaoyu","jin","panda"},
        .at = {TMST_TSTAGE_TTT,7}, .dress = {{TMST_CAT_T3,3}, {TMST_CAT_T3,3}, {TMST_CAT_TTT,2}}}, /* the school */
    {"SUDDEN DEATH", "BOTH FIGHTERS LOSE 15 HP A SECOND,\nDOWN TO 1 HP.", 1, {6,12,20}, BOTH_DRAIN, {"bryan"},
        .at = {TMST_TSTAGE_T3,0}, .dress = {{TMST_CAT_T3,2}}}, /* Paul */
    {"PAYBACK", "LET BRYAN DAMAGE YOU FIRST,\nTHEN WIN THE FIGHT.", 1, {14,24,40}, COUNTER_WIN, {"bryan"},
        .at = {TMST_TSTAGE_T3,0}, .dress = {{TMST_CAT_TTT,1}}}, /* Paul */
    {"MASKED WARRIORS", "KING, ARMOR KING, YOSHIMITSU, KUNIMITSU\n" FULL_HP, 4, {48,75,115}, SERIES, {"king","armorking","yoshimitsu","kunimitsu"},
        .at = {TMST_TSTAGE_TTT,11}, .dress = {{TMST_CAT_T3,2}, {TMST_CAT_LEGACY,1}, {TMST_CAT_LEGACY,1}, {TMST_CAT_TTT,1}}}, /* King */
    {"MIRROR DAMAGE", "TAKE HALF OF THE DAMAGE\nYOU DEAL. REFLECTION STOPS AT 1 HP.", 1, {16,20,35}, REFLECT_HP, {"nina"},
        .at = {TMST_TSTAGE_TTT,9}, .dress = {{TMST_CAT_TTT,2}}}, /* Nina */
    {"KNOCKOUT", "BELOW 25 PERCENT HP, GUN JACK MUST FALL\nIN 5 SECONDS, OR HE HEALS TO 50 PERCENT.", 1, {10,19,32}, KO_ONLY, {"gunjack"},
        .at = {TMST_TSTAGE_TTT,9}, .dress = {{TMST_CAT_T3,3}}}, /* Nina */
    {"FOUR MASTERS", "LEI, WANG, LAW, GANRYU\n" FULL_HP, 4, {48,75,115}, SERIES, {"lei","wang","law","ganryu"},
        .at = {TMST_TSTAGE_BONUS,3}, .dress = {{TMST_CAT_T3,1}, {TMST_CAT_TTT,1}, {TMST_CAT_LEGACY,1}, {TMST_CAT_TTT,1}}}, /* Mountain Training Grounds */
    {"LIFE SWAP", "SWAP HEALTH PERCENTAGES EVERY 8 SECONDS.", 1, {14,20,25}, SWAP_HP, {"lee"},
        .at = {TMST_TSTAGE_TTT,1}, .dress = {{TMST_CAT_TTT,2}}}, /* Law */
    {"SAFE START", "TAKE NO DAMAGE FOR THE FIRST\n10 SECONDS AND BEAT HWOARANG.", 1, {10,19,32}, OPEN_GUARD, {"hwoarang"},
        .at = {TMST_TSTAGE_TTT,4}, .dress = {{TMST_CAT_T3,1}}}, /* Hwoarang */
    {"BRUCE LEE", "BRUCE, LEE\n" ONE_BAR, 2, {28,38,64}, RELAY, {"bruce","lee"},
        .at = {TMST_TSTAGE_T1,10}, .dress = {{TMST_CAT_TTT,2}, {TMST_CAT_TTT,3}}}, /* Chicago */
    {"IRON BODY", "GUN JACK RECOVERS HALF OF EACH\nNONLETHAL HIT.", 1, {16,30,48}, ARMOR_HP, {"gunjack"},
        .at = {TMST_TSTAGE_T3,9}, .dress = {{TMST_CAT_T3,2}}}, /* Nina */
    {"FAST START", "CUT EDDY TO HALF HP WITHIN\n8 SECONDS, THEN WIN.", 1, {9,16,28}, HALF_FAST, {"eddy"},
        .at = {TMST_TSTAGE_TTT,13}, .dress = {{TMST_CAT_TTT,1}}}, /* Eddy-A */
    {"JIN'S REVENGE", "JIN, DEVIL JIN\n" ONE_BAR, 2, {28,38,64}, RELAY, {"jin","deviljin"},
        .at = {TMST_TSTAGE_T2,4}, .dress = {{TMST_CAT_T3,1}, {TMST_CAT_TTT,1}}}, /* Church Sanctuary */
    {"REVERSE VAMPIRE", "HEIHACHI HEALS BY ALL THE DAMAGE\nHE DEALS TO YOU.", 1, {16,23,38}, LEECHED, {"heihachi"},
        .at = {TMST_TSTAGE_TTT,12}, .dress = {{TMST_CAT_TTT,2}}}, /* Heihachi */
    {"GREAT SISTER", "BEAT ANNA WITH AT MOST 5 HP LEFT.", 1, {26,36,50}, TINY_WIN, {"anna"},
        .at = {TMST_TSTAGE_T2,16}, .dress = {{TMST_CAT_T3,1}}}, /* Taj Mahal */
    {"CAPOEIRA CLASS", "EDDY, TIGER\n" ONE_BAR, 2, {28,38,64}, RELAY, {"eddy","tiger"},
        .at = {TMST_TSTAGE_T3,10}, .dress = {{TMST_CAT_T3,1}, {TMST_CAT_T3,3}}}, /* Eddy */
    {"BROKEN ARM", "LEFT PUNCH IS DISABLED.", 1, {17,24,36}, NO_LP, {"king"},
        .at = {TMST_TSTAGE_T2,4}, .dress = {{TMST_CAT_LEGACY,3}}}, /* Church Sanctuary */
    {"HALF BLOOD", "DROP BELOW HALF HP BEFORE YOU DEAL\nANY DAMAGE, THEN DEFEAT JIN.", 1, {20,32,48}, LATE_START, {"jin"},
        .at = {TMST_TSTAGE_T3,8}, .dress = {{TMST_CAT_T3,1}}}, /* Jin */
    {"JURASSIC ENCOUNTER", "ALEX, GON\n" ONE_BAR, 2, {28,38,64}, RELAY, {"alex","gon"},
        .at = {TMST_TSTAGE_T2,14}, .dress = {{TMST_CAT_TTT,1}, {TMST_CAT_T3,1}}}, /* Hills */
    {"HALF A FIGHTER", "LEFT PUNCH AND LEFT KICK ONLY.", 1, {15,23,38}, LEFT_ONLY, {"paul"},
        .at = {TMST_TSTAGE_T2,3}, .dress = {{TMST_CAT_TTT,1}}}, /* New York City */
    {"HIGH GROUND", "BEAT JULIA WITH AT LEAST\n75 PERCENT HP LEFT.", 1, {11,20,34}, THREE_QUARTERS, {"julia"},
        .at = {TMST_TSTAGE_T1,4}, .dress = {{TMST_CAT_TTT,1}}}, /* Monument Valley */
    {"MANJI MADNESS", "YOSHIMITSU, DOCTOR B., KUNIMITSU\n" ONE_BAR, 3, {42,57,98}, RELAY, {"yoshimitsu","drb","kunimitsu"},
        .at = {TMST_TSTAGE_T2,7}, .dress = {{TMST_CAT_TTT,1}, {TMST_CAT_T3,2}, {TMST_CAT_TTT,3}}}, /* Serene Forest */
    {"BACKWARDS", "LEFT AND RIGHT ARE REVERSED.", 1, {12,22,42}, REVERSE_PAD, {"yoshimitsu"},
        .at = {TMST_TSTAGE_T1,8}, .dress = {{TMST_CAT_TTT,2}}}, /* Angkor Wat */
    {"THREE CHANCES", "BEAT YOSHIMITSU WHILE TAKING\nAT MOST 3 DAMAGING HITS.", 1, {12,22,38}, THREE_HITS, {"yoshimitsu"},
        .at = {TMST_TSTAGE_T2,7}, .dress = {{TMST_CAT_T3,2}}}, /* Serene Forest */
    {"DUMMY DASH", "MOKUJIN, TETSUJIN\n" ONE_BAR, 2, {28,38,64}, RELAY, {"mokujin","tetsujin"},
        .at = {TMST_TSTAGE_TTT,2}, .dress = {{TMST_CAT_T3,1}, {TMST_CAT_TTT,1}}}, /* Yoshimitsu */
    {"BUTTON ROULETTE", "ONE ATTACK BUTTON AT A TIME.\nLP, RP, LK, RK. CHANGE EVERY 3 SECONDS.", 1, {17,28,45}, ROULETTE, {"xiaoyu"},
        .at = {TMST_TSTAGE_TTT,3}, .dress = {{TMST_CAT_TTT,1}}}, /* Xiaoyu */
    {"PRESSURE", "HIT XIAOYU AT LEAST ONCE\nEVERY 4 SECONDS UNTIL YOU WIN.", 1, {10,17,28}, PRESSURE, {"xiaoyu"},
        .at = {TMST_TSTAGE_T3,7}, .dress = {{TMST_CAT_T3,3}}}, /* the school */
    {"HEAVEN AND HELL", "ANGEL, DEVIL\n" ONE_BAR, 2, {28,38,64}, RELAY, {"angel","devil"},
        .at = {TMST_TSTAGE_T2,22}, .dress = {{TMST_CAT_TTT,1}, {TMST_CAT_TTT,1}}}, /* Mirror Darkness */
    {"BOXING NIGHT", "KICK BUTTONS DISABLED AGAINST BRUCE.", 1, {8,18,36}, PUNCH_PAD, {"bruce"},
        .at = {TMST_TSTAGE_T1,3}, .dress = {{TMST_CAT_TTT,2}}}, /* Stadium */
    {"PATIENT HUNTER", "WAIT 12 SECONDS BEFORE YOU\nDAMAGE KUMA, THEN WIN.", 1, {21,30,45}, WAIT_HIT, {"kuma"},
        .at = {TMST_TSTAGE_T1,1}, .dress = {{TMST_CAT_T3,1}}}, /* Kyoto */
    {"FAMILY TIME", "MICHELLE, JULIA, JUN, JIN\n" ONE_BAR, 4, {56,78,120}, RELAY, {"michelle","julia","jun","jin"},
        .at = {TMST_TSTAGE_T2,2}, .dress = {{TMST_CAT_TTT,1}, {TMST_CAT_T3,1}, {TMST_CAT_TTT,2}, {TMST_CAT_TTT,2}}}, /* Morning Fields */
    {"KICK SCHOOL", "PUNCH BUTTONS DISABLED AGAINST BAEK.", 1, {13,22,36}, KICK_PAD, {"baek"},
        .at = {TMST_TSTAGE_T3,4}, .dress = {{TMST_CAT_TTT,1}}}, /* Hwoarang */
    {"CLEAN FINISH", "BEAT ARMOR KING WITHOUT TAKING\nDAMAGE IN THE FINAL 5 SECONDS.", 1, {12,21,36}, CLEAN_END, {"armorking"},
        .at = {TMST_TSTAGE_TTT,11}, .dress = {{TMST_CAT_TTT,1}}}, /* King */
    {"LAB ESCAPE", "YOSHIMITSU, BRYAN, DOCTOR B.\n" ONE_BAR, 3, {42,57,98}, RELAY, {"yoshimitsu","bryan","drb"},
        .at = {TMST_TSTAGE_T3,14}, .dress = {{TMST_CAT_T3,1}, {TMST_CAT_T3,1}, {TMST_CAT_T3,1}}}, /* Doctor B. */
    {"FADING POWER", "START AT FULL HP. LOSE HALF YOUR\nCURRENT HP EVERY 6 SECONDS.", 1, {9,16,27}, HALVE_HP, {"heihachi"},
        .at = {TMST_TSTAGE_T3,12}, .dress = {{TMST_CAT_T3,1}}}, /* Heihachi */
    {"SHINOBI LESSON", "BEAT KUNIMITSU IN 25 SECONDS.\nKEEP AT LEAST HALF YOUR HP.", 1, {12,19,25}, BOSS_TEST, {"kunimitsu"},
        .at = {TMST_TSTAGE_T2,10}, .dress = {{TMST_CAT_TTT,1}}}, /* Cambodian Wetlands */
    {"DOJO TOUR", "PAUL, LAW, BAEK, HWOARANG\n" ONE_BAR, 4, {56,78,120}, RELAY, {"paul","law","baek","hwoarang"},
        .at = {TMST_TSTAGE_BONUS,1}, .dress = {{TMST_CAT_T3,1}, {TMST_CAT_LEGACY,2}, {TMST_CAT_TTT,1}, {TMST_CAT_TTT,1}}}, /* Marshall's Dojo */
    {"SHIFT CHANGE", "PUNCHES FIRST. SWITCH BETWEEN\nPUNCHES AND KICKS EVERY 5 SECONDS.", 1, {15,23,39}, SHIFT_PAD, {"law"},
        .at = {TMST_TSTAGE_T2,9}, .dress = {{TMST_CAT_T3,3}}}, /* The Great Wall */
    {"EXCELLENT WORKOUT", "LAND 6 HITS IN A ROW\nWITHOUT BEING HIT, THEN BEAT LEE.", 1, {12,22,36}, REPS, {"lee"},
        .at = {TMST_TSTAGE_T2,13}, .dress = {{TMST_CAT_TTT,1}}}, /* Launch Pad */
    {"MISHIMA HEIR", "JIN, LEE, KAZUYA, HEIHACHI\n" HP_DROPS, 4, {52,82,124}, SHRINK, {"jin","lee","kazuya","heihachi"},
        .at = {TMST_TSTAGE_T2,6}, .dress = {{TMST_CAT_TTT,1}, {TMST_CAT_TTT,2}, {TMST_CAT_TTT,1}, {TMST_CAT_TTT,1}}}, /* Pagoda Temple */
    {"TIME BOMB", "ONLY THE BOMB KILLS, AFTER 10 SECONDS.\nPASS IT WITH A COMBO OF 3 HITS.", 1, {12,20,32}, BOMB, {"anna"},
        .at = {TMST_TSTAGE_T2,11}, .dress = {{TMST_CAT_TTT,1}}}, /* Athens */
    {"HARA KIRI", "SURVIVE 15 SECONDS ON 1 HP,\nTHEN BEAT GANRYU.", 1, {20,27,39}, SURVIVE, {"ganryu"},
        .at = {TMST_TSTAGE_T2,15}, .dress = {{TMST_CAT_TTT,2}}}, /* Kyoto at Sunset */
    {"DIVINE CREATURES", "ANGEL, DEVIL, OGRE, UNKNOWN\n" HP_DROPS, 4, {52,82,124}, SHRINK, {"angel","devil","ogre","unknown"},
        .at = {TMST_TSTAGE_TTT,14}, .dress = {{TMST_CAT_TTT,1}, {TMST_CAT_TTT,2}, {TMST_CAT_TTT,1}, {TMST_CAT_TTT,1}}}, /* Unknown */
    {"DOUBLE DAMAGE", "HARD CPU. BOTH TAKE DOUBLE DAMAGE, DOWN\nTO 1 HP. LAND THE FINISHING HIT YOURSELF.", 1, {11,21,36}, DOUBLE_HP, {"king"},
        .at = {TMST_TSTAGE_T3,11}, .dress = {{TMST_CAT_TTT,2}}}, /* King */
    {"TRAINING DUMMY", "DEAL 50 DAMAGE WITHIN 3 SECONDS\nOF YOUR FIRST HIT, THEN BEAT TETSUJIN.", 1, {12,22,36}, BURST, {"tetsujin"},
        .at = {TMST_TSTAGE_TTT,2}, .dress = {{TMST_CAT_TTT,1}}}, /* Yoshimitsu */
    {"HEAVYWEIGHTS", "GANRYU, JACK-2, ARMOR KING, TRUE OGRE\n" HP_DROPS, 4, {52,82,124}, SHRINK, {"ganryu","jack2","armorking","trueogre"},
        .at = {TMST_TSTAGE_T2,15}, .dress = {{TMST_CAT_LEGACY,1}, {TMST_CAT_TTT,2}, {TMST_CAT_TTT,1}, {TMST_CAT_T3,2}}}, /* Kyoto at Sunset */
    {"BERSERKER", "BELOW 25 PERCENT HP, HEIHACHI\nDEALS DOUBLE DAMAGE.", 1, {15,23,36}, BERSERK, {"heihachi"},
        .at = {TMST_TSTAGE_TTT,8}, .dress = {{TMST_CAT_LEGACY,2}}}, /* Jin */
    {"QUARTER LIFE", "CUT JUN'S HP BY A QUARTER\nEVERY 5 SECONDS.", 1, {10,15,20}, QUARTERS, {"jun"},
        .at = {TMST_TSTAGE_T2,2}, .dress = {{TMST_CAT_TTT,2}}}, /* Morning Fields */
    {"REVERSE LADDER", "UNKNOWN, OGRE, KAZUYA, ROGER\n" HP_DROPS, 4, {52,82,124}, SHRINK, {"unknown","ogre","kazuya","roger"},
        .at = {TMST_TSTAGE_T2,0}, .dress = {{TMST_CAT_TTT,2}, {TMST_CAT_T3,2}, {TMST_CAT_TTT,2}, {TMST_CAT_TTT,1}}}, /* Grand Canyon */
    {"MOMENTUM", "EACH HIT IN A ROW ADDS 2 DAMAGE, UP TO\n10, FOR BOTH. A HIT TAKEN RESETS IT.", 1, {12,21,36}, MOMENTUM, {"eddy"},
        .at = {TMST_TSTAGE_TTT,10}, .dress = {{TMST_CAT_T3,2}}}, /* Eddy */
    {"EIGHT BLOWS", "LAND 8 HITS WITHIN 10 SECONDS,\nTHEN BEAT JACK-2.", 1, {12,21,35}, BARRAGE, {"jack2"},
        .at = {TMST_TSTAGE_T2,8}, .dress = {{TMST_CAT_TTT,1}}}, /* Akihabara */
    {"NIGHT CLUB", "TIGER, LEE, ANNA, EDDY\n" HP_DROPS, 4, {52,82,124}, SHRINK, {"tiger","lee","anna","eddy"},
        .at = {TMST_TSTAGE_T2,5}, .dress = {{TMST_CAT_T3,3}, {TMST_CAT_TTT,3}, {TMST_CAT_T3,3}, {TMST_CAT_TTT,2}}}, /* Hong Kong Rooftop */
    {"RISK AND REWARD", "START AT HALF HP. HITS HEAL 5 HP.\nGETTING HIT COSTS 5 EXTRA HP.", 1, {11,20,35}, RISK, {"hwoarang"},
        .at = {TMST_TSTAGE_T3,4}, .dress = {{TMST_CAT_T3,2}}}, /* Hwoarang */
    {"HURRIED HUNTER", "HIT PANDA AT LEAST ONCE\nEVERY 3 SECONDS UNTIL YOU WIN.", 1, {10,17,28}, HURRY, {"panda"},
        .at = {TMST_TSTAGE_T3,3}, .dress = {{TMST_CAT_TTT,2}}}, /* Xiaoyu */
    {"COPYCATS", "MOKUJIN, TETSUJIN, OGRE, UNKNOWN\n" HP_DROPS, 4, {52,82,124}, SHRINK, {"mokujin","tetsujin","ogre","unknown"},
        .at = {TMST_TSTAGE_TTT,6}, .dress = {{TMST_CAT_TTT,1}, {TMST_CAT_TTT,2}, {TMST_CAT_TTT,2}, {TMST_CAT_TTT,2}}}, /* Ogre */
    {"RIGHT HAND", "RIGHT PUNCH ONLY.", 1, {10,19,34}, RP_ONLY, {"ganryu"},
        .at = {TMST_TSTAGE_T1,6}, .dress = {{TMST_CAT_TTT,1}}}, /* Fiji */
    {"REVENGER", "EACH TIME BRUCE HITS YOU,\nHIT HIM BACK WITHIN 3 SECONDS.", 1, {12,22,38}, ANSWER, {"bruce"},
        .at = {TMST_TSTAGE_T2,0}, .dress = {{TMST_CAT_TTT,1}}}, /* Grand Canyon */
    {"KUNG FU NIGHT", "LEI, LEE, WANG, FENG\n" HP_DROPS, 4, {52,82,124}, SHRINK, {"lei","lee","wang","feng"},
        .at = {TMST_TSTAGE_TTT,5}, .dress = {{TMST_CAT_TTT,1}, {TMST_CAT_TTT,1}, {TMST_CAT_TTT,2}, {TMST_CAT_TTT,1}}}, /* Lei; Feng T5DR P1 */
    {"HEAVY KICKS", "RIGHT KICK ONLY.", 1, {12,21,36}, RK_ONLY, {"law"},
        .at = {TMST_TSTAGE_T3,1}, .dress = {{TMST_CAT_T3,2}}}, /* Law */
    {"FOSSIL FIGHT", "PRESS NOTHING FOR 3 SECONDS\nWITHOUT BEING HIT, THEN BEAT ALEX.", 1, {13,24,40}, FOSSIL, {"alex"},
        .at = {TMST_TSTAGE_T2,14}, .dress = {{TMST_CAT_TTT,1}}}, /* Hills */
    {"WRESTLE LADDER", "KING, JULIA, ARMOR KING, MICHELLE\n" HP_DROPS, 4, {52,82,124}, SHRINK, {"king","julia","armorking","michelle"},
        .at = {TMST_TSTAGE_T3,11}, .dress = {{TMST_CAT_TTT,1}, {TMST_CAT_T3,2}, {TMST_CAT_TTT,2}, {TMST_CAT_TTT,2}}}, /* King */
    {"DEATH WISH", "YOU DEAL HALF DAMAGE ABOVE HALF HP,\nDOUBLE DAMAGE BELOW 25 PERCENT.", 1, {24,32,40}, DEATH_WISH, {"king"},
        .at = {TMST_TSTAGE_TTT,0}, .dress = {{TMST_CAT_T3,1}}}, /* Paul */
    {"TIME TRIAL", "TAKE THE SECOND HALF OF MICHELLE'S\nHP FASTER THAN THE FIRST.", 1, {13,24,38}, LAPS, {"michelle"},
        .at = {TMST_TSTAGE_T2,19}, .dress = {{TMST_CAT_TTT,1}}}, /* Arizona Desert */
    {"DEVIL WITHIN", "KAZUYA, DEVIL, JIN, DEVIL JIN\n" HP_DROPS, 4, {52,82,124}, SHRINK, {"kazuya","devil","jin","deviljin"},
        .at = {TMST_TSTAGE_T2,21}, .dress = {{TMST_CAT_TTT,1}, {TMST_CAT_LEGACY,1}, {TMST_CAT_T3,1}, {TMST_CAT_TTT,1}}}, /* Eternal Darkness */
    {"NO BACKSTEP", "BACK INPUT DISABLED.", 1, {17,26,40}, NO_BACK, {"gon"},
        .at = {TMST_TSTAGE_T3,13}, .dress = {{TMST_CAT_T3,2}}}, /* Gon */
    {"COMBO CRUSHER", "ONLY COMBOS OF 3 OR MORE HITS\nDAMAGE P. JACK. BEAT HIM.", 1, {15,27,42}, COMBOS, {"pjack"},
        .at = {TMST_TSTAGE_T2,18}, .dress = {{TMST_CAT_TTT,1}}}, /* London Ruins */
    {"DANGEROUS DINNER", "PAUL, KUMA, LAW, GANRYU\n" HP_DROPS, 4, {52,82,124}, SHRINK, {"paul","kuma","law","ganryu"},
        .at = {TMST_TSTAGE_BONUS,0}, .dress = {{TMST_CAT_T3,2}, {TMST_CAT_TTT,1}, {TMST_CAT_T3,1}, {TMST_CAT_TTT,3}}}, /* Takkle Town's */
    {"LOW CEILING", "UP INPUT DISABLED.", 1, {9,18,33}, NO_UP, {"panda"},
        .at = {TMST_TSTAGE_T2,9}, .dress = {{TMST_CAT_TTT,1}}}, /* The Great Wall */
    {"TEN SECOND RUSH", "KO ROGER WITHIN 10 SECONDS\nOF YOUR FIRST HIT.", 1, {8,13,22}, QUICK_KO, {"roger"},
        .at = {TMST_TSTAGE_T1,6}, .dress = {{TMST_CAT_TTT,1}}}, /* Fiji */
    {"HIRED GUNS", "NINA, KUNIMITSU, GUN JACK\n" HARDER, 3, {51,61,100}, RISING, {"nina","kunimitsu","gunjack"},
        .at = {TMST_TSTAGE_T2,18}, .dress = {{TMST_CAT_TTT,1}, {TMST_CAT_TTT,2}, {TMST_CAT_T3,1}}}, /* London Ruins */
    {"STANDING ROOM", "DOWN INPUT DISABLED.", 1, {8,17,32}, NO_DOWN, {"julia"},
        .at = {TMST_TSTAGE_T3,12}, .dress = {{TMST_CAT_TTT,2}}}, /* Heihachi */
    {"ONE MISTAKE", "NEVER LET TIGER LAND\nTWO ATTACKS IN A ROW.", 1, {12,22,36}, NO_DOUBLE, {"tiger"},
        .at = {TMST_TSTAGE_T2,17}, .dress = {{TMST_CAT_T3,3}}}, /* Beach */
    {"OLD BUT GOLD", "WANG, DOCTOR B., HEIHACHI\n" HARDER, 3, {51,61,100}, RISING, {"wang","drb","heihachi"},
        .at = {TMST_TSTAGE_TTT,1}, .dress = {{TMST_CAT_TTT,1}, {TMST_CAT_T3,1}, {TMST_CAT_T3,2}}}, /* Law */
    {"CHAOS BATTLE", "THE RULE CHANGES EVERY 4 SECONDS.\nLEFT, KICKS, REVERSE, RIGHT, PUNCHES.", 1, {15,25,40}, CHAOS, {"mokujin"},
        .at = {TMST_TSTAGE_T2,10}, .dress = {{TMST_CAT_TTT,1}}}, /* Cambodian Wetlands */
    {"CLEAN KO", "KO WANG WITH ONE HIT WHILE\nHE STILL HAS AT LEAST 20 HP.", 1, {12,22,38}, BIG_KO, {"wang"},
        .at = {TMST_TSTAGE_T2,1}, .dress = {{TMST_CAT_LEGACY,1}}}, /* Szechwan Fields */
    {"COLD SLEEP", "NINA, ANNA, BRYAN\n" HARDER, 3, {51,61,100}, RISING, {"nina","anna","bryan"},
        .at = {TMST_TSTAGE_T3,9}, .dress = {{TMST_CAT_TTT,2}, {TMST_CAT_T3,2}, {TMST_CAT_TTT,2}}}, /* Nina */
    {"BUTTON THIEF", "EACH HIT TAKEN STEALS LP, RP, THEN LK.\nEACH HIT YOU LAND GETS ONE BACK.", 1, {12,22,36}, THIEF, {"kunimitsu"},
        .at = {TMST_TSTAGE_T3,2}, .dress = {{TMST_CAT_TTT,2}}}, /* Yoshimitsu */
    {"BERSERKER HUNT", "TAKE AT LEAST 5 DAMAGING HITS,\nTHEN BEAT KAZUYA.", 1, {18,28,42}, SOAK, {"kazuya"},
        .at = {TMST_TSTAGE_T2,21}, .dress = {{TMST_CAT_LEGACY,1}}}, /* Eternal Darkness */
    {"MOTHER'S SHADOW", "JUN, DEVIL JIN, UNKNOWN\n" HARDER, 3, {51,61,100}, RISING, {"jun","deviljin","unknown"},
        .at = {TMST_TSTAGE_T2,12}, .dress = {{TMST_CAT_TTT,1}, {TMST_CAT_TTT,1}, {TMST_CAT_TTT,1}}}, /* Nowhere Desert */
    {"TIME PENALTY", "BEAT JIN IN 30 SECONDS. EACH HIT\nTAKEN CUTS 3 SECONDS OFF THE CLOCK.", 1, {13,20,28}, PENALTY, {"jin"},
        .at = {TMST_TSTAGE_T3,7}, .dress = {{TMST_CAT_T3,3}}}, /* the school */
    {"FOUR LIMBS", "LAND A HIT WITH EACH ATTACK BUTTON,\nTHEN BEAT HEIHACHI.", 1, {13,24,38}, ALL_BUTTONS, {"heihachi"},
        .at = {TMST_TSTAGE_T2,6}, .dress = {{TMST_CAT_LEGACY,1}}}, /* Pagoda Temple */
    {"SZECHWAN RUN", "PANDA, XIAOYU, WANG\n" HARDER, 3, {51,61,100}, RISING, {"panda","xiaoyu","wang"},
        .at = {TMST_TSTAGE_T2,1}, .dress = {{TMST_CAT_T3,2}, {TMST_CAT_T3,2}, {TMST_CAT_TTT,2}}}, /* Szechwan Fields */
    {"BLOOD PRICE", "EACH ATTACK BUTTON PRESS COSTS 2 HP,\nHIT OR MISS. PAYMENTS STOP AT 1 HP.", 1, {14,23,38}, PRICE, {"armorking"},
        .at = {TMST_TSTAGE_T1,2}, .dress = {{TMST_CAT_TTT,1}}}, /* Acropolis */
    {"GUARDIAN ANGEL", "ANGEL HEALS 20 HP EACH TIME\nSHE HITS YOU. BEAT HER.", 1, {13,24,38}, GUARDIAN, {"angel"},
        .at = {TMST_TSTAGE_T2,22}, .dress = {{TMST_CAT_TTT,1}}}, /* Mirror Darkness */
    {"OGRE'S HUNT", "MICHELLE, BAEK, KING, JUN\n" HARDER, 4, {68,84,128}, RISING, {"michelle","baek","king","jun"},
        .at = {TMST_TSTAGE_T1,4}, .dress = {{TMST_CAT_TTT,3}, {TMST_CAT_TTT,2}, {TMST_CAT_LEGACY,2}, {TMST_CAT_TTT,2}}}, /* Monument Valley */
    {"NIGHTMARE", "EVERY 3 SECONDS, DARKNESS FALLS FOR 3.\nDEVIL STILL SEES YOU.", 1, {9,18,33}, NIGHTMARE, {"devil"},
        .at = {TMST_TSTAGE_TTT,14}, .dress = {{TMST_CAT_TTT,2}}}, /* Unknown */
    {"FULL POWER", "LAND 3 HITS OF 20 DAMAGE OR MORE,\nTHEN BEAT DEVIL.", 1, {12,22,36}, HEAVY, {"devil"},
        .at = {TMST_TSTAGE_T2,22}, .dress = {{TMST_CAT_TTT,1}}}, /* Mirror Darkness */
    {"ANCIENT AWAKENING", "MOKUJIN, OGRE\n" HARDER, 2, {34,42,68}, RISING, {"mokujin","ogre"},
        .at = {TMST_TSTAGE_T1,8}, .dress = {{TMST_CAT_T3,1}, {TMST_CAT_T3,1}}}, /* Angkor Wat */
    {"WAR MACHINE", "GUN JACK'S ENGINE BURNS. STANDING\nCLOSE TO HIM COSTS 10 HP A SECOND.", 1, {10,19,34}, FURNACE, {"gunjack"},
        .at = {TMST_TSTAGE_TTT,13}, .dress = {{TMST_CAT_TTT,2}}}, /* Eddy-A */
    {"PERFECT OPENING", "THE OPENING LASTS 5 SECONDS, THEN CLOSES\nFOR 5. HIT OGRE ONLY WHILE IT IS OPEN.", 1, {14,25,40}, OPENINGS, {"ogre"},
        .at = {TMST_TSTAGE_T3,6}, .dress = {{TMST_CAT_T3,1}}}, /* Ogre */
    {"SECRET ROSTER", "GON, DOCTOR B., TIGER\n" HARDER, 3, {51,61,100}, RISING, {"gon","drb","tiger"},
        .at = {TMST_TSTAGE_T3,13}, .dress = {{TMST_CAT_T3,1}, {TMST_CAT_T3,1}, {TMST_CAT_T3,3}}}, /* Gon */
    {"THE IMMORTAL", "THE FIRST KO DOES NOT COUNT.\nTRUE OGRE RISES WITH FULL HP.", 1, {16,25,40}, IMMORTAL, {"trueogre"},
        .at = {TMST_TSTAGE_T3,6}, .dress = {{TMST_CAT_TTT,1}}}, /* Ogre */
    {"NO MERCY", "BRING TRUE OGRE BELOW 20 PERCENT HP,\nSPARE HIM FOR 10 SECONDS, THEN KO HIM.", 1, {20,29,40}, SPARE, {"trueogre"},
        .at = {TMST_TSTAGE_T3,6}, .dress = {{TMST_CAT_T3,1}}}, /* Ogre */
    {"SUB BOSSES", "P. JACK, WANG, BRUCE, ARMOR KING, LEE\n" HARDER, 5, {85,103,160}, RISING, {"pjack","wang","bruce","armorking","lee"},
        .at = {TMST_TSTAGE_T2,13}, .dress = {{TMST_CAT_LEGACY,1}, {TMST_CAT_LEGACY,1}, {TMST_CAT_TTT,1}, {TMST_CAT_LEGACY,1}, {TMST_CAT_TTT,3}}}, /* Launch Pad */
    {"POWER OUTAGE", "ATTACKS DISABLED FOR THE LAST 3\nSECONDS OF EACH 6 SECOND CYCLE.", 1, {16,25,40}, OUTAGE, {"law"},
        .at = {TMST_TSTAGE_T3,5}, .dress = {{TMST_CAT_TTT,1}}}, /* Lei */
    {"FINAL CONTRACT", "LAND 4 HITS IN A ROW, STAY UNHURT FOR 8\nSECONDS, THEN KO UNKNOWN IN 15 SECONDS.", 1, {18,28,42}, CONTRACT, {"unknown"},
        .at = {TMST_TSTAGE_TTT,14}, .dress = {{TMST_CAT_TTT,1}}}, /* Unknown */
    {"BOSS RUSH", "HEIHACHI, DEVIL, OGRE, TRUE OGRE, UNKNOWN\n" HARDER, 5, {85,103,160}, RISING, {"heihachi","devil","ogre","trueogre","unknown"},
        .at = {TMST_TSTAGE_BONUS,2}, .dress = {{TMST_CAT_LEGACY,3}, {TMST_CAT_TTT,1}, {TMST_CAT_TTT,1}, {TMST_CAT_TTT,2}, {TMST_CAT_TTT,2}}}, /* Colosseum Ruins */
    {"FINAL CURSE", "YOU LOSE 5 HP EACH SECOND.\nEACH HIT STOPS IT FOR 2 SECONDS.", 1, {16,25,40}, CURSE, {"unknown"},
        .at = {TMST_TSTAGE_TTT,14}, .dress = {{TMST_CAT_TTT,2}}}, /* Unknown */
    /* The LEGACY DUELS (the user's list, 2026-12-28): Tekken 1's ten, Tekken 2's nine, Tekken 3's
     * nine, twelve WHAT IFs. Gold from the user's own runs of all forty (workspace/gauntlet-tools/dueltimes.py). */
#define DUEL(gold) {gold,gold+8,gold+20}
    {"MAN VS. BEAST", "TEKKEN 1\nPAUL PHOENIX VS. KUMA", 1, DUEL(10), SPEED, {"kuma"}, "paul", {TMST_CAT_T3,1},
        .at = {TMST_TSTAGE_T1,3}, .dress = {{TMST_CAT_T3,1}}}, /* Stadium */
    {"THE NOBLE THIEF", "TEKKEN 1\nYOSHIMITSU VS. GANRYU", 1, DUEL(9), SPEED, {"ganryu"}, "yoshimitsu", {TMST_CAT_T3,2},
        .at = {TMST_TSTAGE_T1,1}, .dress = {{TMST_CAT_LEGACY,1}}}, /* Kyoto */
    {"THE SACRED PENDANT", "TEKKEN 1\nMICHELLE CHANG VS. KUNIMITSU", 1, DUEL(12), SPEED, {"kunimitsu"}, "michelle", {TMST_CAT_TTT,1},
        .at = {TMST_TSTAGE_T1,0}, .dress = {{TMST_CAT_TTT,3}}}, /* Windermere */
    {"CLASH OF MASTERS", "TEKKEN 1\nFOREST LAW VS. WANG JINREI", 1, DUEL(11), SPEED, {"wang"}, "law", {TMST_CAT_LEGACY,2},
        .at = {TMST_TSTAGE_T1,9}, .dress = {{TMST_CAT_LEGACY,1}}}, /* Szechwan */
    {"SIBLING RIVALRY", "TEKKEN 1\nNINA WILLIAMS VS. ANNA WILLIAMS", 1, DUEL(13), SPEED, {"anna"}, "nina", {TMST_CAT_LEGACY,1},
        .at = {TMST_TSTAGE_T1,7}, .dress = {{TMST_CAT_LEGACY,1}}}, /* Venezia */
    {"MACHINES OF WAR", "TEKKEN 1\nJACK-2 VS. P. JACK", 1, DUEL(15), SPEED, {"pjack"}, "jack2", {TMST_CAT_LEGACY,1},
        .at = {TMST_TSTAGE_T1,5}, .dress = {{TMST_CAT_TTT,1}}}, /* King George Island */
    {"PRIDE OF THE JAGUAR", "TEKKEN 1\nKING VS. ARMOR KING", 1, DUEL(11), SPEED, {"armorking"}, "king", {TMST_CAT_LEGACY,1},
        .at = {TMST_TSTAGE_T1,4}, .dress = {{TMST_CAT_TTT,2}}}, /* Monument Valley */
    {"HALF BROTHERS", "TEKKEN 1\nKAZUYA MISHIMA VS. LEE CHAOLAN", 1, DUEL(11), SPEED, {"lee"}, "kazuya", {TMST_CAT_LEGACY,1},
        .at = {TMST_TSTAGE_T1,10}, .dress = {{TMST_CAT_TTT,1}}}, /* Chicago */
    {"UNFINISHED BUSINESS", "TEKKEN 1\nKAZUYA MISHIMA VS. PAUL PHOENIX", 1, DUEL(12), SPEED, {"paul"}, "kazuya", {TMST_CAT_TTT,1},
        .at = {TMST_TSTAGE_T1,3}, .dress = {{TMST_CAT_T3,1}}}, /* Stadium */
    {"THE FALL OF A TYRANT", "TEKKEN 1\nKAZUYA MISHIMA VS. HEIHACHI MISHIMA", 1, DUEL(10), SPEED, {"heihachi"}, "kazuya", {TMST_CAT_TTT,1},
        .at = {TMST_TSTAGE_T2,6}, .dress = {{TMST_CAT_LEGACY,3}}}, /* Pagoda Temple */
    {"REVENGE OF THE DRAGON", "TEKKEN 2\nFOREST LAW VS. BAEK DOO SAN", 1, DUEL(11), SPEED, {"baek"}, "law", {TMST_CAT_TTT,2},
        .at = {TMST_TSTAGE_T2,20}, .dress = {{TMST_CAT_TTT,1}}}, /* Korean Temple */
    {"UNREQUITED LOVE", "TEKKEN 2\nMICHELLE CHANG VS. GANRYU", 1, DUEL(15), SPEED, {"ganryu"}, "michelle", {TMST_CAT_TTT,2},
        .at = {TMST_TSTAGE_T2,15}, .dress = {{TMST_CAT_TTT,3}}}, /* Kyoto at Sunset */
    {"THE CURSED BLADE", "TEKKEN 2\nYOSHIMITSU VS. KUNIMITSU", 1, DUEL(13), SPEED, {"kunimitsu"}, "yoshimitsu", {TMST_CAT_LEGACY,1},
        .at = {TMST_TSTAGE_T2,7}, .dress = {{TMST_CAT_TTT,1}}}, /* Serene Forest */
    {"LAW AND DISORDER", "TEKKEN 2\nLEI WULONG VS. BRUCE IRVIN", 1, DUEL(13), SPEED, {"bruce"}, "lei", {TMST_CAT_T3,2},
        .at = {TMST_TSTAGE_T2,5}, .dress = {{TMST_CAT_TTT,1}}}, /* Hong Kong Rooftop */
    {"A TEST OF PURITY", "TEKKEN 2\nJUN KAZAMA VS. WANG JINREI", 1, DUEL(10), SPEED, {"wang"}, "jun", {TMST_CAT_TTT,3},
        .at = {TMST_TSTAGE_T2,2}, .dress = {{TMST_CAT_TTT,2}}}, /* Morning Fields */
    {"THE DISGRACED SON", "TEKKEN 2\nHEIHACHI MISHIMA VS. LEE CHAOLAN", 1, DUEL(10), SPEED, {"lee"}, "heihachi", {TMST_CAT_LEGACY,3},
        .at = {TMST_TSTAGE_T2,13}, .dress = {{TMST_CAT_TTT,2}}}, /* Launch Pad */
    {"ONE STEP FROM GLORY", "TEKKEN 2\nPAUL PHOENIX VS. HEIHACHI MISHIMA", 1, DUEL(13), SPEED, {"heihachi"}, "paul", {TMST_CAT_TTT,2},
        .at = {TMST_TSTAGE_T2,15}, .dress = {{TMST_CAT_LEGACY,1}}}, /* Kyoto at Sunset */
    {"LIGHT IN THE DARKNESS", "TEKKEN 2\nJUN KAZAMA VS. KAZUYA MISHIMA", 1, DUEL(10), SPEED, {"kazuya"}, "jun", {TMST_CAT_TTT,2},
        .at = {TMST_TSTAGE_T2,21}, .dress = {{TMST_CAT_TTT,2}}}, /* Eternal Darkness */
    {"FACE THE DEVIL", "TEKKEN 2\nHEIHACHI MISHIMA VS. DEVIL", 1, DUEL(11), SPEED, {"devil"}, "heihachi", {TMST_CAT_LEGACY,3},
        .at = {TMST_TSTAGE_T2,22}, .dress = {{TMST_CAT_TTT,1}}}, /* Mirror Darkness */
    {"DEATH OF A LEGEND", "TEKKEN 3\nOGRE VS. KING", 1, DUEL(10), SPEED, {"king"}, "ogre", {TMST_CAT_T3,1},
        .at = {TMST_TSTAGE_T2,4}, .dress = {{TMST_CAT_LEGACY,1}}}, /* Church Sanctuary */
    {"GUARDIAN OF YAKUSHIMA", "TEKKEN 3\nJUN KAZAMA VS. OGRE", 1, DUEL(8), SPEED, {"ogre"}, "jun", {TMST_CAT_TTT,2},
        .at = {TMST_TSTAGE_T2,7}, .dress = {{TMST_CAT_T3,1}}}, /* Serene Forest */
    {"SECRETS OF THE PENDANT", "TEKKEN 3\nOGRE VS. MICHELLE CHANG", 1, DUEL(8), SPEED, {"michelle"}, "ogre", {TMST_CAT_T3,1},
        .at = {TMST_TSTAGE_T2,12}, .dress = {{TMST_CAT_TTT,3}}}, /* Nowhere Desert */
    {"THE FALLEN MASTER", "TEKKEN 3\nOGRE VS. BAEK DOO SAN", 1, DUEL(14), SPEED, {"baek"}, "ogre", {TMST_CAT_T3,1},
        .at = {TMST_TSTAGE_TTT,4}, .dress = {{TMST_CAT_TTT,2}}}, /* Hwoarang */
    {"SURPASSING THE MASTER", "TEKKEN 3\nJIN KAZAMA VS. HEIHACHI MISHIMA", 1, DUEL(9), SPEED, {"heihachi"}, "jin", {TMST_CAT_T3,1},
        .at = {TMST_TSTAGE_T3,8}, .dress = {{TMST_CAT_TTT,1}}}, /* Jin */
    {"THE PEOPLE'S CHAMPION", "TEKKEN 3\nPAUL PHOENIX VS. OGRE", 1, DUEL(11), SPEED, {"ogre"}, "paul", {TMST_CAT_TTT,1},
        .at = {TMST_TSTAGE_BONUS,2}, .dress = {{TMST_CAT_T3,1}}}, /* Colosseum Ruins */
    {"THE FINAL EVOLUTION", "TEKKEN 3\nOGRE VS. HEIHACHI MISHIMA", 1, DUEL(13), SPEED, {"heihachi"}, "ogre", {TMST_CAT_T3,1},
        .at = {TMST_TSTAGE_T3,6}, .dress = {{TMST_CAT_T3,2}}}, /* Ogre */
    {"VENGEANCE FULFILLED", "TEKKEN 3\nJIN KAZAMA VS. TRUE OGRE", 1, DUEL(10), SPEED, {"trueogre"}, "jin", {TMST_CAT_T3,1},
        .at = {TMST_TSTAGE_TTT,6}, .dress = {{TMST_CAT_T3,1}}}, /* Ogre */
    {"THE DEVIL AWAKENS", "TEKKEN 3\nDEVIL JIN VS. HEIHACHI MISHIMA", 1, DUEL(10), SPEED, {"heihachi"}, "deviljin", {TMST_CAT_TTT,1},
        .at = {TMST_TSTAGE_TTT,12}, .dress = {{TMST_CAT_T3,1}}}, /* Heihachi */
    {"FATHER AND SON", "WHAT IF\nKAZUYA MISHIMA VS. JIN KAZAMA", 1, DUEL(12), SPEED, {"jin"}, "kazuya", {TMST_CAT_TTT,2},
        .at = {TMST_TSTAGE_T2,22}, .dress = {{TMST_CAT_T3,2}}}, /* Mirror Darkness */
    {"LIKE MOTHER, LIKE DAUGHTER", "WHAT IF\nMICHELLE CHANG VS. JULIA CHANG", 1, DUEL(14), SPEED, {"julia"}, "michelle", {TMST_CAT_TTT,1},
        .at = {TMST_TSTAGE_T2,19}, .dress = {{TMST_CAT_T3,1}}}, /* Arizona Desert */
    {"A MOTHER'S TEST", "WHAT IF\nJUN KAZAMA VS. JIN KAZAMA", 1, DUEL(10), SPEED, {"jin"}, "jun", {TMST_CAT_TTT,3},
        .at = {TMST_TSTAGE_TTT,8}, .dress = {{TMST_CAT_TTT,1}}}, /* Jin */
    {"DEAD MAN WALKING", "WHAT IF\nLEI WULONG VS. BRYAN FURY", 1, DUEL(13), SPEED, {"bryan"}, "lei", {TMST_CAT_TTT,1},
        .at = {TMST_TSTAGE_TTT,5}, .dress = {{TMST_CAT_T3,2}}}, /* Lei */
    {"OBSOLETE MODEL", "WHAT IF\nJACK-2 VS. GUN JACK", 1, DUEL(10), SPEED, {"gunjack"}, "jack2", {TMST_CAT_TTT,1},
        .at = {TMST_TSTAGE_TTT,9}, .dress = {{TMST_CAT_T3,1}}}, /* Nina */
    {"WOOD AND STEEL", "WHAT IF\nMOKUJIN VS. TETSUJIN", 1, DUEL(13), SPEED, {"tetsujin"}, "mokujin", {TMST_CAT_T3,1},
        .at = {TMST_TSTAGE_TTT,2}, .dress = {{TMST_CAT_TTT,1}}}, /* Yoshimitsu */
    {"PREHISTORIC SHOWDOWN", "WHAT IF\nGON VS. ALEX", 1, DUEL(15), SPEED, {"alex"}, "gon", {TMST_CAT_T3,1},
        .at = {TMST_TSTAGE_T2,14}, .dress = {{TMST_CAT_TTT,1}}}, /* Hills */
    {"THEME PARK DREAMS", "WHAT IF\nLING XIAOYU VS. HEIHACHI MISHIMA", 1, DUEL(13), SPEED, {"heihachi"}, "xiaoyu", {TMST_CAT_T3,1},
        .at = {TMST_TSTAGE_TTT,3}, .dress = {{TMST_CAT_T3,2}}}, /* Xiaoyu */
    {"FAILED EXPERIMENT", "WHAT IF\nROGER VS. DOCTOR B.", 1, DUEL(17), SPEED, {"drb"}, "roger", {TMST_CAT_TTT,1},
        .at = {TMST_TSTAGE_T3,14}, .dress = {{TMST_CAT_T3,1}}}, /* Doctor B. */
    {"A RIVALRY IS BORN", "WHAT IF\nJIN KAZAMA VS. HWOARANG", 1, DUEL(13), SPEED, {"hwoarang"}, "jin", {TMST_CAT_TTT,2},
        .at = {TMST_TSTAGE_TTT,8}, .dress = {{TMST_CAT_TTT,1}}}, /* Jin */
    {"A SON'S REVENGE", "WHAT IF\nEDDY GORDO VS. KAZUYA MISHIMA", 1, DUEL(9), SPEED, {"kazuya"}, "eddy", {TMST_CAT_TTT,2},
        .at = {TMST_TSTAGE_T2,21}, .dress = {{TMST_CAT_TTT,2}}}, /* Eternal Darkness */
    {"INNER DEMON", "WHAT IF\nJUN KAZAMA VS. UNKNOWN", 1, DUEL(11), SPEED, {"unknown"}, "jun", {TMST_CAT_TTT,2},
        .at = {TMST_TSTAGE_TTT,14}, .dress = {{TMST_CAT_TTT,1}}}, /* Unknown */
};
static const char *const modes[] = {"MISSIONS", "GAUNTLETS", "MODIFIERS", "LEGACY DUELS", "RESULTS"};
/* The home page's rows: the categories keep their numbers (the save's IDs), only their places differ. */
static const int order[] = {0, 2, 1, CANON, MODES};
static int place(int category) {
    int i = 0;
    while (order[i] != category) i++;
    return i;
}
static const char *const medals[] = {"GOLD", "SILVER", "BRONZE", "NO MEDAL"};
typedef struct {
    int task, attempts, wins, best;
    char key[64], name[64];
} Record;
static Record records[MAX_RECORDS];
enum { HISTORY_LIMIT = 256, VISIBLE_ROWS = 5 };
enum Outcome { LOST, MISSED, CLEARED };
typedef struct {
    int record, frames, fights, outcome;
} Run;
static Run runs[HISTORY_LIMIT]; /* Newest first. Aggregate records never expire. */
static int count, run_count, bests, cursor, first;
static int prizes;      /* RESULTS on its third page, REWARDS (bests: on the second) */
/* The BONUS stages, each opened by so many points: a challenge gives those of its best medal, whoever won it. */
static const int medal_points[] = {3,2,1,0};        /* as tier(): gold, silver, bronze, none */
static const struct { const char *name; int stage, points; } rewards[] = {
    {"MARSHALL'S DOJO", 1, 40}, {"MOUNTAIN TRAINING GROUNDS", 3, 80}, {"COLOSSEUM RUINS", 2, 120}, {"TAKKLE TOWN'S", 0, 160}
};
enum { REWARDS = sizeof rewards/sizeof *rewards };
static unsigned opened; /* a bit a stage's number; the save keeps it, so a medal's time made harder later closes none */
static int (*stage_ready)(int, int);
void challenge_stages(int (*ready)(int kind, int stage)) { stage_ready = ready; }
int challenge_stage_open(int stage) { return opened >> stage & 1; }
static int find_record(int task, const char *key) {
    for (int i = 0; i < count; i++)
        if (records[i].task == task && !strcmp(records[i].key,key)) return i;
    return count;
}
enum View { HOME, LIST, SIDES, RECORDS };
static int side;
int challenge_side(void) { return side; }
static enum View view;
static int mode, selection, elapsed, clears, last, saved, applied, displayed;
static int passed, objective_failed;
static uint32_t remaining, maximum, previous_hp, enemy_hp, enemy_max;
enum { FUSE = 10*FPS };          /* TIME BOMB: from its start or the last pass */
static int bomb_on_foe, streak_hits, foe_streak, restored, first_dealt;
/* The later MISSIONS' own counts, all cleared as a fight begins. */
enum { HIT_LOG = 32 };
static struct {
    struct { int at; uint32_t damage; } log[HIT_LOG];   /* the last hits landed, a ring */
    int hits, done, broken;
    int since;                                          /* the frame a wait began, 0 none */
    int stage, attacks, heavy, still;
    unsigned buttons;                                   /* LP RP LK RK, bits 0..3 */
    uint32_t last;                                      /* the last hit's damage */
    int combo, foe_combo;                               /* the hits of the combo going on, the rival's */
    uint32_t owed;                                      /* its damage, his again if it ends short */
    /* NO REPEATS: the move played and the press it came from; the press that landed last. */
    uint32_t move, frame;
    int press, landed_press;
    int stolen;                                         /* BUTTON THIEF: the buttons he holds, 3 at most */
    int heat;                                           /* WAR MACHINE: the frames spent by the engine */
    int paid;                                           /* BLOOD PRICE: the presses paid for */
    unsigned button, landed_button;
} m;
/* The player's pad: the attack buttons pressed last (together: within three
 * frames), anything held now or since the last frame judged. */
static struct { uint16_t before; int held, moved, at, presses; unsigned attack; } pad;
/* TIME BOMB: the frame of the rival's hit his string goes on from; 0 none. */
static int chain_at;
static int reps; /* EXCELLENT WORKOUT: hits landed since the last one taken, kept from the sixth on. */
static int knock_left; /* KNOCKOUT: frames left to finish a rival under a quarter of his life. */
static int dealt, taken, last_damage, last_hurt, first_hit, half_at, opening_hp;
static int (*resolve_fighter)(const char *);
void challenge_roster(int (*lookup)(const char *)) { resolve_fighter = lookup; }
const char *challenge_player(void) { return tasks[selection].player; }
int challenge_wear(int *cat, int *number) {
    *cat = tasks[selection].wear.cat;
    *number = tasks[selection].wear.number;
    return *number > 0;
}
int challenge_stage(int *stage) {
    *stage = tasks[selection].at.kind ? tasks[selection].at.number : -1;
    return tasks[selection].at.kind;
}
int challenge_dress(int *cat, int *number) {
    const Task *task = tasks+selection;
    int fight = clears < task->fights ? clears : task->fights-1;
    *cat = task->dress[fight].cat;
    *number = task->dress[fight].number;
    return *number > 0;
}
/* The CPU's level in a Gauntlet's fight (1..9): the same through a tier's, up
 * by two a fight to the hardest where that is the rule. A LEGACY DUEL's: one step of the
 * tournament's over the first round's (the user's request, 2026-12-28). 0: a single fight's, the first round's. */
static int hard(const Task *task) { return task->rule == DOUBLE_HP || task->rule == BOMB || task->rule == CURSE; }
int challenge_level(void) {
    const Task *task = tasks+selection;
    if (hard(task)) return 9;
    int left = task->fights-1-clears;
    if (task->player) return 3;
    if (task->fights == 1) return 0;
    return task->rule == RISING ? 9-2*(left > 0 ? left : 0) : 3;
}
/* The CPU's difficulty for the fight, as GAME OPTION counts it (2 HARD); -1 the player's own. */
/* HARD; FINAL CURSE one step under it (the user's choice). */
int challenge_difficulty(void) { return !hard(tasks+selection) ? -1 : tasks[selection].rule == CURSE ? 1 : 2; }
/* Availability comes from the live roster, never a flag in the save. */
static const char *missing_for(int id) {
    const Task *task = tasks+id;
    const char *player = task->player;
    if (player && resolve_fighter && resolve_fighter(player) < 0) return player;
    for (int i = 0; resolve_fighter && i < task->fights; i++)
        if (task->foes[i] && resolve_fighter(task->foes[i]) < 0) return task->foes[i];
    return NULL;
}
static const char *missing_fighter(void) { return missing_for(selection); }
int challenge_opponent(int drawn) {
    if (clears >= tasks[selection].fights) return drawn;
    const char *key = tasks[selection].foes[clears];
    return key && resolve_fighter ? resolve_fighter(key) : drawn;
}
static ArtImage logo;
static uint32_t medals_px[3][LARGE*LARGE];
static char path[4250];
static uint32_t icons[STRIP * SIDE], pixels[STRIP * (SIDE+LINE)];
static int loaded, medals_tried, logo_tried;

static int tier(int task, int frames) {
    for (int i = 0; i < 3; i++)
        if (frames <= tasks[task].seconds[i] * FPS) return i;
    return 3;
}
static int points(void) {
    unsigned char best[TASKS] = {0};
    int n = 0;
    for (int i = 0; i < count; i++) {
        int t = records[i].task, p = records[i].wins ? medal_points[tier(t,records[i].best)] : 0;
        if (p > best[t]) n += p-best[t], best[t] = (unsigned char)p;
    }
    return n;
}
/* Opens what the points are enough for. 1: something new. */
static int open_rewards(void) {
    unsigned was = opened;
    int n = points();
    for (int i = 0; i < REWARDS; i++) if (n >= rewards[i].points) opened |= 1u << rewards[i].stage;
    return opened != was;
}
static void decode_medals(void) {
    char file[4200];
    tmst_files_addon(file, sizeof file, "data/challenge/medals.png");
    uint32_t *src;
    int w, h;
    if (!tmst_png_read(file, &src, &w, &h)) return;
    for (int y = 0; y < SIDE; y++) for (int x = 0; x < STRIP; x++) {
        unsigned sum[3] = {0}, n = 0;
        for (int j = 0; j < 8; j++) for (int i = 0; i < 8; i++) {
            uint32_t c = src[(8*y+j)*h/(8*SIDE)*w + (8*x+i)*w/(8*STRIP)];
            if (c >> 24 < 128) continue;
            for (int b = 0; b < 3; b++) sum[b] += c >> (8*b) & 255;
            n++;
        }
        if (n >= 32) icons[y*STRIP+x] = 0xff000000u | sum[0]/n | (sum[1]/n << 8) | (sum[2]/n << 16);
    }
    for (int m = 0; m < 3; m++)
        for (int y = 0; y < LARGE; y++) for (int x = 0; x < LARGE; x++)
            medals_px[m][y*LARGE+x] = src[y*h/LARGE*w+(m*LARGE+x)*w/(3*LARGE)];
    free(src);
    loaded = 1;
}

/* Optional precomputed ARGB for the two shipped PNGs. The byte count
 * detects replacements of a different size. Missing or truncated packs
 * fall back to PNG. Rebuild with tests/bench_challenge.py --pack. */
enum { LOGO_SIDE = 277 };
static int read_pack(const char *pack, const char *source, void *a, size_t na, void *b, size_t nb) {
    char file[4300];
    struct stat st;
    tmst_files_addon(file,sizeof file,source);
    if (stat(file,&st)) return 0;
    tmst_files_addon(file,sizeof file,pack);
    FILE *f = fopen(file,"rb");
    if (!f) return 0;
    uint32_t header[2];
    int ok = fread(header,1,sizeof header,f) == sizeof header && header[0] == 0x31434854u &&
             header[1] == (uint32_t)st.st_size && fread(a,1,na,f) == na &&
             (!nb || fread(b,1,nb,f) == nb) && fgetc(f) == EOF;
    fclose(f);
    return ok;
}
static void load_icons(void) {
    if (medals_tried) return;
    medals_tried = 1;
    loaded = read_pack("data/challenge/medals.t3c","data/challenge/medals.png",
                       icons,sizeof icons,medals_px,sizeof medals_px);
    if (!loaded) {
        memset(icons,0,sizeof icons);
        decode_medals();
    }
}
static void load_logo(void) {
    if (logo_tried) return;
    logo_tried = 1;
    size_t bytes = LOGO_SIDE*LOGO_SIDE*sizeof(uint32_t);
    uint32_t *px = malloc(bytes);
    if (px && read_pack("data/challenge/logo.t3c","data/photo/t3e_logo.png",px,bytes,NULL,0)) {
        logo = (ArtImage){px,LOGO_SIDE,LOGO_SIDE};
        return;
    }
    free(px);
    char file[4300];
    tmst_files_addon(file,sizeof file,"data/photo/t3e_logo.png");
    tmst_png_read(file,&logo.px,&logo.w,&logo.h);
}
static char retired[32768];     /* the former Canon Fights' lines of the save */
static int save(void);
void challenge_open(const char *progress_path) {
    view = HOME;
    side = mode = selection = count = run_count = bests = prizes = cursor = first = 0;
    opened = 0;
    retired[0] = 0;
    const char *slash = strrchr(progress_path, '/');
    snprintf(path, sizeof path, "%.*schallenge-v1.txt", slash ? (int)(slash-progress_path+1) : 0, progress_path);
    FILE *f = *progress_path ? fopen(path, "rb") : NULL;
    if (!*progress_path) path[0] = 0;
    if (!f) return;
    char line[256];
    while (fgets(line, sizeof line, f)) {
        int id;
        if ((sscanf(line,"run %d",&id) == 1 || sscanf(line,"%d",&id) == 1) && id >= CANON_BASE && id < CANON_BASE+RETIRED) {
            size_t used = strlen(retired);
            if (used+strlen(line) < sizeof retired) strcpy(retired+used,line);
            continue;
        }
        /* Legacy files contain only aggregate rows. Run entries follow them,
           keyed by task and fighter so a malformed row cannot shift the IDs. */
        if (!strncmp(line,"run ",4)) {
            int task;
            char key[64];
            Run run;
            if (run_count < HISTORY_LIMIT &&
                sscanf(line,"run %d %63s %d %d %d",&task,key,&run.frames,&run.fights,&run.outcome) == 5 &&
                (task = from_disk(task)) >= 0 && run.frames >= 0 && run.fights >= 0 &&
                run.fights <= tasks[task].fights && run.outcome >= LOST && run.outcome <= CLEARED) {
                run.record = find_record(task,key);
                if (run.record < count) runs[run_count++] = run;
            }
            continue;
        }
        unsigned mask;
        if (sscanf(line,"open %u",&mask) == 1) { opened |= mask & 15u; continue; }
        if (count == MAX_RECORDS) continue;
        Record r = {0};
        if (sscanf(line, "%d %63s %d %d %d %63[^\r\n]", &r.task, r.key, &r.attempts, &r.wins, &r.best, r.name) == 6 &&
            (r.task = from_disk(r.task)) >= 0 && r.attempts > 0 && r.attempts < 100000000 &&
            r.wins >= 0 && r.wins <= r.attempts && r.best >= 0 && (!r.wins || r.best)) records[count++] = r;
    }
    fclose(f);
    if (open_rewards()) save();
}
static int save(void) {
    if (!*path) return 0;
    char tmp[4260];
    snprintf(tmp, sizeof tmp, "%s.tmp", path);
    FILE *f = fopen(tmp, "wb");
    if (!f) return 0;
    for (int i = 0; i < count; i++) {
        Record *r = records+i;
        fprintf(f, "%d %s %d %d %d %s\n", disk_id(r->task), r->key, r->attempts, r->wins, r->best, r->name);
    }
    for (int i = 0; i < run_count; i++) {
        const Run *run = runs+i;
        const Record *r = records+run->record;
        fprintf(f,"run %d %s %d %d %d\n",disk_id(r->task),r->key,run->frames,run->fights,run->outcome);
    }
    fputs(retired,f);
    if (opened) fprintf(f,"open %u\n",opened);
    int failed = ferror(f);
    if (fclose(f) || failed) return 0;
#ifdef _WIN32
    return MoveFileExA(tmp, path, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) != 0;
#else
    return rename(tmp, path) == 0;
#endif
}
/* The next task of the category that can start here, -1 none. */
static int next_task(void) {
    int category = task_mode(selection);
    for (int row = task_row(selection)+1; row < mode_size(category); row++)
        if (!missing_for(task_id(category,row))) return task_id(category,row);
    return -1;
}
static int after = CHALLENGE_MENU; /* The highlighted choice of the result. */
int challenge_result_input(int direction, int confirm, int back) {
    if (back) return CHALLENGE_MENU;
    if (confirm) return after;
    int to = after+direction;
    if (to == CHALLENGE_NEXT && next_task() < 0) to += direction;
    if (to >= CHALLENGE_RETRY && to <= CHALLENGE_MENU) after = to;
    return CHALLENGE_WAIT;
}
/* Selects the next task. 1: a fixed duel, its side is chosen first. */
int challenge_next(void) {
    int next = next_task();
    if (next >= 0) selection = next;
    mode = task_mode(selection);
    side = 0;
    view = mode == CANON ? SIDES : LIST;
    return mode == CANON;
}
void challenge_home(void) {
    view = HOME;
    mode = task_mode(selection);
    side = 0;
}
static int list_bests(void);
void challenge_scroll(int delta) {
    int total = prizes ? 0 : bests ? list_bests() : run_count;
    if (!total) return;
    cursor += delta;
    if (cursor < 0) cursor = 0;
    if (cursor >= total) cursor = total-1;
    if (cursor < first) first = cursor;
    if (cursor >= first+VISIBLE_ROWS) first = cursor-VISIBLE_ROWS+1;
}
int challenge_menu(int direction, int confirm, int back) {
    if (view == SIDES) {
        if (back) { side = 0; view = LIST; return 0; }
        if (direction) side = direction > 0;
        return confirm && !missing_fighter();
    }
    if (view == HOME && (direction == 5 || direction == -5)) direction /= 5;
    if (back) {
        if (view == HOME) return -1;
        view = HOME;
    } else if (view == HOME) {
        mode = order[(place(mode) + direction + MODES+1) % (MODES+1)];
        if (confirm) {
            if (mode == MODES) { view = RECORDS; bests = !run_count; prizes = first = cursor = 0; }
            else {
                if (task_mode(selection) != mode) selection = task_id(mode,0);
                view = LIST;
            }
        }
    } else if (view == LIST) {
        selection = task_id(mode,(task_row(selection)+direction+mode_size(mode))%mode_size(mode));
        if (confirm && !missing_fighter()) {
            if (!challenge_player()) return 1;
            side = 0;
            view = SIDES;
        }
    } else if (confirm) {              /* RECENT RUNS (none: left out), PERSONAL BESTS, REWARDS */
        int runs_next = prizes && run_count;
        prizes = bests && !prizes;
        bests = !runs_next;
        first = cursor = 0;
    } else challenge_scroll(direction);
    return 0;
}
const char *challenge_title(void) { return tasks[selection].title; }
void challenge_start(void) {
    load_icons();
    elapsed = clears = applied = passed = objective_failed = 0;
    remaining = maximum = 0;
    displayed = last = -1;
}
static void start_health(uint32_t actor, unsigned points) {
    psx_mod_write_word(actor+HP, (points ? points : 1) << 16);
}
/* Rules only change whole HP. Native damage handles the KO, so periodic
 * effects cannot revive a fighter or force the game into a fractional KO. */
static void adjust_hp(uint32_t actor, int delta) {
    int hp = (int)(psx_mod_read_word(actor+HP)>>16);
    int cap = (int)(psx_mod_read_word(actor+MAX_HP)>>16);
    if (!hp || !cap) return;
    hp += delta;
    start_health(actor, hp < 1 ? 1 : hp > cap ? cap : hp);
}
static void begin_fight(enum Rule rule) {
    unsigned full = psx_mod_read_word(P1+MAX_HP) >> 16;
    enemy_max = psx_mod_read_word(P1+STRIDE+MAX_HP);
    if (!full || !enemy_max) return;
    if (rule == GLASS) {
        start_health(P1, full/10);
        start_health(P1+STRIDE, (enemy_max >> 16)/10);
    } else if (rule == SURVIVE || rule == LEECH) start_health(P1, 1);
    else if (rule == RISK) start_health(P1, full/2);
    else if (rule == SHRINK) start_health(P1, full*(clears < 4 ? 4-clears : 1)/4);
    else if (rule == RELAY && clears && maximum) {
        /* What the game's own Team Battle gives the winner back (0x80051850,
         * its table at 0x800225AC), of 256: the less is left, the more. */
        static const unsigned char back[8] = {64,51,41,32,23,16,16,16};
        unsigned eighth = (unsigned)((uint64_t)remaining*8/maximum);
        unsigned hp = (unsigned)((uint64_t)full*remaining/maximum) + full*back[eighth < 8 ? eighth : 7]/256;
        start_health(P1,hp > full ? full : hp);
    }
    maximum = full << 16;
    previous_hp = remaining = psx_mod_read_word(P1+HP);
    enemy_hp = psx_mod_read_word(P1+STRIDE+HP);
    dealt = taken = first_hit = half_at = opening_hp = 0;
    chain_at = 0;
    bomb_on_foe = streak_hits = foe_streak = restored = first_dealt = knock_left = reps = 0;
    memset(&m,0,sizeof m);
    memset(&pad,0,sizeof pad);
    pad.before = 0xffff;
    last_hurt = -1;
    last_damage = elapsed;
    applied = 1;
}
/* The hits landed in the last frames, and the life they took. */
static int landed(int frames, uint32_t *damage) {
    int n = 0;
    uint32_t sum = 0;
    for (int i = m.hits-1; i >= 0 && n < HIT_LOG && elapsed-m.log[i%HIT_LOG].at < frames; i--, n++) sum += m.log[i%HIT_LOG].damage;
    if (damage) *damage = sum;
    return n;
}
/* NO REPEATS: the press behind the player's move is the last one before the
 * move began (its record another, or its frames from the start again); one
 * pressed during it is the next move's. */
static void follow_move(void) {
    uint32_t move = psx_mod_read_word(P1+MOVE), frame = psx_mod_read_word(P1+MOVE_FRAME);
    if (move != m.move || frame < m.frame) { m.press = pad.presses; m.button = pad.attack; }
    m.move = move;
    m.frame = frame;
}
/* The hit landing now is a new press of the button that landed last (a move's
 * later hits are the same press). */
static int repeated(void) {
    return tasks[selection].rule == NO_REPEAT && m.landed_press && m.press != m.landed_press && m.button == m.landed_button;
}
/* A hit of the player's own, asked too of a knockout still to come. */
static void mission_hit(uint32_t damage) {
    uint32_t sum;
    m.log[m.hits%HIT_LOG].at = elapsed;
    m.log[m.hits++%HIT_LOG].damage = damage;
    m.last = damage;
    switch (tasks[selection].rule) {
    case BOMB: if (++m.combo >= 3 && !bomb_on_foe) { bomb_on_foe = 1; m.since = elapsed; } break;
    case NO_REPEAT: m.landed_press = m.press; m.landed_button = m.button; break;
    case FUR: if (reps >= 3) m.done = 1; break;
    case BURST: landed(3*FPS,&sum); if (sum >= 50u<<16) m.done = 1; break;
    case BARRAGE: if (m.hits >= 8 && elapsed <= 10*FPS) m.done = 1; break;
    case ANSWER: m.since = 0; break;
    case THIEF: if (m.stolen) m.stolen--; break;
    case NO_DOUBLE: m.attacks = 0; break;
    case HEAVY: if (damage >= 20u<<16 && ++m.heavy >= 3) m.done = 1; break;
    case ALL_BUTTONS: m.buttons |= pad.attack; if (m.buttons == 15) m.done = 1; break;
    case OPENINGS: if (elapsed/(5*FPS)%2) m.broken = 1; break;
    case COMBOS: m.owed = ++m.combo < 3 ? m.owed+damage : 0; break;
    case CONTRACT: if (!m.stage && reps >= 4) { m.stage = 1; m.since = elapsed; } break;
    default: break;
    }
}
/* A hit taken; within a second of the one before it is the same attack. */
static void mission_hurt(void) {
    int same = last_hurt >= 0 && elapsed-last_hurt <= FPS;
    m.still = 0;
    switch (tasks[selection].rule) {
    case BOMB:
        if (++m.foe_combo == 1) chain_at = elapsed;
        if (m.foe_combo >= 3 && bomb_on_foe) { bomb_on_foe = 0; m.since = elapsed; }
        break;
    case ANSWER: if (!m.since || same) m.since = elapsed; break;
    case THIEF: if (m.stolen < 3) m.stolen++; break;
    case NO_DOUBLE: if ((!m.attacks || !same) && ++m.attacks > 1) m.broken = 1; break;
    case FUR: m.done = reps = 0; break;             /* thick again, whatever was landed */
    case FOSSIL: if (!m.done) m.broken = 1; break;
    case CONTRACT: if (m.stage == 1) m.broken = 1; break;
    case GUARDIAN:
        if (psx_mod_read_word(P1+STRIDE+HP) >= enemy_max) break;
        adjust_hp(P1+STRIDE,20);
        m.since = elapsed;
        break;
    default: break;
    }
}
static void mission_frame(void) {
    int moved = pad.moved || pad.held;
    pad.moved = 0;
    switch (tasks[selection].rule) {
    case BURST: if (!m.done && dealt && elapsed-first_dealt >= 3*FPS) m.broken = 1; break;
    case BARRAGE: if (!m.done && elapsed > 10*FPS) m.broken = 1; break;
    case ANSWER: if (m.since && elapsed-m.since > 3*FPS) m.broken = 1; break;
    case FOSSIL: m.still = moved ? 0 : m.still+1; if (m.still >= 3*FPS) m.done = 1; break;
    case COMBOS:
        if (m.combo && !(psx_mod_read_word(P1+STRIDE+REELING) & 0xffff)) {
            if (m.owed) psx_mod_write_word(P1+STRIDE+HP,enemy_hp+m.owed);
            m.combo = 0;
            m.owed = 0;
        }
        break;
    case BOMB:
        if (!(psx_mod_read_word(P1+STRIDE+REELING) & 0xffff)) m.combo = 0;
        if (!(psx_mod_read_word(P1+REELING) & 0xffff)) m.foe_combo = 0;
        break;
    case SPARE: if (enemy_hp < enemy_max/5 && elapsed-last_damage >= 10*FPS) m.done = 1; break;
    case CONTRACT:
        if (m.stage == 1 && elapsed-m.since >= 8*FPS) { m.stage = 2; m.since = elapsed; }
        if (m.stage == 2 && elapsed-m.since > 15*FPS) m.broken = 1;
        break;
    default: break;
    }
}
/* TIME PENALTY: the frames left of his 30 seconds, and the game's big clock set to them. */
static int time_left(void) { return (30-3*taken)*FPS-elapsed; }
static void show_time_left(void) {
    int left = time_left();
    if (!psx_mod_read_word(ENDLESS)) psx_mod_write_word(CLOCK,left > 2 ? (uint32_t)left : 2);
}
/* NIGHTMARE: how dark the fight is now, 0..255: three seconds of light, three of
 * darkness (of them three quarters to fall and as many to lift). Never over the pause menu or a K.O. */
int challenge_darkness(void) {
    enum { LIGHT = 3*FPS, CYCLE = 6*FPS, FADE = 3*FPS/4 };
    int t = elapsed%CYCLE-LIGHT, end = CYCLE-LIGHT-t;
    if (tasks[selection].rule != NIGHTMARE || !applied || objective_failed || t <= 0) return 0;
    if (!psx_mod_read_word(LIVE) || psx_mod_read_word(PAUSED) || !remaining || !enemy_hp) return 0;
    if (end < t) t = end;
    return t >= FADE ? 255 : t*t*255/(FADE*FADE);     /* gently at first: the dark colours go soon */
}
/* WAR MACHINE: within reach of Gun Jack's engine (one step from touching him). */
static int near_engine(void) {
    enum { REACH = 1700 };
    int64_t x = (int32_t)psx_mod_read_word(P1+AT_X)-(int64_t)(int32_t)psx_mod_read_word(P1+STRIDE+AT_X);
    int64_t z = (int32_t)psx_mod_read_word(P1+AT_Z)-(int64_t)(int32_t)psx_mod_read_word(P1+STRIDE+AT_Z);
    return x*x+z*z < (int64_t)REACH*REACH;
}
/* FINAL CURSE: a hit landed holds it off for two seconds. */
static int curse_held(void) { return dealt && elapsed-last_damage < 2*FPS; }
static int meets_goal(void) {
    switch (tasks[selection].rule) {
    case REPS: return reps >= 6;
    case SURVIVE: return elapsed >= 15*FPS;
    case BURST: case BARRAGE: case FOSSIL: case HEAVY: case ALL_BUTTONS: return m.done;
    case SPARE: return m.done && !enemy_hp;
    case CONTRACT: return m.stage == 2 && !enemy_hp;
    case QUARTERS: case BOMB: return !enemy_hp;
    case LAPS: return !enemy_hp && elapsed-half_at < half_at;
    case COMBOS: return enemy_hp || m.combo >= 3;
    case FUR: return enemy_hp || m.done;
    case QUICK_KO: return !enemy_hp && elapsed-first_dealt <= 10*FPS;
    case BIG_KO: return !enemy_hp && m.last >= 20u<<16;
    case SOAK: return taken >= 5;
    case PENALTY: return time_left() >= 0;
    case GUARD: return remaining >= maximum/2;
    case SPRINT: return elapsed <= 15*FPS;
    case FIRST_HIT: return first_hit == 1;
    case LOW_FINISH: return remaining < maximum/5;
    case WINDOW_WIN: return elapsed >= 15*FPS && elapsed <= 20*FPS;
    case TEN_HITS: return dealt > 0 && dealt <= 10;
    case COUNTER_WIN: return first_hit == -1;
    case KO_ONLY: return !enemy_hp;
    case HALF_FAST: return half_at && half_at <= 8*FPS;
    case TINY_WIN: return remaining <= 5u<<16;
    case LATE_START: return dealt && opening_hp < (int)maximum/2;
    case THREE_QUARTERS: return remaining >= maximum/4*3;
    case THREE_HITS: return taken <= 3;
    case CLEAN_END: return last_hurt < 0 || elapsed-last_hurt >= 5*FPS;
    case BOSS_TEST: return remaining >= maximum/2 && elapsed <= 25*FPS;
    default: return 1;
    }
}
/* The goal can no longer be met, whatever happens in the rest of the fight. */
static int out_of_reach(void) {
    if (m.broken) return 1;
    switch (tasks[selection].rule) {
    case PERFECT: return taken > 0;
    case THREE_HITS: return taken > 3;
    case TEN_HITS: return dealt > 10;
    case FIRST_HIT: return first_hit == -1;
    case COUNTER_WIN: return first_hit == 1;
    case LATE_START: return dealt && opening_hp >= (int)maximum/2;
    case GUARD: return remaining < maximum/2;
    case THREE_QUARTERS: return remaining < maximum/4*3;
    case BOSS_TEST: return remaining < maximum/2 || elapsed > 25*FPS;
    case HALF_FAST: return !half_at && elapsed > 8*FPS;
    case QUARTERS: return enemy_hp > enemy_max/4*(4-(elapsed > 20*FPS ? 4 : (elapsed-1)/(5*FPS)));
    case LAPS: return half_at && elapsed-half_at >= half_at;
    case QUICK_KO: return dealt && elapsed-first_dealt > 10*FPS;
    case BIG_KO: return enemy_hp && enemy_hp < 20u<<16;
    case SPRINT: return elapsed > 15*FPS;
    case WINDOW_WIN: return elapsed > 20*FPS;
    case PENALTY: return !meets_goal();
    default: return 0;
    }
}
static void lose(void);
/* A knockout by the next hit would miss the goal. The game picks the rival's
 * fall inside its damage routine, so this is asked before it. */
int challenge_ko_misses(void) {
    if (!applied || !psx_mod_read_word(LIVE)) return 0;
    challenge_health();                             /* this frame's hit on the player is in */
    if (objective_failed || !enemy_hp || !remaining) return 0;
    if (tasks[selection].rule == NO_REPEAT) { follow_move(); return repeated(); }
    if (tasks[selection].rule == BOMB) return 1;
    if (tasks[selection].rule == IMMORTAL) return !restored;
    int hit = first_hit, at = first_dealt, half = half_at, life = opening_hp, row = reps;
    uint32_t foe = enemy_hp;
    static __typeof__(m) kept;
    kept = m;
    if (!first_hit) first_hit = 1;
    if (!dealt) { opening_hp = (int)remaining; first_dealt = elapsed; }
    if (!half_at) half_at = elapsed;
    if (reps < 6) reps++;
    mission_hit(enemy_hp);
    dealt++; enemy_hp = 0;
    int miss = out_of_reach() || !meets_goal() || (tasks[selection].rule == WAIT_HIT && elapsed < 12*FPS);
    first_hit = hit; first_dealt = at; half_at = half; opening_hp = life; reps = row; m = kept; dealt--; enemy_hp = foe;
    return miss;
}
/* That knockout came: the rival stays up, the player goes down. */
void challenge_ko_missed(void) {
    if (tasks[selection].rule == NO_REPEAT) {       /* that hit took nothing */
        psx_mod_write_word(P1+STRIDE+HP,enemy_hp);
        return;
    }
    if (tasks[selection].rule == BOMB) {            /* nor that one, but it counts */
        psx_mod_write_word(P1+STRIDE+HP,enemy_hp);
        mission_hit(0);
        dealt++;
        return;
    }
    if (tasks[selection].rule == IMMORTAL) {        /* the first one: he rises, whole */
        start_health(P1+STRIDE,enemy_max>>16);
        enemy_hp = psx_mod_read_word(P1+STRIDE+HP);
        restored = 1;
        if (!first_hit) first_hit = 1;
        dealt++;
        last_damage = elapsed;
        return;
    }
    if (tasks[selection].rule == FUR || tasks[selection].rule == COMBOS || tasks[selection].rule == CONTRACT) {
        /* A combo still too short, Kuma's fur still thick, or Unknown before the last part: he hangs
         * on with 1 HP, and nothing is lost. */
        if (reps < 6) reps++;
        mission_hit(enemy_hp-(1u<<16));
        dealt++;
        last_damage = elapsed;
        enemy_hp = 1u<<16;
        return;
    }
    objective_failed = 1;
    lose();
}
/* YOU LOSE at once: the player's life is gone, and a rival going down on the
 * hit that broke the goal stays up, so the game never calls it a win. */
static void lose(void) {
    objective_failed = 1;
    if (!psx_mod_read_word(P1+STRIDE+HP)) psx_mod_write_word(P1+STRIDE+HP,1u<<16);
    psx_mod_write_word(P1+HP,0);
    remaining = previous_hp = 0;
    enemy_hp = psx_mod_read_word(P1+STRIDE+HP);
}
/* The damage hook runs once per actor on played frames, not in pause or replay. */
void challenge_frame(void) {
    if (!psx_mod_read_word(P1+HP) || !psx_mod_read_word(P1+STRIDE+HP)) return;
    enum Rule rule = tasks[selection].rule;
    if (!applied) begin_fight(rule);
    if (!applied) return;
    /* Lives are set from the round's first frame, time and rules wait for FIGHT. */
    if (!psx_mod_read_word(LIVE)) {
        m.paid = pad.presses;
        if (rule == PENALTY) show_time_left();
        return;
    }
    if (objective_failed) { lose(); return; }
    elapsed++;
    challenge_health();
    if (objective_failed) return;
    mission_frame();
    int idle = elapsed-last_damage;
    if (rule == BOMB && elapsed-m.since >= FUSE) {
        if (!bomb_on_foe) { lose(); return; }
        psx_mod_write_word(P1+STRIDE+HP,0);
    }
    if (rule == FURNACE && near_engine() && ++m.heat % (FPS/10) == 0) adjust_hp(P1,-1);
    if (rule == CURSE && !curse_held() && elapsed % (FPS/5) == 0) adjust_hp(P1,-1);
    if (rule == PRICE && pad.presses > m.paid) {
        adjust_hp(P1,-2*(pad.presses-m.paid));
        m.paid = pad.presses;
    }
    if (rule == PRESSURE && idle > 4*FPS) objective_failed = 1;
    if (rule == HURRY && idle > 3*FPS) objective_failed = 1;
    if (rule == DRAIN && elapsed % (FPS/10) == 0) adjust_hp(P1,-1);
    if (rule == BOTH_DRAIN && elapsed % (FPS/15) == 0) {
        adjust_hp(P1,-1);
        adjust_hp(P1+STRIDE,-1);
    }
    if (rule == KO_ONLY) {
        if (knock_left && !--knock_left) start_health(P1+STRIDE,enemy_max>>17);
        else if (!knock_left && enemy_hp < enemy_max/4) knock_left = 5*FPS;
    }
    if (rule == REGEN_HP && idle >= 2*FPS && idle % (FPS/15) == 0) adjust_hp(P1+STRIDE,1);
    if (rule == DEBT && idle && idle % (2*FPS) == 0) adjust_hp(P1,-(int)(maximum>>16)/20);
    if (rule == HALVE_HP && elapsed % (6*FPS) == 0) start_health(P1,remaining>>17);
    if (rule == SWAP_HP && elapsed % (8*FPS) == 0 && remaining && enemy_hp) {
        start_health(P1,(unsigned)((uint64_t)(maximum>>16)*enemy_hp/enemy_max));
        start_health(P1+STRIDE,(unsigned)((uint64_t)(enemy_max>>16)*remaining/maximum));
    }
    /* Exclude our own adjustments from the damage counters. */
    previous_hp = remaining = psx_mod_read_word(P1+HP);
    enemy_hp = psx_mod_read_word(P1+STRIDE+HP);
    if (rule == PENALTY) show_time_left();
    /* Out of time ahead on life, but short of the goal: no win either. */
    uint32_t clock = psx_mod_read_word(CLOCK);
    if (objective_failed || out_of_reach() || (clock && clock <= 2 && !meets_goal())) lose();
}
void challenge_health(void) {
    if (!applied) return;
    if (objective_failed) { lose(); return; }
    /* Knocked out and judged: the game now gives the winner life back for the
     * next fight, no part of the goal. */
    if (!enemy_hp) return;
    enum Rule rule = tasks[selection].rule;
    uint32_t hp = psx_mod_read_word(P1+HP), foe = psx_mod_read_word(P1+STRIDE+HP);
    if (hp < previous_hp) {
        taken++;
        streak_hits = 0;
        if (reps < 6) reps = 0;
        if (rule == DOUBLE_HP) adjust_hp(P1,-(int)((previous_hp-hp)>>16));
        if (rule == RISK) adjust_hp(P1,-5);
        if (rule == BERSERK && enemy_hp < enemy_max/4) adjust_hp(P1,-(int)((previous_hp-hp)>>16));
        if (rule == MOMENTUM) {
            if (foe_streak < 5) foe_streak++;
            adjust_hp(P1,-2*foe_streak);
        }
        if (rule == BOMB) psx_mod_write_word(P1+HP,previous_hp);
        if (rule == LEECHED) adjust_hp(P1+STRIDE,(int)((previous_hp-hp+0xffff)>>16));
        if (!first_hit) first_hit = -1;
        mission_hurt();
        last_hurt = elapsed;
        if (rule == PERFECT || (rule == OPEN_GUARD && elapsed <= 10*FPS)) objective_failed = 1;
    }
    if (rule == NO_REPEAT) {
        follow_move();
        if (foe < enemy_hp && repeated()) { psx_mod_write_word(P1+STRIDE+HP,enemy_hp); foe = enemy_hp; }
    }
    if (foe < enemy_hp) {
        int damage = (int)((enemy_hp-foe)>>16);
        if (!first_hit) first_hit = 1;
        if (!dealt) { opening_hp = (int)hp; first_dealt = elapsed; }
        dealt++;
        if (reps < 6) reps++;
        mission_hit(enemy_hp-foe);
        foe_streak = 0;
        if (rule == BOMB) psx_mod_write_word(P1+STRIDE+HP,enemy_hp);
        if (rule == DOUBLE_HP) adjust_hp(P1+STRIDE,-damage);
        if (rule == MOMENTUM) {
            if (streak_hits < 5) streak_hits++;
            adjust_hp(P1+STRIDE,-2*streak_hits);
        }
        if (rule == DEATH_WISH && foe) {
            if (remaining > maximum/2) adjust_hp(P1+STRIDE,damage/2);
            else if (remaining < maximum/4) adjust_hp(P1+STRIDE,-damage);
        }
        if (rule == RISK) adjust_hp(P1,5);
        last_damage = elapsed;
        if (!half_at && foe <= enemy_max/2) half_at = elapsed;
        if (rule == WAIT_HIT && elapsed < 12*FPS) objective_failed = 1;
        if (rule == LEECH) adjust_hp(P1,(int)((enemy_hp-foe+0xffff)>>16));     /* the least hit too */
        if (rule == REFLECT_HP) adjust_hp(P1,-damage/2);
        if ((rule == ARMOR_HP || (rule == FUR && !m.done)) && foe) adjust_hp(P1+STRIDE,damage/2);
    }
    previous_hp = remaining = psx_mod_read_word(P1+HP);
    enemy_hp = psx_mod_read_word(P1+STRIDE+HP);
    if (objective_failed || out_of_reach() || (!enemy_hp && remaining && !meets_goal())) lose();
}
/* TIME BOMB: the AI rarely follows a hit up at any difficulty (measured), so
 * his pad does: LP and RP in turn while the combo lasts, up to the third hit. */
int challenge_rival_pad(uint16_t *buttons) {
    enum { STEP = 7, HOLD = 3, LONGEST = 90 };
    *buttons = 0xffff;
    if (!chain_at) return 0;
    int t = elapsed-chain_at;
    if (t > LONGEST || m.foe_combo >= 3 || (t > 3 && !m.foe_combo)) { chain_at = 0; return 0; }
    if (t%STEP < HOLD) *buttons = (uint16_t)~(t/STEP%2 ? TMST_PAD_TRIANGLE : TMST_PAD_SQUARE);
    return 1;
}
/* CHAOS BATTLE's five rules, four seconds each, always in this order. */
enum Chaos { CHAOS_LEFT, CHAOS_KICKS, CHAOS_REVERSE, CHAOS_RIGHT, CHAOS_PUNCHES, CHAOS_RULES };
static enum Chaos chaos(void) { return (enum Chaos)(elapsed/(4*FPS)%CHAOS_RULES); }
/* POWER OUTAGE: three seconds on, three off. */
static int outage(void) { return elapsed/FPS%6 >= 3; }
static uint16_t reverse(uint16_t buttons) {
    if (!!(buttons & TMST_PAD_LEFT) != !!(buttons & TMST_PAD_RIGHT)) buttons ^= TMST_PAD_LEFT|TMST_PAD_RIGHT;
    return buttons;
}
uint16_t challenge_buttons(uint16_t buttons) {
    enum { LP = TMST_PAD_SQUARE, RP = TMST_PAD_TRIANGLE, LK = TMST_PAD_CROSS, RK = TMST_PAD_CIRCLE,
           SHOULDERS = TMST_PAD_L1|TMST_PAD_L2|TMST_PAD_R1|TMST_PAD_R2 };
    static const unsigned cycle[] = {LP, RP, LK, RK};
    unsigned pressed = (uint16_t)~buttons & pad.before, attack = 0;
    for (int i = 0; i < 4; i++) if (pressed & cycle[i]) attack |= 1u<<i;
    if (attack) {
        int together = pad.presses && elapsed-pad.at <= 3 && !(pad.attack & attack);
        pad.attack = elapsed-pad.at <= 3 ? pad.attack | attack : attack;
        if (!together) pad.presses++;
        pad.at = elapsed;
    }
    pad.before = buttons;
    pad.held = buttons != 0xffff;
    pad.moved |= pad.held;
    unsigned block = 0;
    switch (tasks[selection].rule) {
    case OUTAGE: if (!outage()) return buttons; block = LP|RP|LK|RK; break;
    case CHAOS: {
        static const unsigned off[CHAOS_RULES] = {RP|RK, LP|RP, 0, LP|LK, LK|RK};
        block = off[chaos()];
        if (chaos() == CHAOS_REVERSE) buttons = reverse(buttons);
        break;
    }
    case THIEF: { static const unsigned stolen[] = {0, LP, LP|RP, LP|RP|LK}; block = stolen[m.stolen]; break; }
    case PRICE: break;                              /* the shoulders would be free attacks */
    case RP_ONLY: block = LP|LK|RK; break;
    case RK_ONLY: block = LP|RP|LK; break;
    case NO_BACK: return buttons | (psx_mod_read_byte(P1+ON_RIGHT) ? TMST_PAD_RIGHT : TMST_PAD_LEFT);
    case NO_UP: return buttons | TMST_PAD_UP;
    case NO_DOWN: return buttons | TMST_PAD_DOWN;
    case NO_LP: block = LP; break;
    case LEFT_ONLY: block = RP|RK; break;
    case PUNCH_PAD: block = LK|RK; break;
    case KICK_PAD: block = LP|RP; break;
    case SHIFT_PAD: block = (elapsed/(5*FPS))%2 ? LP|RP : LK|RK; break;
    case ROULETTE: block = (LP|RP|LK|RK) & ~cycle[(elapsed/(3*FPS))%4]; break;
    case REVERSE_PAD: return reverse(buttons);
    default: return buttons;
    }
    return (uint16_t)(buttons | block | SHOULDERS);
}
/* How many hits the goal still allows (dealt or taken, as it says); -1: no such goal. */
static int hits_left(enum Rule rule) {
    int left;
    switch (rule) {
    case TEN_HITS: left = 10-dealt; break;
    case THREE_HITS: left = 3-taken; break;
    default: return -1;
    }
    return left > 0 ? left : 0;
}
static int seconds_up(int frames) { return frames > 0 ? (frames+FPS-1)/FPS : 0; }
/* What the later MISSIONS say beside the clock: a word, and mostly a number. */
static void mission_words(char *out, size_t size) {
    enum Rule rule = tasks[selection].rule;
    const char *word = NULL;
    int n = -1, slot = elapsed%(5*FPS);
    uint32_t sum;
    switch (rule) {
    case BURST: landed(3*FPS,&sum); word = "DMG"; n = (int)(sum>>16); break;
    case BARRAGE: word = "LAND"; n = 8-m.hits; break;
    case HEAVY: word = "LAND"; n = 3-m.heavy; break;
    case FUR: snprintf(out,size,m.done ? "OPEN" : "HITS %d",reps); return;
    case NO_REPEAT: {                   /* the button that takes nothing now */
        /* Two at once by their numbers: LP+RP is too wide for the line; more: none. */
        static const char *const names[16] = {[1]="NOT LP",[2]="NOT RP",[4]="NOT LK",[8]="NOT RK",
            [3]="NOT 1+2",[5]="NOT 1+3",[9]="NOT 1+4",[6]="NOT 2+3",[10]="NOT 2+4",[12]="NOT 3+4"};
        word = names[m.landed_button & 15];
        break;
    }
    case FOSSIL: word = "STILL"; n = seconds_up(3*FPS-m.still); break;
    case ALL_BUTTONS: {
        static const char *const need[] = {"NEED LP","NEED RP","NEED LK","NEED RK"};
        for (int i = 3; i >= 0; i--) if (!(m.buttons>>i & 1)) word = need[i];
        break;
    }
    case QUARTERS:
        word = enemy_hp > enemy_max/4*(3-(elapsed < 20*FPS ? elapsed/(5*FPS) : 3)) ? "CUT" : "OK";
        n = seconds_up(5*FPS-slot);
        break;
    case ANSWER: if (m.since) { word = "HIT"; n = seconds_up(3*FPS-(elapsed-m.since)); } break;
    case LAPS: word = half_at ? "KO" : "LAP"; n = half_at ? seconds_up(2*half_at-elapsed) : 1; break;
    case COMBOS: if (m.combo) { word = "COMBO"; n = m.combo; } break;
    case QUICK_KO: if (dealt) { word = "KO"; n = seconds_up(10*FPS-(elapsed-first_dealt)); } break;
    case NO_DOUBLE: if (m.attacks) word = "DANGER"; break;
    case BIG_KO: word = "CPU"; n = (int)(enemy_hp>>16); break;
    case SOAK: word = "TAKE"; n = 5-taken; if (n <= 0) { word = "FINISH"; n = -1; } break;
    case GUARDIAN: if (m.since && elapsed-m.since < FPS) { word = "HEAL"; n = 20; } break;
    case OPENINGS: word = elapsed/(5*FPS)%2 ? "WAIT" : "OPEN"; n = seconds_up(5*FPS-slot); break;
    case SPARE:
        if (enemy_hp < enemy_max/5) { word = "HOLD"; n = seconds_up(10*FPS-(elapsed-last_damage)); }
        else if (dealt) { snprintf(out,size,"CPU %d%%",(int)((uint64_t)enemy_hp*100/enemy_max)); return; }
        break;
    case CONTRACT:
        word = m.stage == 2 ? "KO" : m.stage ? "SAFE" : "HITS";
        n = m.stage ? seconds_up((m.stage == 2 ? 15 : 8)*FPS-(elapsed-m.since)) : reps;
        break;
    default: return;
    }
    if (m.done) { word = "FINISH"; n = -1; }
    if (word && n >= 0) snprintf(out,size,"%s %d",word,n);
    else if (word) snprintf(out,size,"%s",word);
}
static char status[40]; /* The battle clock's line. */
/* A part of the HUD's picture (STRIP wide) at a smaller size, each pixel its area's mean. */
static void shrink(const uint32_t *from, int w, int h, uint32_t *to, int pitch, int tw, int th) {
    for (int y = 0; y < th; y++) for (int x = 0; x < tw; x++) {
        uint32_t alpha = 0, sum[3] = {0}, n = 0;
        for (int v = y*h/th; v*th < (y+1)*h; v++) for (int u = x*w/tw; u*tw < (x+1)*w; u++, n++) {
            uint32_t p = from[v*STRIP+u], a = p >> 24;
            alpha += a;
            for (int k = 0; k < 3; k++) sum[k] += a*(p >> (16-8*k) & 255);
        }
        uint32_t out = alpha/n << 24;
        if (alpha) for (int k = 0; k < 3; k++) out |= sum[k]/alpha << (16-8*k);
        to[y*pitch+x] = out;
    }
}
void challenge_hud(void) {
    int rank = tier(selection, elapsed);
    int tick = (elapsed/6)*4 + rank;
    if (!loaded || (tick == displayed && tmst_overlay_visible())) return;
    for (int i = 0; i < STRIP*SIDE; i++) {
        uint32_t c = icons[i];
        pixels[i] = c && i%STRIP/SIDE < rank ? 0x80000000u | ((c & 0xfefefe) >> 1) : c;
    }
    /* The menu canvas is idle in battle. Reuse its first lines for the
       clock, not the underlying game's round timer or its pause state. */
    char suffix[20] = "";
    const Task *task = tasks+selection;
    if (task->fights > 1) snprintf(suffix,sizeof suffix,"%d OF %d",clears+1,task->fights);
    if (task->rule == ROULETTE) {
        static const char *const keys[] = {"LP","RP","LK","RK"};
        snprintf(suffix,sizeof suffix,"%s",keys[(elapsed/(3*FPS))%4]);
    }
    if (task->rule == BOMB) snprintf(suffix,sizeof suffix,"%s %d",bomb_on_foe ? "CPU" : "YOU",seconds_up(FUSE-(elapsed-m.since)));
    if (task->rule == CHAOS) {
        static const char *const words[CHAOS_RULES] = {"LEFT","KICK","REVERSE","RIGHT","PUNCH"};
        snprintf(suffix,sizeof suffix,"%s",words[chaos()]);
    }
    if (task->rule == OUTAGE && outage()) snprintf(suffix,sizeof suffix,"WAIT");
    if (task->rule == DEATH_WISH && maximum && remaining > maximum/2) snprintf(suffix,sizeof suffix,"HALF");
    if (task->rule == DEATH_WISH && maximum && remaining < maximum/4) snprintf(suffix,sizeof suffix,"DOUBLE");
    if (task->rule == FURNACE && near_engine()) snprintf(suffix,sizeof suffix,"HOT");
    if (task->rule == IMMORTAL) snprintf(suffix,sizeof suffix,"LIVES %d",restored ? 1 : 2);
    if (task->rule == CURSE) snprintf(suffix,sizeof suffix,"%s",curse_held() ? "SAFE" : "CURSE");
    if (task->rule == LOW_FINISH && maximum) {
        if (remaining < maximum/5) snprintf(suffix,sizeof suffix,"FINISH");
        else snprintf(suffix,sizeof suffix,"HP %d%%",(int)((uint64_t)remaining*100/maximum));
    }
    if (task->rule == REPS) {
        if (reps < 6) snprintf(suffix,sizeof suffix,"HITS %d",reps);
        else snprintf(suffix,sizeof suffix,"FINISH");
    }
    if (task->rule == WINDOW_WIN && elapsed >= 15*FPS && elapsed <= 20*FPS) snprintf(suffix,sizeof suffix,"FINISH");
    if (task->rule == TINY_WIN && maximum) {
        /* In points, as the goal says; a part of one counts as one more. */
        if (remaining <= 5u<<16) snprintf(suffix,sizeof suffix,"FINISH");
        else snprintf(suffix,sizeof suffix,"HP %d",(int)((remaining+0xffff)>>16));
    }
    if (task->rule == LATE_START && maximum) {
        if (dealt) snprintf(suffix,sizeof suffix,"FINISH");
        else if (remaining < maximum/2) snprintf(suffix,sizeof suffix,"ATTACK");
        else snprintf(suffix,sizeof suffix,"HP %d%%",(int)((uint64_t)remaining*100/maximum));
    }
    if (task->rule == KO_ONLY && knock_left) snprintf(suffix,sizeof suffix,"KO %d",(knock_left+FPS-1)/FPS);
    int hits = hits_left(task->rule);
    if (hits >= 0) snprintf(suffix,sizeof suffix,"HITS %d",hits);
    if (maximum) mission_words(suffix,sizeof suffix);
    if (task->rule == CLEAN_END) {
        /* The knockout counts from five seconds after the last hit taken. */
        int wait = last_hurt < 0 ? 0 : 5*FPS-(elapsed-last_hurt);
        if (wait > 0) snprintf(suffix,sizeof suffix,"WAIT %d",(wait+FPS-1)/FPS);
        else snprintf(suffix,sizeof suffix,"FINISH");
    }
    if (task->rule == THIEF) {
        static const char *const words[] = {"","NO LP","KICKS","ONLY RK"};
        snprintf(suffix,sizeof suffix,"%s",words[m.stolen]);
    }
    if (task->rule == PENALTY) {
        if (last_hurt >= 0 && elapsed-last_hurt < FPS) snprintf(suffix,sizeof suffix,"-3 SEC");
        else if (psx_mod_read_word(ENDLESS)) snprintf(suffix,sizeof suffix,"LEFT %d",seconds_up(time_left()));
    }
    if (task->rule == SHIFT_PAD)
        snprintf(suffix,sizeof suffix,"%s",(elapsed/(5*FPS))%2 ? "KICK" : "PUNCH");
    snprintf(status,sizeof status,"%d.%d",elapsed/FPS,elapsed/6%10);
    if (*suffix) { strcat(status,"  "); strcat(status,suffix); }
    for (int i = 0; i < LINE; i++) memset(art_canvas+i*ART_W,0,STRIP*sizeof *art_canvas);
    art_text_outlined(status,STRIP-3-(art_text_width(status,62)+1)/2,4,1,62);
    for (int i = 0; i < LINE; i++)
        memcpy(pixels+(SIDE+i)*STRIP,art_canvas+i*ART_W,STRIP*sizeof *pixels);
    /* The medals bottom left, the clock bottom right, from one picture two
     * texture pages wide: the fullest stages leave no wider place in the
     * upper VRAM half. The third medal and the clock's left third side by
     * side under the first two, then the rest of the clock. */
    /* NIGHTMARE's darkness covers our clock and medals too. */
    unsigned flags = TMST_OVERLAY_YIELD | (task->rule == NIGHTMARE ? TMST_OVERLAY_UNDER : 0);
    enum { W = 2*SIDE, H = 2*SIDE+LINE };
    if (!tmst_overlay_room(W,H)) {
        /* Unknown's wolf beside a full stage leaves low, wide places only. */
        if (tmst_overlay_room(STRIP,SIDE+LINE)) {
            static const TmstOverlayPiece low[] = {{0,0,STRIP,SIDE,14,421,62,36}, {0,SIDE,STRIP,LINE,82,412,272,60}};
            if (tmst_overlay_show_scaled(pixels,STRIP,SIDE+LINE,14,412,340,60,flags)) {
                tmst_overlay_pieces(low,2);
                displayed = tick;
            }
            return;
        }
        /* Tekken 2's Remake stages with her: 56 lines at most, and 32 with the
         * PS2 effects beside them (the medals left of the clock then). */
        static const struct { int w, h, medals_w, medals_h, x, y, clock_w; } flat[] = {
            {STRIP,SIDE/2+LINE,STRIP/2,SIDE/2,0,SIDE/2,STRIP}, {256,32,64,32,64,0,STRIP},
            {192,32,48,32,48,0,144}, {128,32,32,32,32,0,96}};
        for (unsigned i = 0; i < sizeof flat/sizeof *flat; i++) {
            int w = flat[i].w, h = flat[i].h, x = flat[i].x, y = flat[i].y;
            if (!tmst_overlay_room(w,h)) continue;
            static uint32_t least[256*(SIDE/2+LINE)];
            memset(least,0,sizeof least);
            shrink(pixels,STRIP,SIDE,least,w,flat[i].medals_w,flat[i].medals_h);
            shrink(pixels+SIDE*STRIP,STRIP,LINE,least+y*w+x,w,flat[i].clock_w,LINE);
            const TmstOverlayPiece strip[] = {{0,0,flat[i].medals_w,flat[i].medals_h,14,421,62,36}, {x,y,flat[i].clock_w,LINE,82,412,272,60}};
            if (tmst_overlay_show_scaled(least,w,h,14,412,340,60,flags)) {
                tmst_overlay_pieces(strip,2);
                displayed = tick;
            }
            return;
        }
    }
    static uint32_t packed[W*H];
    for (int y = 0; y < SIDE; y++) {
        memcpy(packed+y*W,pixels+y*STRIP,W*sizeof *packed);
        memcpy(packed+(SIDE+y)*W,pixels+y*STRIP+W,SIDE*sizeof *packed);
    }
    for (int y = 0; y < LINE; y++) {
        memcpy(packed+(SIDE+y)*W+SIDE,pixels+(SIDE+y)*STRIP,SIDE*sizeof *packed);
        memcpy(packed+(W+y)*W,pixels+(SIDE+y)*STRIP+SIDE,W*sizeof *packed);
    }
    static const TmstOverlayPiece pieces[] = {
        {0,0,W,SIDE,14,421,41,36}, {0,SIDE,SIDE,SIDE,55,421,21,36},
        {SIDE,SIDE,SIDE,LINE,82,412,91,60}, {0,W,W,LINE,173,412,181,60}};
    if (tmst_overlay_show_scaled(packed,W,H,14,412,340,60,flags)) {
        tmst_overlay_pieces(pieces,4);
        displayed = tick;
    }
}

int challenge_finish(int won, const char *key, const char *name) {
    if (!applied || !elapsed) won = 0;
    if (challenge_player() && strcmp(key,side ? tasks[selection].foes[0] : challenge_player())) won = 0;
    if (won && !meets_goal()) objective_failed = 1;
    passed = won && !objective_failed;
    if (passed && ++clears < tasks[selection].fights) {
        applied = 0;
        displayed = -1;
        return 1;
    }
    after = !passed ? CHALLENGE_RETRY : next_task() >= 0 ? CHALLENGE_NEXT : CHALLENGE_MENU;
    int i = find_record(selection,key);
    saved = 0;
    if (i == MAX_RECORDS) return 0;
    last = i;
    Record *r = records+i;
    if (i == count) {
        count++;
        *r = (Record){.task = selection};
        snprintf(r->key, sizeof r->key, "%s", key);
        snprintf(r->name, sizeof r->name, "%s", name);
    }
    r->attempts++;
    if (passed) {
        r->wins++;
        if (!r->best || elapsed < r->best) r->best = elapsed;
    }
    if (run_count < HISTORY_LIMIT) run_count++;
    memmove(runs+1,runs,(run_count-1)*sizeof *runs);
    runs[0] = (Run){i,elapsed,clears,passed ? CLEARED : objective_failed ? MISSED : LOST};
    first = cursor = bests = prizes = 0;
    open_rewards();
    saved = save();
    return 0;
}

int challenge_passed(void) { return passed; }

/* The result's medals and face, read while the loading screen is up. */
void challenge_preload(const char *key) {
    load_icons();
    if (!art_portrait(key)) art_icon(key);
}

/* PERSONAL BESTS: each cleared challenge once, the fastest fighter's record, in the home page's order. */
static int best_of[TASKS];
static int list_bests(void) {
    int fastest[TASKS], n = 0;
    for (int t = 0; t < TASKS; t++) fastest[t] = -1;
    for (int i = 0; i < count; i++) {
        int *f = fastest+records[i].task;
        if (records[i].wins && (*f < 0 || records[i].best < records[*f].best)) *f = i;
    }
    for (int i = 0; i < MODES; i++) for (int row = 0; row < mode_size(order[i]); row++) {
        int t = task_id(order[i],row);
        if (fastest[t] >= 0) best_of[n++] = fastest[t];
    }
    return n;
}

/* GLYPH_CAP: a capital's height at scale 100; COUNTER_X: the header counter's right end,
 * clear of the red banner. */
enum { GLYPH_CAP = 21, COUNTER_X = 729 };
/* All essential text stays inside the central 640 pixels for 4:3. */
static void title(const char *s, int x, int y, int align, int scale, int width) {
    while (scale > 25 && art_text_width(s, scale) > width) scale--;
    art_text_outlined(s, x, y, align, scale);
}
static void detail(const char *s, int x, int y, int align, int width) {
    title(s,x,y,align,65,width);
}
/* A line of labels and values: the parts between # marks are gold, the rest white. */
static enum ArtLettering accent = ART_GOLD;          /* the parts between # */
static void labelled(const char *s, int x, int y, int align, int scale, int width) {
    char plain[100], part[100];
    int n = 0, at = 0;
    for (const char *c = s; *c && n < 99; c++) if (*c != '#') plain[n++] = *c;
    plain[n] = 0;
    while (scale > 25 && art_text_width(plain,scale) > width) scale--;
    if (!art_font_ready()) { art_text_outlined(plain,x,y,align,scale); return; }   /* not of one width yet */
    if (align == 1) x -= art_text_width(plain,scale)/2;
    for (int gold = 0; at < n; gold = !gold) {
        int len = (int)strcspn(s,"#");
        snprintf(part,sizeof part,"%.*s",at+1,plain);
        int left = x+art_text_width(part,scale)-art_text_width("O",scale);
        snprintf(part,sizeof part,"%.*s",len,s);
        if (gold) art_label(part,left,y,0,scale,accent);
        else art_text_outlined(part,left,y,0,scale);
        at += len;
        s += len+(s[len] == '#');
    }
}
static void slash(int x, int y, int w, int h, uint32_t colour) {
    for (int j = 0; j < h; j++) art_fill(x-j/3,y+j,w,1,colour);
}
static void medal(int i, int x, int y, int size) {
    if (i >= 3) return;
    load_icons();
    if (!loaded) return;
    ArtImage im = {medals_px[i], LARGE, LARGE};
    art_blit(&im,x,y,size,size,ART_PLAIN,255);
}
static void draw_backdrop(const char *heading, int width) {
    for (int y = 0; y < ART_H; y++) {
        unsigned light = (480-y)/64;
        art_fill(0,y,ART_W,1,0xff000107u + light*0x0103);
    }
    for (int y = 104; y < 424; y += 20) for (int x = 7; x < ART_W; x += 20)
        art_fill(x,y,2,2,0x486da4e8);
    art_fill(0,0,854,88,0xba01030d);
    /* The VS loading screen's red FIGHT banner fades into the blue. */
    int scale = 121;
    while (scale > 25 && art_text_width(heading,scale) > width) scale--;
    int end = 135+art_text_width(heading,scale)+98;
    for (int x = 0; x < end; x++) {
        unsigned a = x < end-190 ? 224 : (end-x)*224/190;
        art_fill(x,24,1,44,(a<<24) | 0xb00819);
        art_fill(x,24,1,2,(a<<24) | 0xff6354);
        art_fill(x,66,1,2,(a<<24) | 0x660412);
    }
    art_gold_heading(heading,135,32+(121-scale)*12/100,scale);
    art_fill(0,86,854,2,0xff12346b);
    art_fill(0,424,854,56,0xef010310);
    art_fill(126,423,602,1,0xff215198);
}
/* The backdrop covers the whole canvas and changes only with its heading:
 * the last one is kept, so a step in a list copies it. */
static void backdrop(const char *heading, int width) {
    static uint32_t kept[ART_W*ART_H];
    static char kept_heading[40];
    static int kept_width, kept_font;
    int font = art_font_ready();
    if (kept_width == width && kept_font == font && !strcmp(kept_heading,heading)) {
        memcpy(art_canvas,kept,sizeof kept);
        return;
    }
    draw_backdrop(heading,width);
    memcpy(kept,art_canvas,sizeof kept);
    snprintf(kept_heading,sizeof kept_heading,"%s",heading);
    kept_width = width;
    kept_font = font;
}
static void choice(int y, int i, const char *label, int active) {
    int h = view == LIST ? 36 : 40;
    int offset = (h-17)/2;
    slash(134,y,329,h,active ? 0xff041c4d : 0xbc03091a);
    /* Translucent white highlight like the VS nameplates. */
    if (active) for (int j = 0; j < h/2; j++)
        art_fill(134-j/3,y+j,329,1,((unsigned)(h/2-j)*80/h<<24) | 0xffffff);
    slash(134,y,6,h,active ? 0xffffce4d : 0xff0e2551);
    if (active) slash(455,y,8,h,0xffffce4d);
    char n[12];
    snprintf(n,sizeof n,"%02d",i+1);
    detail(n,149,y+offset,0,32);
    int locked = view == LIST && missing_for(task_id(mode,i));
    title(label,190,y+offset,0,79,locked ? 171 : 249);
    if (locked) {
        art_fill(139,y+2,225,h-4,0x77030a17);
        art_fill(365,y+6,84,h-12,0xff481424);
        art_label("LOCKED",407,y+12,1,51,ART_SILVER);
    }
}
static void draw_home(void) {
    load_logo();
    backdrop("CHALLENGE MODE",580);
    art_label("SELECT MODE",136,110,0,61,ART_GOLD);
    for (int i = 0; i <= MODES; i++) choice(135+48*i,i,modes[order[i]],mode==order[i]);
    if (logo.px) art_blit(&logo,464,86,277,277,ART_PLAIN,255);
    int completed = 0;
    unsigned char seen[TASKS] = {0};
    for (int j = 0; j < count; j++) {
        int t = records[j].task;
        if (records[j].wins && !seen[t] && (mode == MODES || task_mode(t) == mode)) {
            seen[t] = 1;
            completed++;
        }
    }
    char s[48];
    snprintf(s,sizeof s,"%d OF %d CLEARED",completed,mode_size(mode));
    detail(s,594,110,1,222);
    int slots = mode_size(mode);
    slash(488,136,216,6,0xff0e2551);
    slash(488,136,216*completed/slots,6,0xff77caff);
    static const char *const descriptions[] = {
        "MASTER A SINGLE FIGHT.", "SURVIVE A SERIES OF FIGHTS.", "FIGHT UNDER SPECIAL RULES.", "RELIVE CLASSIC RIVALRIES.", "CHECK YOUR PERSONAL RECORDS."
    };
    art_label(descriptions[mode],136,386,0,62,ART_GOLD);
}
/* A goal's time, its S smaller on the same line: the two do not run together. */
static void goal_time(int seconds, int x, int y) {
    char s[12];
    int scale = 65;
    snprintf(s,sizeof s,"%dS",seconds);
    while (scale > 25 && art_text_width(s,scale) > 58) scale--;
    int small = scale*2/3;
    s[strlen(s)-1] = 0;
    art_text_outlined("S",x,y+(scale-small)*GLYPH_CAP/100,2,small);
    art_text_outlined(s,x-art_text_width("S",small)-3,y,2,scale);
}
static void draw_list(void) {
    backdrop(modes[mode],360);
    int row = task_row(selection);
    int top = row < 2 ? 0 : row-2;
    if (top > mode_size(mode)-VISIBLE_ROWS) top = mode_size(mode)-VISIBLE_ROWS;
    char range[30];
    snprintf(range,sizeof range,"%02d OF %d",row+1,mode_size(mode));
    title(range,COUNTER_X,40,2,63,157);
    char head[40] = "SELECT CHALLENGE";
    if (mode == 1) snprintf(head,sizeof head,"TIER %d",row/10+1);
    art_label(head,135,105,0,62,ART_GOLD);
    for (int i = top; i < top+VISIBLE_ROWS; i++) {
        int t = task_id(mode,i);
        int y = 131 + (i-top)*41;
        choice(y,i,tasks[t].title,t==selection);
        int best = 3;
        for (int j = 0; j < count; j++) if (records[j].task == t && records[j].wins) {
            int rank = tier(t,records[j].best);
            if (rank < best) best = rank;
        }
        medal(best,463,y+3,30);
    }
    art_fill(488,94,244,240,0xb0010616);
    art_label("TIME GOALS",606,112,1,62,ART_GOLD);
    for (int m = 0; m < 3; m++) {
        int y = 148+61*m;
        medal(m,502,y,48);
        title(medals[m],561,y+15,0,59,90);
        goal_time(tasks[selection].seconds[m],715,y+14);
    }
    art_fill(0,341,854,82,0xdf01030c);
    const char *missing = missing_fighter();
    if (missing || mode != CANON) art_label(missing ? "LOCKED" : "OBJECTIVE",136,352,0,56,ART_GOLD);
    if (missing) {
        char reason[96];
        snprintf(reason,sizeof reason,"%s NOT AVAILABLE",strcmp(missing,"jack2") ? missing : "JACK-2");
        const char *pair = strchr(tasks[selection].goal,'\n');
        if (mode == CANON && pair) detail(pair+1,136,374,0,580);
        detail(reason,136,mode == CANON ? 396 : 383,0,580);
        return;
    }
    const char *goal = tasks[selection].goal;
    const char *split = strchr(goal,'\n');
    if (split) {
        char first[64];
        snprintf(first,sizeof first,"%.*s",(int)(split-goal),goal);
        int y = mode == CANON ? 363 : 374;                      /* a duel: no OBJECTIVE over it */
        if (mode == CANON) art_label(first,136,y,0,65,ART_GOLD);      /* TEKKEN 1, 2, 3, WHAT IF */
        else detail(first,136,y,0,580);
        detail(split+1,136,y+22,0,580);
    } else detail(goal,136,383,0,580);
}
static Run entry_at(int index) {
    if (!bests) return runs[index];
    const Record *r = records+best_of[index];
    return (Run){best_of[index],r->best,tasks[r->task].fights,CLEARED};
}
static int run_medal(Run run) {
    return run.outcome == CLEARED ? tier(records[run.record].task,run.frames) : 3;
}
static const char *run_status(Run run) {
    if (run.outcome == CLEARED) return medals[run_medal(run)];
    return run.outcome == MISSED ? "MISSED" : "DEFEAT";
}
static void draw_rewards(void) {
    int have = points();
    char s[48];
    backdrop("REWARDS",350);
    art_label("POINTS",136,103,0,62,ART_GOLD);
    snprintf(s,sizeof s,"%d OF %d",have,TASKS*medal_points[0]);
    title(s,COUNTER_X-12,103,2,62,200);
    for (int i = 0; i < REWARDS; i++) {
        int y = 132+63*i, need = rewards[i].points, open = challenge_stage_open(rewards[i].stage);
        int off = stage_ready && !stage_ready(TMST_TSTAGE_BONUS,rewards[i].stage);
        int part = open || have > need ? need : have;
        art_fill(125,y,604,57,open ? 0xff061d4e : 0xff040b1e);
        art_fill(125,y,5,57,open ? 0xffffce4d : 0xff203e70);
        title(rewards[i].name,144,y+8,0,72,410);
        const char *state = off ? "OFF" : open ? "UNLOCKED" : "LOCKED";
        art_label(state,COUNTER_X-12,y+9,2,62,off ? ART_SILVER : open ? ART_GOLD : ART_RED);
        slash(147,y+39,420,8,0xff0e2551);
        slash(147,y+39,420*part/need,8,open ? 0xffffce4d : 0xff77caff);
        snprintf(s,sizeof s,"%d / %d",part,need);
        title(s,COUNTER_X-12,y+35,2,58,130);
    }
    static const char *const worth[] = {"GOLD","SILVER","BRONZE"};
    for (int i = 0; i < 3; i++) {                   /* what a medal is worth */
        int x = 136+206*i;
        medal(i,x,385,30);
        snprintf(s,sizeof s,"#%s# %d %s",worth[i],medal_points[i],medal_points[i] == 1 ? "POINT" : "POINTS");
        accent = i == 0 ? ART_GOLD : i == 1 ? ART_SILVER : ART_BRONZE;       /* its own metal */
        labelled(s,x+36,394,0,47,142);
        accent = ART_GOLD;
    }
}
static void draw_record(int result) {
    int total = bests ? list_bests() : run_count;
    backdrop(bests ? "PERSONAL BESTS" : "RECENT RUNS",350);
    if (!total || (result && last < 0)) {
        detail(result ? "RECORD LIMIT REACHED." : "FINISH A CHALLENGE TO SET A RECORD.",427,230,1,555);
        return;
    }
    Run selected = entry_at(cursor);
    const Record *r = records+selected.record;
    const ArtImage *im = art_portrait(r->key);
    if (!im) im = art_icon(r->key);
    if (!im) { load_logo(); if (logo.px) im = &logo; }
    char s[96];
    snprintf(s,sizeof s,"%d OF %d",cursor+1,total);
    title(s,COUNTER_X,40,2,63,157);
    art_fill(125,94,604,113,0xf0010310);
    art_fill(125,94,78,113,0xff051437);
    if (im) art_blit(im,126,95,76,111,ART_PLAIN,255);
    int m = run_medal(selected);
    medal(m,620,103,92);
    title(r->name,217,104,0,66,213);
    title(run_status(selected),600,104,2,61,163);
    snprintf(s,sizeof s,"#WINS# %d   #ATTEMPTS# %d",r->wins,r->attempts);
    labelled(s,217,132,0,57,390);
    if (r->best) snprintf(s,sizeof s,"#BEST# %.2f S   %s",r->best/(double)FPS,medals[tier(r->task,r->best)]);
    else snprintf(s,sizeof s,"NO CLEAR YET");
    labelled(s,217,157,0,56,390);
    if (result && !saved) snprintf(s,sizeof s,"COULD NOT SAVE RESULT");
    else snprintf(s,sizeof s,"%s    #FIGHTS# %d OF %d",modes[task_mode(r->task)],selected.fights,tasks[r->task].fights);
    labelled(s,217,182,0,53,390);
    art_fill(124,211,605,211,0xe1010410);
    art_label("FIGHTER",136,216,0,47,ART_GOLD);
    art_label("CHALLENGE",305,216,0,47,ART_GOLD);
    art_label("TIME",598,216,2,47,ART_GOLD);
    art_label("RESULT",711,216,2,47,ART_GOLD);
    for (int i = first; i < first+VISIBLE_ROWS && i < total; i++) {
        Run item = entry_at(i);
        const Record *rec = records+item.record;
        int y = 234+(i-first)*37;
        int active = i == cursor;
        art_fill(125,y,592,35,active ? 0xff061d4e : i%2 ? 0xff040b1e : 0xff010617);
        if (active) art_fill(125,y,5,35,0xffffce4d);
        title(rec->name,136,y+11,0,55,157);
        title(tasks[rec->task].title,305,y+11,0,55,185);
        snprintf(s,sizeof s,"%.2f",item.frames/(double)FPS);
        title(item.frames ? s : "NONE",598,y+11,2,55,92);
        int rank = run_medal(item);
        if (rank < 3) medal(rank,648,y+2,31);
        else title(run_status(item),711,y+12,2,47,100);
    }
    if (total > VISIBLE_ROWS) {
        int h = 183*VISIBLE_ROWS/total;
        if (h < 12) h = 12;
        art_fill(722,234,5,183,0xff203e70);
        art_fill(722,234+(183-h)*first/(total-VISIBLE_ROWS),5,h,0xff6bbfff);
    }
}
static void draw_sides(void) {
    const Task *task = tasks+selection;
    backdrop(modes[CANON],560);
    title(task->title,427,103,1,86,580);
    const char *split = strchr(task->goal,'\n');
    char label[64];
    snprintf(label,sizeof label,"%.*s",(int)(split-task->goal),task->goal);
    art_label(label,427,133,1,65,ART_GOLD);
    for (int i = 0; i < 2; i++) {
        const char *key = i ? task->foes[0] : task->player;
        const ArtImage *im = art_portrait(key);
        if (!im) im = art_icon(key);
        if (!im) { load_logo(); if (logo.px) im = &logo; }
        int x = i ? 485 : 145;
        art_fill(x,162,224,242,i == side ? 0xff0a2753 : 0xff030a1c);
        art_frame(x,162,224,242,3,i == side ? 0xffffce4d : 0xff14335c);
        if (im) {
            int w = 166*im->w/im->h;
            if (w > 216) w = 216;
            art_blit(im,x+(224-w)/2,166,w,166,(i ? ART_MIRROR : 0) | (i == side ? 0 : ART_GREY),255);
        }
        const char *vs = strstr(split," VS. ");
        if (i) snprintf(label,sizeof label,"%s",vs+5);
        else snprintf(label,sizeof label,"%.*s",(int)(vs-split-1),split+1);
        title(label,x+112,339,1,74,212);
        snprintf(label,sizeof label,"P%d  %s",i+1,i == side ? "YOU" : "CPU");
        art_label(label,x+112,373,1,72,i == side ? ART_GOLD : ART_SILVER);
    }
    art_label("VS",427,257,1,142,ART_GOLD);
}
static void draw_choices(const char *circle) {
    char menu[20];
    snprintf(menu,sizeof menu,"%sMENU",circle);
    const char *labels[] = {"RETRY","NEXT",menu};
    for (int i = 0; i < 3; i++) {
        int x = 126+206*i, active = after == CHALLENGE_RETRY+i;
        art_fill(x,432,190,34,active ? 0xff0a2753 : 0xff030a1c);
        art_frame(x,432,190,34,2,active ? 0xffffce4d : 0xff14335c);
        title(labels[i],x+95,441,1,72,170);
        if (i == 1 && next_task() < 0) art_fill(x+2,434,186,30,0xb0010616);
    }
}
void challenge_draw(int result) {
    if (!result && view == RECORDS && prizes) draw_rewards();
    else if (result || view == RECORDS) draw_record(result);
    else if (view == SIDES) draw_sides();
    else if (view == HOME) draw_home();
    else draw_list();
    /* The selector font has its own button symbols. Until capture, spell
       out the buttons so the temporary fallback never gets control bytes. */
    const char *cross = art_font_ready() ? ART_X " " : "X ";
    const char *circle = art_font_ready() ? ART_O " " : "O ";
    char controls[100];
    if (result) { draw_choices(circle); return; }
    if (view == SIDES)
        snprintf(controls,sizeof controls,"#LEFT / RIGHT#  SIDE    %s FIGHT    %s BACK",cross,circle);
    else if (view == RECORDS && prizes)
        snprintf(controls,sizeof controls,"%s %s    %s BACK",cross,run_count ? "RUNS" : "BESTS",circle);
    else if (view == RECORDS)
        snprintf(controls,sizeof controls,"#UP / DOWN#  SCROLL    %s %s    %s BACK",cross,bests ? "REWARDS" : "BESTS",circle);
    else if (view == LIST && missing_fighter())
        snprintf(controls,sizeof controls,"#LEFT / RIGHT#  PAGE    %s BACK",circle);
    else if (view == LIST)
        snprintf(controls,sizeof controls,"#LEFT / RIGHT#  PAGE    %s SELECT    %s BACK",cross,circle);
    else snprintf(controls,sizeof controls,"#UP / DOWN#  CHOOSE    %s SELECT    %s BACK",cross,circle);
    labelled(controls,427,444,1,62,590);
}
