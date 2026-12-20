/* tests/test_skins.py: src/skins/tmst_skins_rows.c built alone.
 *   rows <id> <guest> <third> <rp> <variants> <guest_files> <start_busy> [same]
 * same: five digits, 1 + the earlier variant each variant's files are (0 none);
 * extras: skin:button pairs ("0:4000,3:8000"), the fighter's skins; skin:button:card
 * an add-on's card ("-1:4000:3", its gallery index 3);
 * an argument L:<variants> ("L:567"): the Legacy Costume Pack's costumes, each its variant.
 * prints one line per row: label button costume variant. */
#include "tmst_skins_rows.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv) {
    const char *legacy = NULL;
    if (argc >= 10 && !strncmp(argv[argc - 1], "L:", 2)) legacy = argv[--argc] + 2;
    if (argc >= 9 && argc <= 11 && !strcmp(argv[1], "rows")) {
        TmstSkinFacts f;
        memset(&f, 0, sizeof f);
        f.id = (unsigned)atoi(argv[2]); f.guest = atoi(argv[3]); f.third_unlocked = atoi(argv[4]);
        f.rp_model = atoi(argv[5]); f.variants = (unsigned)strtoul(argv[6], NULL, 0);
        f.guest_files = (unsigned)strtoul(argv[7], NULL, 0); f.start_busy = atoi(argv[8]);
        f.dr = getenv("TMST_DR") && *getenv("TMST_DR") == '1';    /* a DR character's */
        for (int v = 0; argc >= 10 && v < 5 && argv[9][v]; v++) f.same[v] = (unsigned char)(argv[9][v] - '0');
        for (const char *p = argc == 11 ? argv[10] : ""; *p && f.extras < TMST_SKIN_EXTRAS_MAX;) {
            int skin, card = -1; unsigned button, used = 0, more = 0;
            if (sscanf(p, "%d:%x%n", &skin, &button, &used) != 2) break;
            p += used;
            if (*p == ':' && sscanf(p, ":%d%n", &card, &more) == 1) p += more;
            f.extra_skin[f.extras] = skin; f.extra_card[f.extras] = card; f.extra_button[f.extras++] = (uint16_t)button;
            if (*p == ',') p++;
        }
        for (const char *p = legacy; p && *p && f.legacies < TMST_SKIN_LEGACY_MAX; p++) f.legacy_variant[f.legacies++] = *p - '0';
        TmstSkinRow rows[TMST_SKIN_ROWS_MAX];
        int n = tmst_skin_rows(&f, rows, TMST_SKIN_ROWS_MAX);
        /* TMST_RANDOM=<draws>: instead of the rows, RANDOM's row of each draw 0..draws-1 */
        const char *draws = getenv("TMST_RANDOM");
        /* TMST_CPU=ttt|t3 (with TMST_RANDOM): a Team Battle's CPU member's row instead, fill: the Random fill's, cards: RANDOM's with the add-ons' cards; TMST_COSTUME the place's */
        const char *cpu = getenv("TMST_CPU"), *place = getenv("TMST_COSTUME");
        for (unsigned d = 0; draws && d < (unsigned)atoi(draws); d++) {
            int i = cpu && !strcmp(cpu, "fill") ? tmst_skin_fill_row(rows, n, f.id, place ? (unsigned)atoi(place) : 0, d)
                  : cpu && *cpu && strcmp(cpu, "cards") ? tmst_skin_cpu_row(rows, n, !strcmp(cpu, "ttt"), f.id, place ? (unsigned)atoi(place) : 0, d)
                                : tmst_skin_random_row(rows, n, cpu && !strcmp(cpu, "cards"), d);
            char label[16] = "-";
            if (i >= 0) tmst_skin_row_label(&rows[i], label, sizeof label);
            printf("%s\n", label);
        }
        for (int i = 0; !draws && i < n; i++) {
            char label[16];
            tmst_skin_row_label(&rows[i], label, sizeof label);
            printf("%s %04X %u %d %d %d\n", label, rows[i].button, rows[i].costume, rows[i].variant, rows[i].skin, rows[i].card);
        }
        return 0;
    }
    if (argc == 6 && !strcmp(argv[1], "packs")) {   /* packs <game dir/> <key> <costume> <folder>: is the installed costume the pack's */
        printf("%d\n", tmst_skin_pack_installed(argv[2], argv[3], (unsigned)atoi(argv[4]), argv[5]));
        return 0;
    }
    fprintf(stderr, "usage: rows id guest third rp variants guest_files start_busy\n");
    return 2;
}
