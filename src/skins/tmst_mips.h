/* tmst.ui.skin-selector: a sandboxed R3000 + GTE interpreter, for running a
 * few of Tekken 3's own routines on data of our own (F4c, the user's request
 * 2026-11-30: the Tekken 3 models in their own stance): the motion clip's
 * decoder (0x80038B4C, its keyframe curves 0x800387C8), the pose's bones and
 * the limbs' IK (0x8003AD10: 0x8003A338, 0x8003B5B8, 0x8003B9B4, 0x8003BA28,
 * 0x8003BCA8, 0x80081CD8, 0x80082288). Bit for bit as the game, without
 * porting the hand-tuned IK by hand.
 *
 * Memory: a private window (TMST_MIPS_PRIVATE, its size TMST_MIPS_PRIVATE_SIZE:
 * the stack, the clip, the outputs) and the scratchpad (0x1F800000, 1 KB) are
 * ours, read and written; everything else is read only, a word at a time,
 * through `read` (the game's RAM at run time, its executable in the tests).
 * A write outside ours stops the run. Only the instructions those routines
 * use are known (the integer set, mult / div, the GTE moves, MVMVA, GPF);
 * anything else stops it. Built and tested alone. */
#ifndef TMST_MIPS_H
#define TMST_MIPS_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

enum { TMST_MIPS_PRIVATE = 0x80300000u, TMST_MIPS_PRIVATE_SIZE = 0x20000u };
typedef uint32_t (*TmstMipsRead)(uint32_t address, void *ctx);
typedef struct {
    uint32_t r[32], hi, lo, pc;
    int32_t cop2d[32], cop2c[32];
    uint8_t mem[TMST_MIPS_PRIVATE_SIZE];
    uint8_t scratch[1024];
    TmstMipsRead read;
    void *ctx;
    const char *error;               /* why the last run stopped, NULL fine */
    uint32_t error_pc;
} TmstMips;

/* Calls the routine at `pc` with a0..a3, the stack at the top of the
 * private window; runs until it returns. Returns v0, sets m->error on a
 * stop (an unknown instruction, a write outside ours, too many steps). */
uint32_t tmst_mips_call(TmstMips *m, uint32_t pc, uint32_t a0, uint32_t a1, uint32_t a2, uint32_t a3, unsigned max_steps);
/* The private window's bytes (NULL outside it). */
uint8_t *tmst_mips_private(TmstMips *m, uint32_t address, uint32_t size);

/* ---- Tekken 3's own pose of a motion clip (measured 2026-11-30: the bones
 * bit for bit as the game's for a native, before the Expanded turns them to a
 * TTT1 model's bases) ----
 * A clip (a motion bank's, src/skins tools/t3_models.py): u16 its frames (low
 * byte) and channel 0's kind (high byte), 48 kinds more, then the channels'
 * halfwords; 49 channels: 0..2 the root's position, 3..14 the four limbs' IK
 * targets, 15..18 their twists, 19..48 ten bones' angles. */
typedef struct {
    int16_t r[18][9];                /* the bones' local rotations (4096 = 1), the game's bones */
    int16_t root[3];                 /* the root's position (channels 0..2; y down) */
} TmstT3Pose;
/* The clip's frames, 0 not a clip; its size in bytes (or 0 when cut short). */
int tmst_t3_frames(const uint8_t *clip, size_t size, size_t *bytes);
/* The clip's frame posed (0x80038B4C, 0x8003AD10); 1 done. */
int tmst_t3_pose(TmstMips *m, const uint8_t *clip, size_t size, int frame, TmstT3Pose *out);
/* A stance of clips one after another (tools/t3_models.py .t3m: Eddy's three):
 * their frames together, 0 none; frame k of the whole posed. */
int tmst_t3_chain_frames(const uint8_t *chain, size_t size);
int tmst_t3_chain_pose(TmstMips *m, const uint8_t *chain, size_t size, int frame, TmstT3Pose *out);

#ifdef __cplusplus
}
#endif
#endif
