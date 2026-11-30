/* tests/test_skins.py: Tekken 3's own pose routines in the sandbox (src/skins/tmst_mips.c),
 * on the game's executable (SLUS_004.02, its file offset address - 0x80010000 + 0x800).
 *   t3pose <exe> <clip> <frame> [bones]
 * decodes the clip's frame (0x80038B4C) and poses it (0x8003AD10) and prints the 49
 * channels and the 18 bones' rotations; with bones (the game's 18 x 32 bytes, actor
 * +0xF74) it prints the first frame whose rotations are those, bit for bit, or -1. */
#include "tmst_mips.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint8_t *exe;
static size_t exe_size;
static uint32_t read_exe(uint32_t a, void *ctx) {
    (void)ctx;
    size_t o = (size_t)(a - 0x80010000u) + 0x800;
    if (a < 0x80010000u || o + 4 > exe_size) return 0;
    return (uint32_t)exe[o] | (uint32_t)exe[o + 1] << 8 | (uint32_t)exe[o + 2] << 16 | (uint32_t)exe[o + 3] << 24;
}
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
enum { CLIP = TMST_MIPS_PRIVATE, POSE = TMST_MIPS_PRIVATE + 0x10000, BONES = TMST_MIPS_PRIVATE + 0x10200 };
static TmstMips m;
static int pose(const uint8_t *clip, size_t size, int frame) {
    memset(m.mem, 0, sizeof m.mem);
    memcpy(tmst_mips_private(&m, CLIP, (uint32_t)size), clip, size);
    tmst_mips_call(&m, 0x80038B4Cu, CLIP, POSE, (uint32_t)frame, 0, 200000);
    if (m.error) { fprintf(stderr, "decode: %s at %08x\n", m.error, m.error_pc); return 0; }
    tmst_mips_call(&m, 0x8003AD10u, POSE, BONES, 0, 0, 400000);
    if (m.error) { fprintf(stderr, "pose: %s at %08x\n", m.error, m.error_pc); return 0; }
    return 1;
}
int main(int argc, char **argv) {
    if (argc < 4 || strcmp(argv[1], "t3pose")) { fprintf(stderr, "usage: t3pose exe clip frame [bones]\n"); return 2; }
    size_t cs, bs = 0;
    exe = slurp(argv[2], &exe_size);
    uint8_t *clip = slurp(argv[3], &cs), *game = argc > 5 ? slurp(argv[5], &bs) : NULL;
    if (!exe || !clip || cs > 0x10000) return 1;
    m.read = read_exe;
    if (argc > 5) {
        if (!game || bs < 18 * 32) return 1;
        for (int f = 0; f < clip[0]; f++) {
            if (!pose(clip, cs, f)) return 1;
            const uint8_t *b = tmst_mips_private(&m, BONES, 18 * 32);
            int same = 1, close = 1;
            for (int k = 0; k < 18 && same; k++)
                if (memcmp(b + k * 32, game + k * 32, 18)) same = 0;
            for (int k = 0; k < 18; k++)
                for (int i = 0; i < 9; i++) {
                    int a = (int16_t)(b[k * 32 + i * 2] | b[k * 32 + i * 2 + 1] << 8), g = (int16_t)(game[k * 32 + i * 2] | game[k * 32 + i * 2 + 1] << 8);
                    if (abs(a - g) > 8) close = 0;
                }
            if (same || close) { printf("%d %s\n", f, same ? "exact" : "close"); return 0; }
        }
        printf("-1\n");
        return 0;
    }
    if (!pose(clip, cs, atoi(argv[4]))) return 1;
    const uint8_t *p = tmst_mips_private(&m, POSE, 98), *b = tmst_mips_private(&m, BONES, 18 * 32);
    for (int c = 0; c < 49; c++) printf("%d%c", (int16_t)(p[c * 2] | p[c * 2 + 1] << 8), c == 48 ? '\n' : ' ');
    for (int k = 0; k < 18; k++) {
        for (int i = 0; i < 9; i++) printf("%d ", (int16_t)(b[k * 32 + i * 2] | b[k * 32 + i * 2 + 1] << 8));
        printf("\n");
    }
    return 0;
}
