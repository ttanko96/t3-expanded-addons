/* TMST core: the fighters' models (tmst_costume.h). */
#include "tmst_costume.h"

enum { MAX_HOOKS = 4 };
static TmstModelHook hooks[MAX_HOOKS];
static int count;

int tmst_costume_add_hook(TmstModelHook hook) {
    for (int i = 0; i < count; i++) if (hooks[i] == hook) return 1;
    if (!hook || count >= MAX_HOOKS) return 0;
    hooks[count++] = hook;
    return 1;
}
static int ask(int kind, unsigned slot, unsigned id, unsigned value) {
    for (int i = 0; i < count; i++) {
        int v = hooks[i](kind, slot, id, value);
        if (v != TMST_MODEL_PASS) return v;
    }
    return TMST_MODEL_PASS;
}

#if TMST_HAS_CPU_COSTUME
int tmst_costume_hooked(void) { return 1; }
extern int __real_tekken3_native_model_variant(unsigned slot, unsigned id, unsigned costume);
int __wrap_tekken3_native_model_variant(unsigned slot, unsigned id, unsigned costume) {
    int v = ask(TMST_MODEL_NATIVE, slot, id, costume);
    return v != TMST_MODEL_PASS ? v : __real_tekken3_native_model_variant(slot, id, costume);
}
extern int __real_tekken3_cpu_native_variant(unsigned slot, unsigned id, unsigned costume);
int __wrap_tekken3_cpu_native_variant(unsigned slot, unsigned id, unsigned costume) {
    int v = ask(TMST_MODEL_CPU_NATIVE, slot, id, costume);
    return v != TMST_MODEL_PASS ? v : __real_tekken3_cpu_native_variant(slot, id, costume);
}
extern int __real_tekken3_cpu_guest_costume(unsigned slot, unsigned id, unsigned have);
int __wrap_tekken3_cpu_guest_costume(unsigned slot, unsigned id, unsigned have) {
    int v = ask(TMST_MODEL_CPU_GUEST, slot, id, have);
    return v != TMST_MODEL_PASS ? v : __real_tekken3_cpu_guest_costume(slot, id, have);
}
#else
int tmst_costume_hooked(void) { (void)ask; return 0; }
#endif
