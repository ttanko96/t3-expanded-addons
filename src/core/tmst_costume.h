/* TMST core: the fighters' models, asked by the Expanded and answered by our
 * mods (Tournament Mode's opponents, the Skin Selector's picks).
 *
 * The Expanded asks src/tekken3_native_moves.c which TTT1 model a native is
 * drawn by (tekken3_native_model_variant, from tekken3_ttt1_mod.c: -1 or a
 * variant without its file keeps the PS1 model), which one the CPU drew
 * (tekken3_cpu_native_variant: the arena) and which costume a CPU guest
 * wears (tekken3_cpu_guest_costume). One source may wrap a symbol: the core
 * wraps the three and asks each hook, in the order added, until one answers.
 * A hook returns TMST_MODEL_PASS to let the next one (at the end the
 * Expanded) answer; any other value is the answer (-1 included: the PS1
 * model, the game's costume). Without the three (TMST_HAS_CPU_COSTUME) no
 * hook is asked. */
#ifndef TMST_COSTUME_H
#define TMST_COSTUME_H
#ifdef __cplusplus
extern "C" {
#endif

enum { TMST_MODEL_PASS = -2 };
enum { TMST_MODEL_NATIVE,       /* tekken3_native_model_variant(slot, id, costume) */
       TMST_MODEL_CPU_NATIVE,   /* tekken3_cpu_native_variant(slot, id, costume) */
       TMST_MODEL_CPU_GUEST };  /* tekken3_cpu_guest_costume(slot, id, have) */
typedef int (*TmstModelHook)(int kind, unsigned slot, unsigned id, unsigned value);
/* Up to 4 hooks. Returns 0 when there is no room. */
int tmst_costume_add_hook(TmstModelHook hook);
/* Nonzero when the build has the three (the hooks are asked). */
int tmst_costume_hooked(void);

#ifdef __cplusplus
}
#endif
#endif
