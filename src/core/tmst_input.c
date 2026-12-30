/* TMST core: our pad filters, chained in front of the Expanded's (tmst_input.h). */
#include "tmst_input.h"

enum { MAX_FILTERS = 6 };
static TmstInputFilter filters[MAX_FILTERS];
static int orders[MAX_FILTERS];
static int count;
static TmstInputFilter last;
void tmst_input_set_last(TmstInputFilter f) { last = f; }

int tmst_input_add_filter_at(TmstInputFilter f, int order) {
    for (int i = 0; i < count; i++) if (filters[i] == f) return 1;
    if (!f || count >= MAX_FILTERS) return 0;
    int at = count;
    while (at > 0 && orders[at - 1] > order) { filters[at] = filters[at - 1]; orders[at] = orders[at - 1]; at--; }
    filters[at] = f; orders[at] = order; count++;
    return 1;
}
int tmst_input_add_filter(TmstInputFilter f) { return tmst_input_add_filter_at(f, TMST_INPUT_ORDER_DEFAULT); }

extern uint16_t __tmst_chain_tekken3_outfits_input(int player, uint16_t buttons);
#ifdef TMST_BRIDGE_tekken3_outfits_input
extern uint16_t __real_tekken3_outfits_input(int player, uint16_t buttons);
uint16_t __tmst_chain_tekken3_outfits_input(int player, uint16_t buttons) {
    return __real_tekken3_outfits_input(player, buttons);
}
#endif

uint16_t __wrap_tekken3_outfits_input(int player, uint16_t buttons) {
    for (int i = 0; i < count; i++) buttons = filters[i](player, buttons);
    buttons = __tmst_chain_tekken3_outfits_input(player, buttons);
    return last ? last(player, buttons) : buttons;
}

uint16_t tmst_input_run(int player, uint16_t buttons) { return __wrap_tekken3_outfits_input(player, buttons); }
