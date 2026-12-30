#include <assert.h>
#include "tmst_challenge.c"

static int room_w = 1024, room_h = 512, shown_w, shown_h;
static const uint32_t *shown_pixels;
static unsigned reeling, my_reeling, life[2], live = 1, round_clock = 2400, move = 1, move_frame = 1, on_right, endless, paused;
static int gap = 2100;
const char *tekken3_arcade_stages_dir(void) { return getenv("TMST_TEST_HUD"); }
uint32_t psx_mod_read_word(uint32_t a) {
    if (a == LIVE) return live;
    if (a == CLOCK) return round_clock;
    if (a == ENDLESS) return endless;
    if (a == PAUSED) return paused;
    if (a == P1+AT_X) return (uint32_t)-300;
    if (a == P1+STRIDE+AT_X) return (uint32_t)(gap-300);
    if (a == P1+AT_Z || a == P1+STRIDE+AT_Z) return (uint32_t)-900;
    if (a == P1+MOVE) return move;
    if (a == P1+MOVE_FRAME) return move_frame;
    if (a == P1+REELING) return 0xab0000u | my_reeling;
    if (a == P1+STRIDE+REELING) return 0xab0000u | reeling;
    return (a-P1)%STRIDE == HP ? life[(a-P1)/STRIDE] : 100u<<16;
}
uint8_t psx_mod_read_byte(uint32_t a) { assert(a == P1+ON_RIGHT); return on_right; }
void psx_mod_write_word(uint32_t a, uint32_t v) { if (a == CLOCK) round_clock = v; else life[(a-P1)/STRIDE] = v; }
void tmst_files_addon(char *out, size_t n, const char *rel) { snprintf(out,n,"%s",rel); }
int tmst_overlay_visible(void) { return 1; }
void tmst_overlay_pieces(const TmstOverlayPiece *p,int n) {
    assert(n == (room_h > 88 ? 4 : 2));
    while (n--) assert(p[n].x >= 14 && p[n].x+p[n].dw <= 368 && p[n].u+p[n].w <= shown_w && p[n].v+p[n].h <= shown_h);
    if (room_h > 32) return;
    for (n = 0; n < 2; n++) {                       /* the medals, the clock: each drawn in its own place */
        int drawn = 0;
        for (int y = 0; y < p[n].h; y++) for (int x = 0; x < p[n].w; x++) drawn += shown_pixels[(p[n].v+y)*shown_w+p[n].u+x] >> 31;
        assert(drawn > p[n].w*p[n].h/10);
    }
}
int tmst_overlay_room(int w,int h) { return w <= room_w && h <= room_h; }
int tmst_overlay_show_scaled(const uint32_t *p,int w,int h,int x,int y,int dw,int dh,unsigned flags) { shown_pixels = p; shown_w = w; shown_h = h; return 1; }
void tmst_log(const char *fmt, ...) {}
/* Synthetic opaque cells exercise the selector atlas without shipping game assets. */
int tmst_compat_vram_read(int x,int y,int w,int h,uint16_t *out) {
    if (x == 336 && y == 505 && w == 16 && h == 1) {
        memset(out,0,16*sizeof *out);
        out[1] = 0x7fff;
        if (tekken3_arcade_stages_dir())
            for (int i = 1; i < 16; i++) out[i] = (uint16_t)((i*2+1)*1057);
    } else if (x == 832 && y == 0 && w == 64 && h == 144) memset(out,0x11,w*h*sizeof *out);
    else return 0;
    return 1;
}
static void check_selector_text(void) {
    assert(art_font_capture());
    art_fill(0,0,ART_W,ART_H,0xff248466u);
    art_text_outlined("HOLD THE LINE",100,100,0,79);
    int white = 0, black = 0;
    for (int y = 98; y < 122; y++) for (int x = 98; x < 340; x++) {
        unsigned px = art_canvas[y*ART_W+x];
        white += (px & 0xf0f0f0) == 0xf0f0f0;
        black += px == 0xff000000u;
    }
    assert(white > 100 && black > 100);
    if (!tekken3_arcade_stages_dir()) {
        /* Isolate a solid cell so the next letter cannot overlap the stroke. */
        art_fill(0,0,ART_W,ART_H,0xff248466u);
        art_text_outlined("H",100,100,0,79);
        assert(art_canvas[99*ART_W+107] == 0xff000000u);
        assert(art_canvas[118*ART_W+107] == 0xff000000u);
        assert(art_canvas[107*ART_W+99] == 0xff000000u);
        assert(art_canvas[107*ART_W+119] == 0xff000000u);
    }
    for (int t = 0; t < TASKS; t++) {
        const char *goal = tasks[t].goal;
        assert(strspn(goal,"ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.,'- \n") == strlen(goal));
        assert(task_mode(t) == CANON || goal[strlen(goal)-1] == '.');
        selection = t;
        mode = task_mode(t);
        view = LIST;
        challenge_draw(0);
        /* The first objective cell must be filled by the synthetic atlas. */
        int y = mode == CANON ? 363 : strchr(goal,'\n') ? 374 : 383;
        uint32_t cell = art_canvas[(y+2)*ART_W+138];
        if (!tekken3_arcade_stages_dir() && mode == CANON) assert((cell>>16&255) > (cell&255)+40);      /* the era: gold */
        else if (!tekken3_arcade_stages_dir()) assert((cell & 0xf0f0f0u) == 0xf0f0f0u);
    }
    int shine = 0, shade = 0;
    for (int y = 32; y < 62; y++) for (int x = 135; x < 640; x++) {
        uint32_t c = art_canvas[y*ART_W+x];
        int r = (c>>16)&255, g = (c>>8)&255, b = c&255;
        shine += r > 245 && g > 220 && b < 220;
        shade += r > 160 && g > 90 && g < 170 && b < 45;
    }
    assert(shine && shade);
    int cross = 0, circle = 0;
    for (int i = 424*ART_W; i < ART_W*ART_H; i++) {
        cross += art_canvas[i] == 0xff7aa7ffu;
        circle += art_canvas[i] == 0xffff6b6bu;
    }
    assert(cross && circle);
    selection = 0;
    challenge_home();
    challenge_draw(0);
    view = RECORDS;
    challenge_draw(0);
    challenge_draw(1);
}
const char *tmst_files_root(void) { return "../.."; }
int tmst_files_make_dirs(const char *p) { return 0; }
static void preview(const char *file, int result) {
    challenge_draw(result);
    if (getenv("TMST_CHALLENGE_PREVIEW")) assert(art_write_png(file));
}
static void choose(int index) {
    mode = task_mode(index);
    view = HOME;
    assert(!challenge_menu(0,1,0) && view == LIST);
    while (selection != index) challenge_menu(1,0,0);
    if (task_mode(index) == CANON) assert(!challenge_menu(0,1,0) && view == SIDES);
    assert(challenge_menu(0,1,0));
    challenge_start();
    life[0] = life[1] = 100u<<16;
}
static int lookup(const char *key) {
    static const char *keys[] = {
        "paul","law","lei","king","yoshimitsu","nina","hwoarang","xiaoyu","eddy","jin","julia",
        "kuma","bryan","heihachi","ogre","mokujin","gunjack","gon","anna","drb","trueogre",
        "panda","tiger","kazuya","devil","unknown","pjack","jack2","roger","alex","baek",
        "armorking","kunimitsu","bruce","jun","michelle","tetsujin","lee","wang","feng","jack5","deviljin","marshall","jinpachi","raven","angel","ganryu","lili"
    };
    for (unsigned i = 0; i < sizeof keys/sizeof keys[0]; i++) if (!strcmp(keys[i],key)) return (int)i;
    return -1;
}
static int no_devil(const char *key) { return strcmp(key,"devil") ? lookup(key) : -1; }
static int no_lee(const char *key) { return strcmp(key,"lee") ? lookup(key) : -1; }
static int release_lookup(const char *key) {
    if (!strcmp(key,"marshall") || !strcmp(key,"feng") || !strcmp(key,"lili") || !strcmp(key,"jinpachi")) return -1;
    return lookup(key);
}
static void hurt(int who, unsigned points) { life[who] -= points<<16; challenge_health(); }
static void run(int frames) { while (frames--) challenge_frame(); }
static void press(int button) {
    static const uint16_t bits[] = {TMST_PAD_SQUARE,TMST_PAD_TRIANGLE,TMST_PAD_CROSS,TMST_PAD_CIRCLE};
    challenge_buttons(0xffff);
    challenge_buttons((uint16_t)~bits[button]);
    challenge_buttons(0xffff);
    elapsed += 4;
}
/* All a fight needs but its knockout. */
static void reach_goal(const Task *task) {
    if (task->rule == LOW_FINISH || task->rule == TINY_WIN || task->rule == LATE_START ||
        task->rule == COUNTER_WIN) {
        life[0] = 4u<<16;
        challenge_health();
    }
    if (task->rule == WINDOW_WIN || task->rule == WAIT_HIT) elapsed = 15*FPS;
    if (task->rule == SURVIVE) elapsed = 15*FPS;
    if (task->rule == BOMB) { bomb_on_foe = 1; m.since = elapsed-FUSE; challenge_frame(); }
    if (task->rule == FOSSIL) for (int f = 0; f < 3*FPS; f++) challenge_frame();
    if (task->rule == SOAK) for (int h = 0; h < 5; h++) hurt(0,1);
    if (task->rule == HEAVY) { hurt(1,20); hurt(1,20); }
    if (task->rule == SPARE) { hurt(1,85); for (int f = 0; f < 10*FPS; f++) challenge_frame(); }
    if (task->rule == CONTRACT) {
        for (int h = 0; h < 4; h++) hurt(1,1);
        for (int f = 0; f < 8*FPS; f++) challenge_frame();
    }
    if (task->rule == ALL_BUTTONS) for (int h = 0; h < 3; h++) { press(h); hurt(1,1); }
    if (task->rule == ALL_BUTTONS) press(3);
    if (task->rule == BARRAGE || task->rule == COMBOS || task->rule == REPS || task->rule == FUR) for (int h = 0; h < 7; h++) {
        life[1] -= 1u<<16;
        challenge_health();
    }
}
static int finish(int task, int won) {
    challenge_roster(release_lookup);
    choose(task);
    challenge_frame();
    const char *key = tasks[task].player ? tasks[task].player : "a";
    clears = tasks[task].fights-1;
    if (won) { reach_goal(tasks+task); life[1] = 0; challenge_health(); }     /* a knockout: some goals ask for it */
    assert(!challenge_finish(won,key,"Test A"));
    return after;
}
/* A goal that is lost: the player down at once, the rival never. */
static void fight_on(int row) {
    choose(row*CANON);
    challenge_frame();
    assert(elapsed == 1 && life[0] == 100u<<16);
}
static int lost(void) {
    if (!objective_failed) { assert(life[0]); return 0; }
    assert(!life[0] && life[1]);
    challenge_frame(); challenge_health();
    assert(!life[0] && life[1] && !challenge_finish(0,"a","Test A") && runs[0].outcome == MISSED);
    return 1;
}
static int lost_after(int row, int frames) {
    fight_on(row);
    for (int i = 1; i < frames; i++) challenge_frame();
    return lost();
}
static void check_instant_loss(void) {
    /* Nothing counts before FIGHT, but the starting lives are there. */
    live = 0;
    choose(2);
    for (int i = 0; i < 150; i++) challenge_frame();
    assert(!elapsed && life[0] == 10u<<16);
    live = 1;
    challenge_frame();
    assert(elapsed == 1);
    fight_on(1); hurt(0,1); assert(lost());                                    /* UNTOUCHABLE */
    fight_on(2); hurt(0,50); assert(!lost()); hurt(0,1); assert(lost());       /* HEALTHY */
    assert(!lost_after(3,15*FPS) && lost_after(3,15*FPS+1));                   /* SPEED DRAGON */
    fight_on(4); hurt(1,5); hurt(0,5); assert(!lost());                        /* FIRST HIT */
    fight_on(4); hurt(0,5); assert(lost());
    fight_on(5); hurt(1,100); assert(lost());                                  /* ON THE EDGE, won with too much */
    fight_on(5); hurt(0,85); hurt(1,100); assert(!objective_failed && !life[1]);
    life[0] = 60u<<16; challenge_health(); assert(!objective_failed && meets_goal());  /* the winner's life back */
    fight_on(6); hurt(1,100); assert(lost());                                  /* EXACT FINISH, too early */
    assert(lost_after(6,20*FPS+1));
    fight_on(7); for (int i = 0; i < 10; i++) hurt(1,1);                       /* TEN STRIKES */
    assert(!lost()); hurt(1,1); assert(lost());
    fight_on(8); hurt(1,1); assert(lost());                                    /* PAYBACK */
    fight_on(9); round_clock = 2; challenge_frame(); assert(lost());           /* KNOCKOUT, out of time */
    fight_on(0); challenge_frame(); assert(!lost()); round_clock = 2400;       /* no goal: time decides */
    fight_on(10); hurt(0,1); assert(lost());                                   /* SAFE START */
    assert(!lost_after(11,8*FPS) && lost_after(11,8*FPS+1));                   /* FAST START */
    fight_on(13); hurt(1,1); assert(lost());                                   /* HALF BLOOD */
    fight_on(15); hurt(0,1); hurt(0,1); hurt(0,1); assert(!lost()); hurt(0,1); assert(lost());
    assert(!lost_after(16,4*FPS) && lost_after(16,4*FPS+1));                   /* PRESSURE */
    fight_on(17); hurt(1,1); assert(lost());                                   /* PATIENT HUNTER, before 12 seconds */
    fight_on(17); elapsed = 12*FPS; hurt(1,1); assert(!lost());
    /* Asked before the hit: would this knockout miss the goal? Nothing changes. */
    fight_on(5); assert(challenge_ko_misses() && !dealt && !first_hit && enemy_hp == 100u<<16 && !objective_failed);
    challenge_ko_missed(); assert(lost());
    fight_on(5); hurt(0,85); assert(!challenge_ko_misses());
    fight_on(0); assert(!challenge_ko_misses());
    fight_on(6); assert(challenge_ko_misses()); elapsed = 16*FPS; assert(!challenge_ko_misses());
    fight_on(7); for (int i = 0; i < 9; i++) hurt(1,1);
    assert(!challenge_ko_misses()); hurt(1,1); assert(challenge_ko_misses());
    fight_on(8); assert(challenge_ko_misses()); hurt(0,1); assert(!challenge_ko_misses());
    fight_on(9); assert(!challenge_ko_misses());
    fight_on(17); assert(challenge_ko_misses());
    fight_on(15); hurt(0,1); assert(hits_left(THREE_HITS) == 2 && hits_left(SPEED) == -1);
    /* KNOCKOUT: under a quarter five seconds to finish him, or half his life back. */
    fight_on(9); hurt(1,75); challenge_frame(); assert(!knock_left);
    hurt(1,1); challenge_frame(); assert(knock_left == 5*FPS);
    for (int i = 1; i < 5*FPS; i++) challenge_frame();
    assert(life[1] == 24u<<16); challenge_frame(); assert(life[1] == 50u<<16 && !knock_left && !lost());
    hurt(1,30); challenge_frame(); assert(knock_left == 5*FPS); hurt(1,20); assert(!life[1] && !objective_failed);
    /* The second fight of a series too, with the first one's win kept. */
    choose(40); challenge_frame(); hurt(1,100);
    assert(!objective_failed && tasks[40].fights == 2);
}
static int hud_says(const char *words) {
    displayed = -1;
    challenge_hud();
    const char *at = strstr(status,"  ");
    return !strcmp(at ? at+2 : "",words);
}
/* MISSIONS 23-40: each goal kept, missed, and what the clock's line says. */
static void check_later_missions(void) {
    choose(63); run(15*FPS-1); assert(!meets_goal()); run(1); assert(meets_goal());             /* HARA KIRI */

    fight_on(22); run(10*FPS); assert(!lost() && hud_says("DMG 0"));           /* TRAINING DUMMY */
    hurt(1,25); run(3*FPS-1); assert(!lost() && hud_says("DMG 25")); hurt(1,25);
    assert(hud_says("FINISH")); run(5*FPS); assert(!lost());
    fight_on(22); hurt(1,49); run(3*FPS); assert(lost());

    assert(!lost_after(23,5*FPS) && lost_after(23,5*FPS+1));                   /* QUARTER LIFE */
    fight_on(23); assert(hud_says("CUT 5")); hurt(1,25); assert(hud_says("OK 5"));
    run(10*FPS-1); assert(!lost() && hud_says("CUT 5")); run(1); assert(lost());
    fight_on(23); hurt(1,75); run(20*FPS-1); assert(!lost()); hurt(1,25); assert(!objective_failed);

    fight_on(24); for (int i = 0; i < 7; i++) hurt(1,1);                       /* EIGHT BLOWS */
    assert(hud_says("LAND 1") && !challenge_ko_misses()); run(10*FPS-1); assert(!lost()); run(1); assert(lost());
    fight_on(24); for (int i = 0; i < 8; i++) hurt(1,1);
    run(20*FPS); assert(hud_says("FINISH") && !lost());

    assert(!lost_after(25,3*FPS) && lost_after(25,3*FPS+1));                   /* HURRIED HUNTER */
    fight_on(25); run(3*FPS-1); hurt(1,1); run(3*FPS); assert(!lost()); run(1); assert(lost());

    fight_on(26); assert(hud_says("")); hurt(0,1); assert(hud_says("HIT 3"));  /* REVENGER */
    run(3*FPS); assert(!lost()); hurt(1,1); assert(hud_says("")); run(5*FPS); assert(!lost());
    hurt(0,1); run(3*FPS+1); assert(lost());
    fight_on(26); hurt(0,1); run(2*FPS); hurt(0,1); run(FPS+1); assert(lost());

    fight_on(27); run(2*FPS); assert(!m.done && hud_says("STILL 1"));          /* FOSSIL FIGHT */
    challenge_buttons((uint16_t)~TMST_PAD_LEFT); challenge_buttons(0xffff); run(1); assert(hud_says("STILL 3"));
    assert(challenge_ko_misses()); run(3*FPS); assert(m.done && !challenge_ko_misses());
    hurt(0,1); assert(!lost());
    fight_on(27); hurt(0,1); assert(lost());

    fight_on(28); assert(hud_says("LAP 1")); run(5*FPS-1); hurt(1,50); assert(hud_says("KO 5"));  /* TIME TRIAL */
    run(5*FPS-1); assert(!challenge_ko_misses() && !lost()); run(1); assert(lost());

    fight_on(29); reeling = 1; hurt(1,10); hurt(1,10); run(9);                 /* COMBO CRUSHER */
    assert(hud_says("COMBO 2") && life[1] == 80u<<16 && !challenge_ko_misses());
    reeling = 0; run(1); assert(hud_says("") && life[1] == 100u<<16 && challenge_ko_misses());
    reeling = 1; for (int i = 0; i < 4; i++) hurt(1,10);
    reeling = 0; run(1); assert(life[1] == 60u<<16 && enemy_hp == life[1]);
    /* Two hits that would knock him out leave him 1 HP, the third may. */
    reeling = 1;
    for (int i = 0; i < 2; i++) { assert(challenge_ko_misses()); life[1] = 1u<<16; challenge_ko_missed(); challenge_health(); }
    assert(!objective_failed && m.combo == 2 && !challenge_ko_misses());
    reeling = 0; run(1); assert(life[1] == 60u<<16 && !lost());
    reeling = 1; hurt(1,30); hurt(1,20); hurt(1,10); assert(!life[1] && !objective_failed); reeling = 0;

    fight_on(30); run(20*FPS); assert(!lost() && hud_says("")); hurt(1,1);     /* TEN SECOND RUSH */
    assert(hud_says("KO 10")); run(10*FPS); assert(!lost() && !challenge_ko_misses()); run(1); assert(lost());

    fight_on(31); hurt(0,1); run(FPS); hurt(0,1); assert(!lost() && hud_says("DANGER"));          /* ONE MISTAKE */
    hurt(1,1); assert(hud_says("")); hurt(0,1); assert(!lost()); run(FPS+1); hurt(0,1); assert(lost());

    fight_on(32); hurt(1,80); assert(!lost() && hud_says("CPU 20") && !challenge_ko_misses());    /* CLEAN KO */
    hurt(1,20); assert(!objective_failed);
    fight_on(32); hurt(1,81); assert(lost());

    fight_on(33); for (int i = 0; i < 4; i++) hurt(0,1);                       /* BERSERKER HUNT */
    assert(hud_says("TAKE 1") && challenge_ko_misses()); hurt(0,1);
    assert(hud_says("FINISH") && !challenge_ko_misses());

    fight_on(34); assert(hud_says("NEED LP")); press(0); hurt(1,1); assert(hud_says("NEED RP"));  /* FOUR LIMBS */
    press(2); hurt(1,1); press(2); hurt(1,1); assert(hud_says("NEED RP")); press(1); hurt(1,1);
    assert(hud_says("NEED RK") && challenge_ko_misses()); press(3); assert(!challenge_ko_misses());
    hurt(1,1); assert(hud_says("FINISH"));

    fight_on(35); hurt(0,5); assert(life[1] == 100u<<16 && hud_says(""));      /* GUARDIAN ANGEL */
    hurt(1,50); hurt(0,5); assert(life[1] == 70u<<16 && enemy_hp == life[1] && dealt == 1 && hud_says("HEAL 20"));
    hurt(0,5); assert(life[1] == 90u<<16); hurt(0,5); assert(life[1] == 100u<<16);
    run(FPS); assert(hud_says("") && !lost());
    life[0] -= 5u<<16; life[1] = 0; challenge_health(); assert(!life[1] && !objective_failed);

    fight_on(36); hurt(1,20); hurt(1,19); hurt(1,20); assert(hud_says("LAND 1") && !challenge_ko_misses());  /* FULL POWER */
    hurt(1,22); assert(hud_says("FINISH") && !challenge_ko_misses());

    fight_on(37); assert(hud_says("OPEN 5")); hurt(1,1); run(5*FPS-1);         /* PERFECT OPENING */
    assert(hud_says("WAIT 5") && challenge_ko_misses() && !m.broken); run(5*FPS); assert(hud_says("OPEN 5"));
    hurt(1,1); assert(!lost()); run(5*FPS); hurt(1,1); assert(lost());

    fight_on(38); hurt(1,50); assert(hud_says("CPU 50%")); hurt(1,31); assert(hud_says("HOLD 10"));  /* NO MERCY */
    run(3*FPS); hurt(1,1); run(10*FPS-1); assert(challenge_ko_misses() && hud_says("HOLD 1"));
    run(1); assert(hud_says("FINISH") && !challenge_ko_misses());

    fight_on(39); for (int i = 0; i < 3; i++) hurt(1,1);                       /* FINAL CONTRACT */
    hurt(0,1); assert(hud_says("HITS 0")); for (int i = 0; i < 4; i++) hurt(1,1);
    assert(hud_says("SAFE 8")); run(5*FPS); assert(hud_says("SAFE 3") && challenge_ko_misses());
    run(3*FPS); assert(hud_says("KO 15") && !challenge_ko_misses());
    hurt(0,1); run(15*FPS); assert(!lost()); run(1); assert(lost());
    fight_on(39); for (int i = 0; i < 4; i++) hurt(1,1);                       /* one hit in the 8 seconds */
    run(8*FPS-1); assert(!lost()); hurt(0,1); assert(lost());
    /* No knockout before the last part: he stays up with 1 HP, those hits count too. */
    fight_on(39);
    for (int i = 0; i < 4; i++) { assert(challenge_ko_misses()); life[1] = 1u<<16; challenge_ko_missed(); challenge_health(); }
    assert(m.stage == 1 && !objective_failed); run(8*FPS); assert(!challenge_ko_misses());
    hurt(1,1); assert(!life[1] && !objective_failed);
}
static void check_hud_words(void) {
    load_icons();
    /* No place for the tall picture: the wide one. */
    fight_on(39); room_h = 88; assert(hud_says("HITS 0") && shown_w == STRIP && shown_h == 88);
    room_h = 56; assert(hud_says("HITS 0") && shown_w == STRIP && shown_h == 56);
    /* The PS2 effects beside Unknown's wolf: 32 lines are left. */
    room_h = 32;
    static const int widths[] = {256,192,128};
    for (int i = 0; i < 3; i++) { room_w = widths[i]; assert(hud_says("HITS 0") && shown_w == widths[i] && shown_h == 32); }
    room_w = 1024; room_h = 512; assert(hud_says("HITS 0") && shown_w == 2*SIDE);
    fight_on(6); elapsed = 15*FPS-1; assert(hud_says(""));                     /* EXACT FINISH */
    elapsed = 15*FPS; assert(hud_says("FINISH"));
    elapsed = 20*FPS; assert(hud_says("FINISH"));
    fight_on(12); assert(hud_says("HP 100"));                                  /* GREAT SISTER */
    hurt(0,94); assert(hud_says("HP 6") && !meets_goal());
    hurt(0,1); assert(hud_says("FINISH") && meets_goal());
    fight_on(13); hurt(0,50); assert(hud_says("HP 50%"));                      /* HALF BLOOD */
    hurt(0,1); assert(hud_says("ATTACK"));
    hurt(1,1); assert(hud_says("FINISH") && !lost());
}
static void check_result_choices(void) {
    /* A clear offers the next task, a loss or a missed goal the same one. */
    assert(finish(0,1) == CHALLENGE_NEXT && finish(0,0) == CHALLENGE_RETRY);
    choose(3);
    challenge_frame();
    life[0] = 50u<<16;
    challenge_health();
    assert(!challenge_finish(1,"a","Test A") && !passed && after == CHALLENGE_RETRY);
    /* Clamped at both ends, circle always leaves. */
    assert(finish(0,1) == CHALLENGE_NEXT);
    assert(!challenge_result_input(-1,0,0) && after == CHALLENGE_RETRY);
    assert(!challenge_result_input(-1,0,0) && after == CHALLENGE_RETRY);
    assert(challenge_result_input(0,0,1) == CHALLENGE_MENU);
    assert(challenge_result_input(0,1,0) == CHALLENGE_RETRY);
    challenge_result_input(1,0,0);
    assert(challenge_result_input(0,1,0) == CHALLENGE_NEXT);
    challenge_result_input(1,0,0);
    challenge_result_input(1,0,0);
    assert(challenge_result_input(0,1,0) == CHALLENGE_MENU);
    preview("workspace/challenge-choices.png",1);
    if (getenv("TMST_CHALLENGE_PREVIEW")) {
        elapsed = 754; displayed = -1; challenge_hud();
        assert(tmst_png_write("workspace/challenge-hud.png",pixels,STRIP,SIDE+LINE,STRIP));
    }
    assert(!challenge_next() && selection == 3 && mode == 0);
    /* The last of a category: NEXT is stepped over. */
    for (int category = 0; category < MODES; category++) {
        int last_task = task_id(category,mode_size(category)-1);
        assert(finish(last_task,1) == CHALLENGE_MENU);
        challenge_result_input(-1,0,0);
        assert(after == CHALLENGE_RETRY);
        challenge_result_input(1,0,0);
        assert(after == CHALLENGE_MENU);
        if (!category) preview("workspace/challenge-choices-last.png",1);
    }
    /* A duel whose fighter is missing (8, Lee) is stepped over: 7 goes on to 9, on its side select as P1. */
    assert(finish(CANON_BASE+6,1) == CHALLENGE_NEXT);
    challenge_roster(no_lee);
    side = 1;
    assert(challenge_next() && selection == CANON_BASE+8 && view == SIDES && !side);
    assert(challenge_menu(0,1,0) == 1);
    challenge_roster(release_lookup);
    /* RETRY after a series lost in its second fight: from the start again,
     * and a run of its own in the save. */
    choose(31);
    challenge_frame();
    life[0] = 42u<<16;
    challenge_health();
    assert(challenge_finish(1,"a","Test A") && clears == 1);
    life[0] = 100u<<16;
    challenge_frame();
    assert(life[0] == 54u<<16);
    int before = run_count;
    assert(!challenge_finish(0,"a","Test A") && after == CHALLENGE_RETRY);
    challenge_start();
    assert(selection == 31 && !elapsed && !clears);
    life[0] = 100u<<16;
    challenge_frame();
    assert(life[0] == 100u<<16);
    assert(!challenge_finish(0,"a","Test A") && run_count == before+2 && saved);
    challenge_roster(NULL);
}
static void play_catalogue(void) {
    challenge_roster(release_lookup);
    for (int category = 0; category < MODES; category++) {
        int ready = 0;
        for (int row = 0; row < mode_size(category); row++) {
            selection = task_id(category,row);
            if (!missing_fighter()) ready++;
        }
        assert(ready == (category == 1 ? 38 : 40));      /* GIRL POWER has Lili, KUNG FU NIGHT Feng */
    }
    selection = CANON_BASE+7;
    mode = CANON;
    view = LIST;
    challenge_roster(no_lee);
    assert(!challenge_menu(0,1,0) && view == LIST && !strcmp(missing_fighter(),"lee"));
    preview("workspace/challenge-locked.png",0);
    challenge_roster(lookup);
    assert(!missing_fighter() && !challenge_menu(0,1,0) && view == SIDES);
    assert(challenge_menu(0,1,0));
    challenge_menu(0,0,1);
    preview("workspace/challenge-unlocked.png",0);
    assert(TASKS == 160);
    challenge_roster(lookup);
    for (int i = 0; i < TASKS; i++) {
        const Task *task = tasks+i;
        assert(task->fights >= 1 && task->fights <= 5 && (task_mode(i) == 1 || task->fights == 1));
        assert(task->seconds[0] < task->seconds[1] && task->seconds[1] < task->seconds[2]);
        assert(task_id(task_mode(i),task_row(i)) == i);
        assert((task->player != NULL) == (task_mode(i) == CANON));
        if (task->player) {
            assert(strstr(task->goal," VS. ") && strchr(task->goal,'\n'));
            assert(lookup(task->player) >= 0 && strcmp(task->player,task->foes[0]));
        }
        choose(i);
        for (int j = 0; j < task->fights; j++) {
            const char *key = task->foes[j];
            assert(!!key == !!task->foes[0]);
            assert(challenge_opponent(99) == (key ? lookup(key) : 99));
            life[0] = life[1] = 100u<<16;
            challenge_frame();
            reach_goal(task);
            life[1] = 0;
            challenge_health();
            assert(challenge_finish(1,task->player ? task->player : "a","Test A") == (j+1 < task->fights));
            assert(passed);
        }
        assert(saved && clears == task->fights);
    }
    choose(CANON_BASE);
    preview("workspace/challenge-sides.png",0);
    challenge_menu(5,0,0);
    assert(challenge_side() && challenge_menu(0,1,0));
    challenge_start();
    challenge_frame();
    assert(!challenge_finish(1,"kuma","KUMA") && passed);
    assert(!strcmp(records[last].key,"kuma"));
    assert(!challenge_menu(-5,0,0) && !challenge_side());
    assert(!challenge_menu(5,0,0) && challenge_side());
    challenge_start(); life[0] = life[1] = 100u<<16; challenge_frame();
    assert(!challenge_finish(0,"kuma","KUMA") && !passed);
    assert(records[last].attempts == 2 && records[last].wins == 1);
    challenge_menu(0,0,1);
    preview("workspace/challenge-canon.png",0);
    choose(64);
    assert(challenge_opponent(-1) == lookup("angel"));
    challenge_roster(no_devil);
    assert(!challenge_menu(0,1,0) && !strcmp(missing_fighter(),"devil"));
    challenge_roster(lookup);
    challenge_menu(5,0,0);
    assert(selection == 79);
    challenge_menu(-5,0,0);
    assert(selection == 64);
    choose(118);
    assert(challenge_opponent(-1) == lookup("heihachi"));
    preview("workspace/challenge-boss-rush.png",0);
    choose(58);
    preview("workspace/challenge-gauntlet.png",0);
}
/* Every Mission has its own rival, stage and costume, all the
 * Gauntlets a stage and a costume for each rival; the Modifiers: check_modifiers(). */
