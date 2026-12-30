/* Windows CPU microbenchmark. Game memory and presentation are stubbed.
 * Each process visits the same HD roster and reads only temporary saves. */
#include "tmst_tournament_art.c"
#define main challenge_regression_main
#include "challenge_main.c"
#undef main

static double ms(void) {
    LARGE_INTEGER tick, freq;
    QueryPerformanceFrequency(&freq);
    QueryPerformanceCounter(&tick);
    return 1000.0*tick.QuadPart/freq.QuadPart;
}
static size_t face_bytes(void) {
    size_t n = 0;
    for (int i = 0; i < face_count; ++i) {
        const ArtImage *ims[] = {&faces[i].icon,&faces[i].portrait,&faces[i].hd_icon,&faces[i].hd_portrait};
        for (int j = 0; j < 4; ++j) if (ims[j]->px) n += 4*ims[j]->w*ims[j]->h;
    }
    return n;
}
static unsigned checksum(void) {
    unsigned v = 0;
    for (int i = 0; i < ART_W*ART_H; i++) v = v*31u+art_canvas[i];
    return v;
}
static const char *stock[] = {"paul","law","lei","king","yoshimitsu","nina","hwoarang","xiaoyu",
    "eddy","jin","julia","kuma","bryan","heihachi","ogre","mokujin","gunjack","gon","anna","drb","trueogre"};
static void roster(int argc, char **argv) {
    for (int i = 0; i < 21; i++) art_register_face(stock[i],i,0);
    for (int i = 2; i < argc; i++) art_register_face(argv[i]+1,-1,argv[i][0]=='1');
}
static void pack(const char *dest, const char *source, const void *a, size_t na, const void *b, size_t nb) {
    struct stat st;
    assert(stat(source,&st) == 0);
    uint32_t header[] = {0x31434854u,(uint32_t)st.st_size};
    FILE *f = fopen(dest,"wb");
    assert(f && fwrite(header,1,sizeof header,f) == sizeof header && fwrite(a,1,na,f) == na);
    if (nb) assert(fwrite(b,1,nb,f) == nb);
    assert(!fclose(f));
}
static void prepare_assets(void) {
    decode_medals();
    assert(loaded);
    pack("data/challenge/medals.t3c","data/challenge/medals.png",icons,sizeof icons,medals_px,sizeof medals_px);
    ArtImage src;
    assert(tmst_png_read("data/photo/t3e_logo.png",&src.px,&src.w,&src.h));
    int sx = (src.w<<16)/LOGO_SIDE, sy = (src.h<<16)/LOGO_SIDE;
    static uint32_t out[LOGO_SIDE*LOGO_SIDE];
    for (int y = 0; y < LOGO_SIDE; y++) for (int x = 0; x < LOGO_SIDE; x++)
        out[y*LOGO_SIDE+x] = sample(&src,x*sx+sx/2-32768,y*sy+sy/2-32768);
    free(src.px);
    pack("data/challenge/logo.t3c","data/photo/t3e_logo.png",out,sizeof out,NULL,0);
}
int main(int argc, char **argv) {
    assert(argc >= 2 && getenv("TMST_TEST_HUD"));
    if (!strcmp(argv[1],"--pack")) { prepare_assets(); return 0; }
    double t = ms();
    challenge_open(argv[1]);
    double opened = ms();
    roster(argc,argv);
    double rostered = ms();
    assert(art_font_capture());
    challenge_draw(0);
    double home = ms();
    unsigned hash = checksum();
    printf("open_ms=%.4f faces_ms=%.4f home_ms=%.4f first_ms=%.4f face_bytes=%zu home_hash=%u ",
           opened-t,rostered-opened,home-rostered,home-t,face_bytes(),hash);
    assert(!face_bytes());
    challenge_menu(0,1,0);
    t = ms();
    challenge_draw(0);
    double list = ms();
    hash = checksum();
    printf("first_list_ms=%.4f list_hash=%u ",list-t,hash);
    t = ms();
    for (int i = 0; i < 80; i++) { challenge_menu(1,0,0); challenge_draw(0); }
    printf("scroll_ms=%.4f ",(ms()-t)/80);
    count = 21;
    for (int i = 0; i < count; i++) {
        records[i] = (Record){.task=i,.attempts=4,.wins=2,.best=540};
        strcpy(records[i].key,stock[i]); strcpy(records[i].name,stock[i]);
    }
    view = RECORDS; bests = 1;
    t = ms();
    challenge_draw(0);
    double results = ms();
    hash = checksum();
    printf("first_result_ms=%.4f result_hash=%u ",results-t,hash);
    printf("result_face_bytes=%zu ",face_bytes());
    t = ms();
    for (int i = 0; i < 80; i++) { challenge_scroll(i%40 < 20 ? 1 : -1); challenge_draw(0); }
    printf("results_ms=%.4f ",(ms()-t)/80);
    challenge_start();
    t = ms();
    for (elapsed = 0; elapsed < 6000; elapsed++) challenge_hud();
    printf("hud_frame_us=%.4f\n",(ms()-t)*1000/6000);
    return 0;
}
