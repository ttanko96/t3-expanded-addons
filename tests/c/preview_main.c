/* tests/test_skins.py: src/skins/tmst_skins_preview.c built alone.
 *   preview <model> <tim> <tim start> <poses> <frame> <native> <exe> <w> <h> <out.raw> [yaw [acc|- [hands [mapping rgba anna]]]]
 * poses a .t3m (a Tekken 3 model's stance clip): posed by the game's routines in the sandbox
 * (tmst_mips.c, the exe its memory), frames 0..frame.
 * writes the picture (w x h ARGB, little endian) and prints the triangles drawn, the
 * opaque pixels, the frames and the springs. The sine table from SLUS_004.02 (0x8001E8C4:
 * file offset 0xE8C4 + 0x800). poses: an idle file (57 channels a frame) or a combat pack
 * (.jmv: its first move's chain, as src/skins/tmst_skins.c idle_chain). acc: the
 * costume's springs; hands: two digits 0..3; mapping, rgba: an Expanded skin pack (anna 1:
 * Anna's), then a fifth number: the triangles drawn from the skin's atlas. The frames up to <frame> are drawn in order,
 * so the springs swing as in the panel. */
#include "tmst_skins_preview.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint8_t *slurp(const char *path, size_t *size) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    uint8_t *b = n > 0 ? (uint8_t *)malloc((size_t)n) : NULL;
    if (b && fread(b, 1, (size_t)n, f) != (size_t)n) { free(b); b = NULL; }
    fclose(f);
    *size = b ? (size_t)n : 0;
    return b;
}
static uint8_t *g_exe; static size_t g_exe_size;
static uint32_t read_exe(uint32_t a, void *ctx) {
    (void)ctx;
    size_t o = (size_t)(a - 0x80010000u) + 0x800;
    if (a < 0x80010000u || o + 4 > g_exe_size) return 0;
    return (uint32_t)g_exe[o] | (uint32_t)g_exe[o + 1] << 8 | (uint32_t)g_exe[o + 2] << 16 | (uint32_t)g_exe[o + 3] << 24;
}
static TmstMips sandbox;
static uint32_t w32(const uint8_t *p) { return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24; }
enum { MAXF = 512 };
static uint16_t poses[MAXF][TMST_POSE_CHANNELS];
static uint16_t half_at(const uint8_t *p, size_t at) { return (uint16_t)(p[at] | p[at + 1] << 8); }
static int load_poses(const uint8_t *p, size_t size) {
    int frames = 0;
    if (size >= 32 && w32(p) == 0x314d554au) {                 /* a combat pack: the stance's chain */
        uint32_t n = w32(p + 12), r = w32(p + 28), i = w32(p + 16), guard = 0;
        while (i < n && guard++ < 16) {
            uint32_t rec = r + i * 56, clip = w32(p + rec);
            unsigned count = p[clip];
            for (unsigned f = 0; f < count && frames < MAXF; f++, frames++)
                for (int c = 0; c < TMST_POSE_CHANNELS; c++)
                    poses[frames][c] = half_at(p, clip + 8 + ((size_t)f * TMST_POSE_CHANNELS + (size_t)c) * 2);
            unsigned next = half_at(p, rec + 16);
            if (next < 8192) break;
            i = next - 8192;
        }
        return frames;
    }
    frames = (int)(size / (TMST_POSE_CHANNELS * 2));
    if (frames > MAXF) frames = MAXF;
    for (int f = 0; f < frames; f++)
        for (int c = 0; c < TMST_POSE_CHANNELS; c++) poses[f][c] = half_at(p, ((size_t)f * TMST_POSE_CHANNELS + (size_t)c) * 2);
    return frames;
}