static void check_missions(void) {
    static const int stages[] = {0,23,15,15,11,4};             /* by TMST_TSTAGE_* */
    for (int i = 0; i < TASKS; i++) {
        const Task *task = tasks+i;
        int stage, cat, number, kind;
        if (task_mode(i) >= 2) continue;
        selection = i; clears = 0;
        kind = challenge_stage(&stage);
        assert(kind && challenge_dress(&cat,&number) && !challenge_wear(&cat,&number));
        assert(stage >= 0 && stage < stages[kind]);
        for (; clears < task->fights; clears++) {
            assert(challenge_dress(&cat,&number) && number >= 1 && number <= 3 && cat != TMST_CAT_EXTRA);
            assert(cat == task->dress[clears].cat && number == task->dress[clears].number && task->foes[clears]);
        }
        assert(challenge_dress(&cat,&number) && number == task->dress[task->fights-1].number);   /* the last one's win */
        if (task_mode(i) == 0) for (int j = 0; j < i; j += CANON) assert(strcmp(task->foes[0],tasks[j].foes[0]));
    }
}
/* Every Modifier has its own rival, costume and stage. */
static void check_modifiers(void) {
    static const int stages[] = {0,23,15,15,11,4};
    for (int row = 0; row < PER_MODE; row++) {
        const Task *task = tasks+task_id(2,row);
        assert(task->foes[0] && !task->foes[1]);
        assert(task->dress[0].cat != TMST_CAT_EXTRA && task->dress[0].number >= 1 && task->dress[0].number <= 3);
        assert(task->at.kind && task->at.number >= 0 && task->at.number < stages[task->at.kind]);
    }
}
/* The LEGACY DUELS: both fighters, their clothes, a stage, times under the 40 second clock; no two titles or pairs the same. */
static void check_duels(const char *progress) {
    static const int stages[] = {0,23,15,15,11,4};
    for (int row = 0; row < CANON_COUNT; row++) {
        selection = task_id(CANON,row); clears = 0;
        const Task *task = tasks+selection;
        int stage, cat, number, kind = challenge_stage(&stage);
        assert(kind && stage >= 0 && stage < stages[kind] && task->rule == SPEED && task->fights == 1);
        assert(challenge_wear(&cat,&number) && cat != TMST_CAT_EXTRA && number >= 1 && number <= 3);
        assert(challenge_dress(&cat,&number) && cat != TMST_CAT_EXTRA && number >= 1 && number <= 3);
        assert(task->seconds[0] >= 8 && task->seconds[1] == task->seconds[0]+8 && task->seconds[2] == task->seconds[0]+20 && task->seconds[2] < 40);
        assert(challenge_level() == 3 && challenge_difficulty() == -1);
        assert(!strncmp(task->goal,row < 10 ? "TEKKEN 1\n" : row < 19 ? "TEKKEN 2\n" : row < 28 ? "TEKKEN 3\n" : "WHAT IF\n",8));
        for (int j = CANON_BASE; j < selection; j++) {
            assert(strcmp(task->title,tasks[j].title));
            assert(strcmp(task->player,tasks[j].player) || strcmp(task->foes[0],tasks[j].foes[0]));
        }
    }
    selection = 0;
    int cat, number;
    assert(!challenge_wear(&cat,&number));
    /* The former Canon Fights' lines stay in the save, count nowhere, and are no LEGACY DUEL's. */
    FILE *f = fopen(path,"wb");
    fputs("119 law 1 1 420 FOREST LAW\n120 kazuya 2 2 731 KAZUYA MISHIMA\n165 deviljin 1 1 919 DEVIL JIN\n"
          "166 paul 1 1 500 PAUL PHOENIX\n205 jun 1 1 550 JUN KAZAMA\n206 jun 1 1 550 JUN KAZAMA\n"
          "run 120 kazuya 731 1 2\nrun 166 paul 500 1 2\n",f);
    fclose(f);
    for (int again = 0; again < 2; again++) {
        challenge_open(progress);
        assert(count == 3 && records[0].task == 119 && records[1].task == CANON_BASE && records[2].task == TASKS-1);
        assert(run_count == 1 && runs[0].record == 1);
        assert(save());
        char text[1024] = {0};
        f = fopen(path,"rb");
        size_t n = fread(text,1,sizeof text-1,f);
        fclose(f);
        assert(n && strstr(text,"120 kazuya 2 2 731 KAZUYA MISHIMA\n") && strstr(text,"165 deviljin 1 1 919 DEVIL JIN\n"));
        assert(strstr(text,"run 120 kazuya 731 1 2\n") && strstr(text,"\n166 paul 1 1 500") && strstr(text,"\n205 jun 1 1 550"));
    }
}
/* The Gauntlets: four tiers of ten, a rule each, no two the same. */
static void check_gauntlets(void) {
    static const enum Rule rules[] = {SERIES,RELAY,SHRINK,RISING};
    static const char *const words[] = {FULL_HP,ONE_BAR,HP_DROPS,HARDER};
    for (int row = 0; row < PER_MODE; row++) {
        selection = task_id(1,row);
        const Task *task = tasks+selection;
        assert(task->fights >= 2 && task->fights <= (task->rule == SHRINK ? 4 : 5));
        assert(task->rule == rules[row/10] && !strcmp(strchr(task->goal,'\n')+1,words[row/10]));
        for (int j = 0; j < row; j++) {
            const Task *other = tasks+task_id(1,j);
            assert(strcmp(task->title,other->title) && strncmp(task->goal,other->goal,strcspn(task->goal,"\n")+1));
        }
        for (clears = 0; clears < task->fights; clears++)
            assert(challenge_level() == (task->rule == RISING ? 9-2*(task->fights-1-clears) : 3));
        assert(challenge_level() == (task->rule == RISING ? 9 : 3));
    }
    selection = clears = 0;
    assert(!challenge_level() && challenge_difficulty() == -1);
    selection = 62; assert(challenge_level() == 9 && challenge_difficulty() == 2);       /* TIME BOMB: HARD */
    selection = 65; assert(challenge_level() == 9 && challenge_difficulty() == 2);       /* DOUBLE DAMAGE: HARD */
}
/* Tier 2: the HP left at a win and what Team Battle gives back for it, never over the full bar. */
static void check_relay(void) {
    static const unsigned hp[][2] = {{1,26},{12,37},{13,32},{30,46},{40,52},{60,68},{70,76},{94,100},{100,100}};
    for (unsigned i = 0; i < sizeof hp/sizeof *hp; i++) {
        choose(task_id(1,10)); challenge_frame();
        assert(life[0] == 100u<<16);
        life[0] = hp[i][0]<<16; challenge_health();
        clears = 1; applied = 0; life[0] = life[1] = 100u<<16; challenge_frame();
        assert(life[0] == hp[i][1]<<16);
    }
}
/* The move of the press before; its frame before the hit, and the hit. */
static void strike(int button, unsigned record, unsigned points) {
    press(button); move = record; move_frame = 1; run(1); move_frame = 9; hurt(1,points);
}
static void check_no_repeats(void) {
    choose(5); challenge_frame(); assert(life[0] == 100u<<16);
    assert(hud_says("")); strike(0,7,10); assert(life[1] == 90u<<16 && hud_says("NOT LP"));
    strike(0,7,10); assert(life[1] == 90u<<16 && enemy_hp == life[1] && dealt == 1);      /* the same move again */
    strike(0,8,10); assert(life[1] == 90u<<16);                                       /* its string's next */
    strike(1,9,10); assert(life[1] == 80u<<16 && hud_says("NOT RP"));
    hurt(1,10); assert(life[1] == 70u<<16);                                           /* the move's second hit */
    press(0); hurt(1,10); assert(life[1] == 60u<<16 && hud_says("NOT RP"));           /* the next one pressed in it */
    strike(0,7,10); assert(life[1] == 50u<<16);
    press(0); move_frame = 1; run(1);                                                 /* a KO by a repeat: none */
    assert(challenge_ko_misses()); life[1] = 1u<<16; challenge_ko_missed(); challenge_health();
    assert(life[1] == 50u<<16 && !objective_failed);
    press(3); move = 11; assert(!challenge_ko_misses()); hurt(1,50); assert(!life[1] && !objective_failed);
    challenge_buttons(0xffff); challenge_buttons((uint16_t)~(TMST_PAD_SQUARE|TMST_PAD_TRIANGLE));
    choose(5); challenge_frame(); press(0); press(2); assert(pad.presses == 2);
    /* Two buttons at once are an attack of their own; the word has its place on the line. */
    pad.attack = 3; pad.presses++; move = 21; hurt(1,10); assert(life[1] == 90u<<16 && hud_says("NOT 1+2"));
    strike(0,22,10); assert(life[1] == 80u<<16);
    assert(art_text_width("99.9  NOT 1+2",62) <= STRIP-6);
}
static void check_thick_fur(void) {
    choose(11); challenge_frame(); assert(life[0] == 100u<<16);
    hurt(1,20); assert(life[1] == 90u<<16 && hud_says("HITS 1")); hurt(1,20); assert(life[1] == 80u<<16);
    hurt(0,1); assert(hud_says("HITS 0")); hurt(1,20); assert(life[1] == 70u<<16);
    assert(challenge_ko_misses()); hurt(1,20); assert(life[1] == 60u<<16 && !challenge_ko_misses());
    hurt(1,20); assert(life[1] == 40u<<16 && hud_says("OPEN"));                       /* the third: whole */
    hurt(1,10); assert(life[1] == 30u<<16 && !challenge_ko_misses());
    for (int i = 0; i < 4; i++) hurt(1,1);
    assert(life[1] == 26u<<16 && reps == 6);
    hurt(0,1); assert(hud_says("HITS 0") && challenge_ko_misses());                   /* his hit: thick again */
    hurt(1,4); assert(life[1] == 24u<<16 && hud_says("HITS 1")); hurt(1,4); hurt(1,4);
    assert(life[1] == 18u<<16 && hud_says("OPEN")); hurt(1,18); assert(!life[1] && !objective_failed);
    choose(11); challenge_frame(); assert(challenge_ko_misses());
    life[1] = 1u<<16; challenge_ko_missed(); challenge_health(); assert(!objective_failed && reps == 1);
}
static void check_time_bomb(void) {
    choose(62); challenge_frame(); assert(hud_says("YOU 10"));
    hurt(0,30); hurt(1,30); assert(life[0] == 100u<<16 && life[1] == 100u<<16);        /* hits take nothing */
    reeling = 0; run(1); reeling = 1; hurt(1,10); hurt(1,10); assert(!bomb_on_foe);
    reeling = 0; run(1); reeling = 1; hurt(1,10); hurt(1,10); assert(!bomb_on_foe);     /* two and two */
    run(5*FPS); assert(hud_says("YOU 5")); hurt(1,10); assert(hud_says("CPU 10") && life[1] == 100u<<16);
    hurt(1,10); run(FPS); assert(hud_says("CPU 9")); reeling = 0;
    my_reeling = 1; hurt(0,5); hurt(0,5); run(1); assert(bomb_on_foe); hurt(0,5); assert(hud_says("YOU 10"));
    my_reeling = 0; run(1); reeling = 1;
    for (int i = 0; i < 3; i++) { assert(challenge_ko_misses()); life[1] = 1u<<16; challenge_ko_missed(); }
    assert(life[1] == 100u<<16 && bomb_on_foe && !objective_failed); reeling = 0;       /* a KO: only a hit */
    run(FUSE-1); assert(life[1]); run(1); assert(!life[1] && life[0] == 100u<<16 && !objective_failed && meets_goal());
    choose(62); challenge_frame(); run(FUSE-2); assert(life[0]); run(1); assert(!life[0] && lost());
}
/* TIME BOMB: the rival's first hit goes on as LP, RP on his pad, till the third or the combo's end. */
static void check_rival_string(void) {
    uint16_t b;
    choose(62); challenge_frame(); assert(!challenge_rival_pad(&b) && b == 0xffff);
    my_reeling = 1; hurt(0,5); assert(challenge_rival_pad(&b) && b == 0x7fff);
    run(3); assert(challenge_rival_pad(&b) && b == 0xffff);
    run(4); assert(challenge_rival_pad(&b) && b == 0xefff);
    hurt(0,5); assert(challenge_rival_pad(&b)); hurt(0,5); assert(!challenge_rival_pad(&b) && b == 0xffff);
    my_reeling = 0; run(1); my_reeling = 1; hurt(0,5); assert(challenge_rival_pad(&b));
    my_reeling = 0; run(5); assert(!challenge_rival_pad(&b));                          /* dropped: the AI's again */
    choose(65); challenge_frame(); my_reeling = 1; hurt(0,5); assert(!challenge_rival_pad(&b)); my_reeling = 0;
}
/* MODIFIERS 28-40: the rules of the second half (2026-12-28). */
static void check_last_modifiers(void) {
    enum { LP = TMST_PAD_SQUARE, RP = TMST_PAD_TRIANGLE, LK = TMST_PAD_CROSS, RK = TMST_PAD_CIRCLE, ALL = LP|RP|LK|RK };
    choose(83); challenge_frame(); assert(hud_says("HALF"));                          /* DEATH WISH */
    hurt(1,20); assert(life[1] == 90u<<16); hurt(0,50); assert(hud_says(""));         /* half his HP: whole hits */
    hurt(1,20); assert(life[1] == 70u<<16); hurt(0,25); hurt(1,10); assert(life[1] == 60u<<16);
    hurt(0,1); assert(hud_says("DOUBLE")); hurt(1,20); assert(life[1] == 20u<<16);
    hurt(1,15); assert(life[1] == 1u<<16 && !objective_failed); hurt(1,1); assert(!life[1] && !objective_failed);

    choose(86);                                                                       /* NO BACKSTEP: only back, on either side */
    assert(challenge_buttons(0) == TMST_PAD_LEFT);
    on_right = 1; assert(challenge_buttons(0) == TMST_PAD_RIGHT); on_right = 0;

    static const struct { unsigned off; const char *word; } rules[] = {               /* CHAOS BATTLE */
        {RP|RK,"LEFT"}, {LP|RP,"KICK"}, {0,"REVERSE"}, {LP|LK,"RIGHT"}, {LK|RK,"PUNCH"}, {RP|RK,"LEFT"}};
    choose(95); challenge_frame();
    for (unsigned i = 0; i < sizeof rules/sizeof *rules; i++) for (int end = 0; end < 2; end++) {
        elapsed = (int)i*4*FPS+(end ? 4*FPS-1 : 0);
        assert((challenge_buttons(0) & ALL) == rules[i].off && hud_says(rules[i].word));
        uint16_t left = challenge_buttons((uint16_t)~TMST_PAD_LEFT);
        assert(!(left & (i == 2 ? TMST_PAD_RIGHT : TMST_PAD_LEFT)) && (left & (i == 2 ? TMST_PAD_LEFT : TMST_PAD_RIGHT)));
    }

    choose(98); challenge_frame(); assert(hud_says("") && !(challenge_buttons(0) & ALL)); /* BUTTON THIEF */
    hurt(0,1); assert(hud_says("NO LP") && (challenge_buttons(0) & ALL) == LP);
    hurt(0,1); assert(hud_says("KICKS") && (challenge_buttons(0) & ALL) == (LP|RP));
    for (int i = 0; i < 3; i++) hurt(0,1);
    assert(hud_says("ONLY RK") && (challenge_buttons(0) & ALL) == (LP|RP|LK));
    assert(!challenge_ko_misses() && m.stolen == 3);
    hurt(1,1); assert(hud_says("KICKS")); hurt(1,1); hurt(1,1); hurt(1,1); assert(hud_says("") && !lost());
    assert(challenge_buttons((uint16_t)~TMST_PAD_L1) & TMST_PAD_L1);

    live = 0; choose(101); challenge_frame(); assert(round_clock == 30*FPS);          /* TIME PENALTY, on the game's own clock */
    live = 1; run(FPS); assert(round_clock == 29*FPS && hud_says(""));
    hurt(0,1); run(1); assert(round_clock == 26*FPS-1 && hud_says("-3 SEC")); run(FPS); assert(round_clock == 25*FPS-1 && hud_says(""));
    endless = 1; run(6); assert(hud_says("LEFT 25") && round_clock == 25*FPS-1); endless = 0;
    run(25*FPS-7); assert(!lost()); run(1); assert(lost() && round_clock == 2);
    round_clock = 2400;

    live = 0; choose(104); challenge_frame(); press(0); press(1); run(2);             /* BLOOD PRICE: free before FIGHT */
    live = 1; run(2); assert(life[0] == 100u<<16);
    press(0); run(1); assert(life[0] == 98u<<16 && !taken); run(5); assert(life[0] == 98u<<16);
    hurt(1,10); assert(life[0] == 98u<<16 && life[1] == 90u<<16);                     /* a hit itself is free */
    challenge_buttons(0xffff); challenge_buttons((uint16_t)~(LP|RP)); run(1); assert(life[0] == 96u<<16);
    challenge_buttons((uint16_t)~(LP|RP)); run(5); assert(life[0] == 96u<<16);        /* held */
    assert(challenge_buttons((uint16_t)~TMST_PAD_L1) & TMST_PAD_L1);
    life[0] = 2u<<16; run(1); press(2); run(1); assert(life[0] == 1u<<16); press(2); run(1); assert(life[0] == 1u<<16);

    choose(107); challenge_frame(); assert(life[0] == 100u<<16 && !challenge_darkness());   /* NIGHTMARE */
    for (int cycle = 0; cycle < 2; cycle++) {
        elapsed = (6*cycle+3)*FPS; assert(!challenge_darkness());
        run(15); assert(challenge_darkness() == 28); run(30); assert(challenge_darkness() == 255);
        run(FPS); assert(challenge_darkness() == 255); paused = 1; assert(!challenge_darkness()); paused = 0;
        live = 0; assert(!challenge_darkness()); live = 1;
        run(FPS); assert(challenge_darkness() == 28); run(15); assert(!challenge_darkness());
    }
    elapsed = 4*FPS; hurt(1,10); assert(challenge_darkness() == 255 && !lost()); hurt(1,90); assert(!challenge_darkness());
    choose(77); challenge_frame(); elapsed = 4*FPS; assert(!challenge_darkness());

    choose(113); challenge_frame(); assert(hud_says("LIVES 2"));                      /* THE IMMORTAL */
    hurt(1,70); assert(life[1] == 30u<<16 && challenge_ko_misses() && !restored);
    life[1] = 1u<<16; challenge_ko_missed(); challenge_health();
    assert(life[1] == 100u<<16 && enemy_hp == life[1] && hud_says("LIVES 1") && !challenge_ko_misses() && !lost());
    hurt(1,100); assert(!life[1] && !objective_failed);

    choose(116); challenge_frame();                                                   /* POWER OUTAGE */
    for (int s = 0; s < 12; s++) {
        elapsed = s*FPS;
        assert((challenge_buttons(0) & ALL) == (s%6 >= 3 ? ALL : 0) && hud_says(s%6 >= 3 ? "WAIT" : ""));
    }

    choose(119); assert(challenge_level() == 9 && challenge_difficulty() == 1);       /* FINAL CURSE */
    challenge_frame(); assert(life[0] == 100u<<16 && hud_says("CURSE"));
    run(FPS); assert(life[0] == 95u<<16 && !taken); hurt(1,1); assert(hud_says("SAFE"));
    run(2*FPS-1); assert(life[0] == 95u<<16); run(FPS); assert(life[0] == 90u<<16 && hud_says("CURSE"));
    run(20*FPS); assert(life[0] == 1u<<16 && !lost());

    static const char *const words[] = {"DOUBLE","REVERSE","LIVES 2","CURSE","ONLY RK","-3 SEC"};        /* each fits the clock's line */
    for (unsigned i = 0; i < sizeof words/sizeof *words; i++) {
        char line[32];
        snprintf(line,sizeof line,"99.9  %s",words[i]);
        if (art_text_width(line,62) > STRIP-6) { printf("too wide: %s %d\n",line,art_text_width(line,62)); assert(0); }
    }
}
static void check_rules(void) {
    check_no_repeats();
    check_thick_fur();
    /* EXCELLENT WORKOUT: six hits in a row; one taken starts them over, not after the sixth. */
    fight_on(20); for (int i = 0; i < 5; i++) hurt(1,1);
    assert(hud_says("HITS 5") && !challenge_ko_misses() && reps == 5);
    hurt(0,1); assert(hud_says("HITS 0") && challenge_ko_misses() && !lost());
    for (int i = 0; i < 6; i++) hurt(1,1);
    assert(hud_says("FINISH")); hurt(0,1); assert(reps == 6);
    hurt(1,89); assert(!life[1] && !objective_failed);
    fight_on(20); hurt(1,100); assert(lost());
    check_time_bomb();
    check_rival_string();
    choose(65); challenge_frame(); life[0] -= 15u<<16; challenge_health();
    assert(life[0] == 70u<<16);
    choose(68); challenge_frame(); life[0] = 20u<<16; challenge_health(); hurt(1,18);  /* BERSERKER: his alone */
    assert(life[0] == 20u<<16 && life[1] == 82u<<16);
    life[0] = 100u<<16; challenge_frame(); hurt(0,10); assert(life[0] == 90u<<16);
    hurt(1,57); hurt(0,10); assert(life[0] == 80u<<16);                               /* at a quarter: not yet */
    hurt(1,1); hurt(0,10); assert(life[0] == 60u<<16);
    hurt(0,40); assert(life[0] == 1u<<16 && !objective_failed);
    choose(71); challenge_frame(); hurt(1,1); hurt(1,1); assert(life[1] == 92u<<16);  /* MOMENTUM: 2, then 4 */
    hurt(0,1); assert(life[0] == 97u<<16); hurt(0,1); assert(life[0] == 92u<<16);
    hurt(1,1); assert(life[1] == 89u<<16); hurt(0,1); assert(life[0] == 89u<<16);     /* each starts over */
    for (int i = 0; i < 5; i++) hurt(0,1);
    assert(life[0] == (89u-5-4-6-8-10-10)<<16);
    choose(77); challenge_frame(); assert((challenge_buttons(0)&0xf000) == 0xe000);
    check_last_modifiers();
    choose(110); run(2*FPS); assert(life[0] == 100u<<16 && hud_says(""));              /* WAR MACHINE: only close to him */
    gap = 1699; run(FPS); assert(life[0] == 90u<<16 && !taken && hud_says("HOT")); gap = -1699; run(FPS); assert(life[0] == 80u<<16);
    gap = 1700; run(FPS); assert(life[0] == 80u<<16 && hud_says("")); gap = 900; run(12*FPS); assert(life[0] == 1u<<16 && !lost());
    gap = 2100;
    choose(9); challenge_frame(); elapsed = 15*FPS+1; assert(!meets_goal());
    choose(12); challenge_frame(); life[0] -= 1u<<16; challenge_health(); assert(!meets_goal());
    choose(8); for (int i = 0; i < FPS; i++) challenge_frame();
    assert(life[0] == 90u<<16 && life[1] == 100u<<16);
    choose(14); challenge_frame(); assert(life[0] == 1u<<16 && life[1] == 100u<<16);
    hurt(1,20); assert(life[0] == 21u<<16 && life[1] == 80u<<16);
    life[1] -= 0x4000; challenge_health(); assert(life[0] == 22u<<16);
    hurt(0,12); hurt(1,1); assert(life[0] == 11u<<16); life[0] = 95u<<16; hurt(1,20); assert(life[0] == 100u<<16);
    choose(17); challenge_frame(); life[1] -= 20u<<16; challenge_health();
    for (int n = 0; n < 120; n++) challenge_frame();
    assert(life[1] == 81u<<16);
    for (int n = 0; n < 60; n++) challenge_frame();
    assert(life[1] == 96u<<16);
    choose(18); challenge_frame(); elapsed = 15*FPS-1; assert(!meets_goal());
    elapsed = 20*FPS; assert(meets_goal()); elapsed++; assert(!meets_goal());
    choose(20); for (int i = 0; i < 600; i++) challenge_frame();
    assert(life[0] == 75u<<16);
    choose(21); challenge_frame();
    for (int i = 0; i < 11; i++) { life[1] -= 1u<<16; challenge_health(); }
    assert(!meets_goal());
    choose(23); for (int i = 0; i < FPS; i++) challenge_frame();
    assert(life[0] == 85u<<16 && life[1] == life[0]);
    choose(26); challenge_frame(); life[1] -= 20u<<16; challenge_health(); assert(life[0] == 90u<<16);
    choose(29); challenge_frame(); life[1] = 32u<<16; elapsed = 8*FPS-1; challenge_frame();
    assert(life[0] == 32u<<16 && life[1] == 100u<<16);
    choose(32); challenge_frame(); life[1] -= 20u<<16; challenge_health(); assert(life[1] == 90u<<16);
    choose(35); challenge_frame(); assert(life[0] == 100u<<16 && life[1] == 100u<<16);
    hurt(0,10); assert(life[1] == 100u<<16);                                          /* never above his full life */
    hurt(1,40); assert(life[0] == 90u<<16 && life[1] == 60u<<16);
    hurt(0,15); assert(life[0] == 75u<<16 && life[1] == 75u<<16);
    life[0] -= 5u<<16; hurt(1,20); assert(life[0] == 70u<<16 && life[1] == 60u<<16);  /* both in one frame */
    life[0] -= 5u<<16; hurt(1,60); assert(!life[1] && !objective_failed);             /* a KO stays one */
    choose(38); assert(challenge_buttons(0) & TMST_PAD_SQUARE);
    choose(41); assert(!(challenge_buttons(0) & (TMST_PAD_SQUARE|TMST_PAD_CROSS)));
    choose(44); assert(challenge_buttons(TMST_PAD_LEFT) == TMST_PAD_RIGHT);
    choose(47); assert(!(challenge_buttons(0) & TMST_PAD_SQUARE));
    elapsed = 3*FPS; assert(!(challenge_buttons(0) & TMST_PAD_TRIANGLE));
    choose(50); assert((challenge_buttons(0) & 0xf000) == 0x6000);
    choose(53); assert((challenge_buttons(0) & 0xf000) == 0x9000);
    choose(56); challenge_frame(); elapsed = 6*FPS-1; challenge_frame(); assert(life[0] == 50u<<16);
    choose(59); assert((challenge_buttons(0) & 0xf000) == 0x6000);
    elapsed = 5*FPS; assert((challenge_buttons(0) & 0xf000) == 0x9000);
}
/* So many points in the save, each medal won by two fighters; the first just misses it. */
static void write_points(int n, const char *more) {
    FILE *f = fopen(path,"wb");
    assert(f);
    int t = 0;
    for (; n > 0; n -= 3, t++) {
        int medal = n >= 3 ? 0 : 3-n;               /* gold; the last one silver or bronze */
        fprintf(f,"%d law 2 1 %d FOREST LAW\n",disk_id(t),tasks[t].seconds[medal]*FPS+1);
        fprintf(f,"%d paul 2 1 %d PAUL PHOENIX\n",disk_id(t),tasks[t].seconds[medal]*FPS);
    }
    fprintf(f,"%d paul 3 1 %d PAUL PHOENIX\n",disk_id(t),tasks[t].seconds[2]*FPS+1);     /* won, no medal */
    fprintf(f,"%d paul 3 0 0 PAUL PHOENIX\n%s",disk_id(t+1),more);
    fclose(f);
}
static int off_stage(int kind, int stage) { return kind == TMST_TSTAGE_BONUS && stage != 2; }
static void check_rewards(const char *progress) {
    static const struct { int points; unsigned open; } steps[] = {{0,0},{39,0},{40,2},{79,2},{80,10},{119,10},{120,14},{159,14},{160,15},{3*(TASKS-2),15}};
    for (unsigned i = 0; i < sizeof steps/sizeof *steps; i++) {
        write_points(steps[i].points,"");
        challenge_open(progress);
        assert(points() == steps[i].points && opened == steps[i].open);
        for (int s = 0; s < 4; s++) assert(challenge_stage_open(s) == (int)(steps[i].open >> s & 1));
        challenge_open(progress);       /* written at once, the records whole */
        assert(opened == steps[i].open && count == 2*((steps[i].points+2)/3)+2);
    }
    write_points(3,"open 2\n");          /* opened once: stays, with fewer points too */
    challenge_open(progress);
    assert(points() == 3 && opened == 2);
    write_points(37,"");                 /* a gold medal won now: the fortieth */
    challenge_open(progress);
    choose(task_id(CANON,0));
    challenge_frame();
    life[1] = 0;
    challenge_health();
    assert(!opened && !challenge_finish(1,challenge_player(),"KAZUYA") && passed && points() == 40 && opened == 2 && saved);
    write_points(119,"");
    challenge_open(progress);
    challenge_stages(off_stage);
    mode = MODES;
    challenge_menu(0,1,0);
    assert(bests && !prizes);           /* no runs: BESTS, REWARDS, BESTS */
    challenge_menu(0,1,0);
    assert(prizes);
    preview("workspace/challenge-rewards119.png",0);
    challenge_menu(0,1,0);
    assert(bests && !prizes);
    challenge_stages(NULL);
}
int main(int argc, char **argv) {
    assert(argc == 2);
    if (tekken3_arcade_stages_dir()) {
        assert(art_font_capture());
        art_register_face("bryan",12,0);
    }
    challenge_open(argv[1]);
    assert(!loaded && !logo.px && !count);
    preview("workspace/challenge-home.png",0);
    assert(!loaded && logo.px);
    static const int shown[] = {0,2,1,CANON};
    for (int row = 0; row < MODES; row++) {
        int i = shown[row];
        assert(view == HOME && mode == i);
        assert(!challenge_menu(0,1,0) && view == LIST);
        for (int j = 0; j < mode_size(i); j++) {
            assert(selection == task_id(i,j));
            if (i == CANON) {
                assert(!challenge_menu(0,1,0) && view == SIDES && !challenge_side());
                assert(!challenge_menu(5,0,0) && challenge_side());
                assert(challenge_menu(0,1,0));
                assert(!challenge_menu(0,0,1) && view == LIST && !challenge_side());
            } else assert(challenge_menu(0,1,0));
            assert(!challenge_menu(1,0,0));
        }
        assert(!challenge_menu(0,0,1) && view == HOME);
        challenge_menu(1,0,0);
    }
    assert(!challenge_menu(0,1,0) && view == RECORDS);
    assert(!challenge_menu(0,0,1) && challenge_menu(0,0,1) == -1);
    choose(0);
    preview("workspace/challenge-list.png",0);
    assert(loaded);
    static uint32_t expected_icons[STRIP*SIDE], expected_medals[3][LARGE*LARGE];
    memcpy(expected_icons,icons,sizeof icons);
    memcpy(expected_medals,medals_px,sizeof medals_px);
    memset(icons,0,sizeof icons);
    loaded = 0;
    decode_medals();
    assert(loaded && !memcmp(expected_icons,icons,sizeof icons));
    assert(!memcmp(expected_medals,medals_px,sizeof medals_px));
    for (int t = 0; t < TASKS; t++) for (int m = 0; m < 3; m++) {
        int f = tasks[t].seconds[m]*60;
        assert(tier(t,f) == m && tier(t,f+1) == m+1);
    }
    life[0] = life[1] = 100u<<16;
    challenge_start();
    for (int i = 0; i < 601; i++) challenge_frame();
    challenge_hud();
    for (int i = 0; i < 3; i++)
        assert((pixels[32*STRIP+32+i*SIDE]>>24) == (i ? 255 : 128));
    assert(!challenge_finish(1,"a","Test A") && saved);
    challenge_start();
    challenge_frame();
    elapsed = 3000;
    assert(!challenge_finish(1,"a","Test A") && saved);
    assert(!challenge_finish(0,"b","Test B") && saved);
    challenge_open(argv[1]);
    assert(count == 2 && records[0].best == 601 && records[0].attempts == 2 && !records[1].wins);
    assert(run_count == 3 && runs[0].outcome == LOST && runs[1].frames == 3000 && runs[2].frames == 601);
    assert(runs[0].record == 1 && runs[1].record == 0);
    choose(1);
    for (int i = 0; i < 3; i++) {
        challenge_frame();
        assert(challenge_finish(1,"a","Test A") == (i < 2));
    }
    assert(records[2].best == 3 && count == 3);
    choose(2);
    challenge_frame();
    assert(life[0] == 10u<<16 && life[1] == life[0]);
    life[0] = 1u<<16;
    challenge_frame();
    assert(life[0] == 1u<<16);
    for (int t = 3; t <= 6; t += 3) {
        choose(t);
        challenge_frame();
        life[0] = (t == 3 ? 99u : 49u)<<16;
        challenge_health();
        assert(!challenge_finish(1,"a","Test A") && !passed);
        choose(t);
        challenge_frame();
        if (t == 6) life[0] = 50u<<16;
        challenge_health();
        assert(!challenge_finish(1,"bryan","BRYAN FURY") && passed);
    }
    preview("workspace/challenge-result.png",1);
    assert(run_count == 8 && runs[0].outcome == CLEARED && runs[1].outcome == MISSED);
    challenge_scroll(5);
    assert(first == 1 && cursor == 5);
    challenge_scroll(5);
    assert(first == 3 && cursor == 7);
    challenge_scroll(-1);
    assert(first == 3 && cursor == 6);
    challenge_scroll(-10);
    assert(!first && !cursor);
    view = RECORDS;
    challenge_menu(0,1,0);
    assert(bests && !cursor);
    /* One line a cleared challenge, the fastest fighter's; none for the ones only lost. */
    int cleared = list_bests();
    for (int i = 0; i < cleared; i++) {
        Run run = entry_at(i);
        const Record *r = records+run.record;
        assert(run.outcome == CLEARED && run.frames == r->best && r->wins);
        for (int j = 0; j < i; j++) assert(records[entry_at(j).record].task != r->task);
        for (int j = 0; j < count; j++) assert(records[j].task != r->task || !records[j].wins || records[j].best >= r->best);
    }
    for (int j = 0; j < count; j++) if (records[j].wins) {
        int found = 0;
        for (int i = 0; i < cleared; i++) found += records[entry_at(i).record].task == records[j].task;
        assert(found == 1);
    }
    preview("workspace/challenge-bests.png",0);
    challenge_menu(0,1,0);
    assert(prizes && !cursor);
    preview("workspace/challenge-rewards.png",0);
    challenge_scroll(1);
    assert(!cursor);
    challenge_menu(0,1,0);
    assert(!bests && !prizes && !cursor);
    challenge_home();
    assert(view == HOME && mode == 0);
    choose(31);
    challenge_frame();
    life[0] = 42u<<16;
    challenge_health();
    assert(challenge_finish(1,"a","Test A"));
    life[0] = 100u<<16;
    challenge_frame();
    assert(life[0] == 54u<<16);
    assert(!challenge_finish(0,"a","Test A") && !passed);
    choose(63);
    challenge_frame();
    assert(life[0] == 1u<<16 && life[1] == 100u<<16);
    choose(61);
    for (int i = 0; i < 4; i++) {
        life[0] = 100u<<16;
        challenge_frame();
        assert(life[0] == (100u-25*i)<<16);
        assert(challenge_finish(1,"a","Test A") == (i < 3));
    }
    choose(8);
    for (int i = 0; i < 60; i++) challenge_frame();
    assert(life[0] == 90u<<16);
    for (int i = 0; i < 3000; i++) challenge_frame();
    assert(life[0] == 1u<<16);
    check_selector_text();
    check_instant_loss();
    check_hud_words();
    check_later_missions();
    check_result_choices();
    play_catalogue();
    check_rules();
    check_missions();
    check_modifiers();
    check_gauntlets();
    check_relay();
    check_duels(argv[1]);
    check_rewards(argv[1]);
    /* A legacy aggregate must still be browsable, with no fabricated attempts. */
    FILE *old = fopen(path,"wb");
    assert(old);
    fputs("0 bryan 5 2 420 BRYAN FURY\n",old);
    fclose(old);
    challenge_open(argv[1]);
    mode = MODES;
    challenge_menu(0,1,0);
    assert(bests && !run_count && count == 1 && list_bests() == 1 && entry_at(0).frames == 420);
    choose(0);
    challenge_frame();
    elapsed = 600;
    assert(!challenge_finish(1,"bryan","BRYAN FURY") && saved);
    challenge_open(argv[1]);
    assert(run_count == 1 && records[0].attempts == 6 && records[0].best == 420);
    return 0;
}