int main(int argc, char **argv) {
    if (argc < 12 || (argc > 15 && argc != 18) || strcmp(argv[1], "preview")) {
        fprintf(stderr, "usage: preview model tim start poses frame native exe w h out [yaw [acc [hands [mapping rgba anna]]]]\n");
        return 2;
    }
    size_t ms, ts, ps, es, as = 0;
    uint8_t *model = slurp(argv[2], &ms), *tim = slurp(argv[3], &ts), *pp = slurp(argv[5], &ps), *exe = slurp(argv[8], &es);
    uint8_t *acc = argc >= 14 && strcmp(argv[13], "-") ? slurp(argv[13], &as) : NULL;
    if (!model || !tim || !pp || !exe || es < 0xE8C4 + 0x800 + TMST_SINE_BYTES) { fprintf(stderr, "unreadable\n"); return 1; }
    const uint8_t *sine = exe + 0xE8C4 + 0x800;
    int frame = atoi(argv[6]), native = atoi(argv[7]), w = atoi(argv[9]), h = atoi(argv[10]);
    size_t pl = strlen(argv[5]);
    int t3 = pl > 4 && !strcmp(argv[5] + pl - 4, ".t3m");
    g_exe = exe; g_exe_size = es; sandbox.read = read_exe;
    static TmstT3Pose t3p;
    int frames = t3 ? tmst_t3_chain_frames(pp, ps) : load_poses(pp, ps);
    if (!frames) return 1;
    if (t3 && !tmst_t3_chain_pose(&sandbox, pp, ps, 0, &t3p)) { fprintf(stderr, "t3: %s at %08x\n", sandbox.error, sandbox.error_pc); return 1; }
    TmstModel *m = tmst_model_load(model, ms, tim, ts, (size_t)atoi(argv[4]));
    if (!m) { fprintf(stderr, "model not loaded\n"); return 1; }
    if (argc >= 15 && strlen(argv[14]) >= 2) tmst_model_set_hands(m, argv[14][0] - '0', argv[14][1] - '0');
    TmstSkin *skin = argc == 18 ? tmst_skin_load(argv[15], argv[16], atoi(argv[17])) : NULL;
    if (argc == 18 && !skin) { fprintf(stderr, "skin not loaded\n"); return 1; }
    tmst_model_set_skin(m, skin);
    int springs = tmst_model_set_springs(m, acc, as);
    if (t3 && getenv("T3MODEL")) {
        int16_t blocks[4][8]; unsigned mask = 0, ms = (unsigned)atoi(getenv("T3MODEL"));
        for (unsigned i = 0; i < 4; i++) {
            uint32_t p = read_exe(0x8009623cu + ms * 24 + i * 4, NULL);
            for (unsigned k = 0; k < 8; k++) blocks[i][k] = (int16_t)(read_exe((p + k * 2) & ~3u, NULL) >> (((p + k * 2) & 2) * 8));
            if (p != 0x80095f48u) mask |= 1u << i;
        }
        springs = tmst_model_set_t3_springs(m, blocks, mask, (int)ms);
    }
    if (t3) tmst_model_frame_t3(m, &t3p, sine, argc >= 13 ? (float)atof(argv[12]) : 0.f);
    else tmst_model_frame(m, poses[0], native, sine, argc >= 13 ? (float)atof(argv[12]) : 0.f);
    uint32_t *argb = (uint32_t *)malloc((size_t)w * h * 4);
    int tris = 0, opaque = 0;
    for (int f = 0; f <= frame; f++) {
        if (t3) { tmst_t3_chain_pose(&sandbox, pp, ps, f % frames, &t3p); tris = tmst_model_render_t3(m, &t3p, sine, argb, w, h, 1.0f, 1); }
        else tris = tmst_model_render(m, poses[f % frames], native, sine, argb, w, h, 1.0f, 1);
    }
    for (int i = 0; i < w * h; i++) opaque += argb[i] >> 24 == 255;
    FILE *f = fopen(argv[11], "wb");
    if (f) { fwrite(argb, 4, (size_t)w * h, f); fclose(f); }
    if (skin) printf("%d %d %d %d %d\n", tris, opaque, frames, springs, tmst_skin_tiles_used(m));
    else printf("%d %d %d %d\n", tris, opaque, frames, springs);
    tmst_model_free(m);
    tmst_skin_free(skin);
    return 0;
}
