/* tmst.ui.skin-selector: the COSTUME panel's 3D preview (tmst_skins_preview.h).
 * The prototype it follows: docs/handoffs/test-scripts/skins/f4/render.py. */
#include "tmst_skins_preview.h"
#include "gpu_hd_texture_match.h"      /* the Expanded's skin matching (psxrecomp/runtime/include) */
#include "tekken3_anna_skin_match.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { VW = 1024, VH = 512, SLOTS = 128, MAX_ROWS = 32, MAX_LIST = 256, MAX_TAIL = 256, MAX_OFFS = 5 * MAX_ROWS + 1,
       MAX_TRIS = 512, BONES = 6, BAND_X = 384, PAL_Y = 504 };

typedef struct { float R[9], T[3]; int done; } Xf;
struct TmstModel {
    uint8_t *m; size_t n; int rows;
    int hand[2];                         /* each hand's step, 0 open .. 3 fist (tmst_model_set_hands) */
    int swings[BONES]; int16_t acc[BONES][12];   /* bones 18..23's springs (.acc), tmst_model_set_springs */
    int own_parent[2];                   /* the bones 22 and 23 hang from (rows 25, 26 on their own bone, B199) */
    int acc_started[BONES], tip_started[BONES];
    Xf acc_last[BONES]; float acc_tip[BONES][3]; /* each spring's last world transform and smoothed tip */
    uint32_t offs[MAX_OFFS]; int noffs;
    uint16_t *vram;
    float cx, cy, cz, sx, sy;            /* the frame: the centre, the spans with a margin */
    float scale, xscale; int framed;     /* the drawing's scales (y, x), set per render */
    float yaw_c, yaw_s;                  /* the turn about the vertical (tmst_model_frame) */
    TmstSkin *skin;                      /* an Expanded skin over its textures (tmst_model_set_skin), borrowed */
    int skinned;                         /* the triangles the skin textured, the last drawing */
    int t3;                              /* posed by its own Tekken 3 stance (tmst_model_frame_t3) */
    int own_t3;                          /* a Tekken 3 model of its own, in whatever stance (tmst_model_frame's native) */
    int t3_slot;                         /* its slot in the game's tables (ID * 2 + costume), -1 none */
};
/* An Expanded skin pack (F5): its tiles (mapping.bin) and its atlas (<name>.rgba). */
struct TmstSkin {
    HdTextureMap map;
    uint8_t *rgba; uint32_t w, h;
    int anna;
};
typedef struct { float v[3]; int ok; } Pt;

static uint32_t u32(const uint8_t *p) { return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24; }
static uint16_t u16(const uint8_t *p) { return (uint16_t)(p[0] | p[1] << 8); }
static int16_t s16(const uint8_t *p) { return (int16_t)u16(p); }
static int32_t word(const TmstModel *m, int r, int k) {
    size_t at = 24 + (size_t)r * 56 + (size_t)k * 4;
    return r >= 0 && r < m->rows && at + 4 <= m->n ? (int32_t)u32(m->m + at) : 0;
}

/* ---- blocks: a row's words 0, 1, 2, 12, 13 point at them; one ends where the next begins ---- */
static int cmp_u32(const void *a, const void *b) {
    uint32_t x = *(const uint32_t *)a, y = *(const uint32_t *)b;
    return x < y ? -1 : x > y;
}
static void offsets(TmstModel *m) {
    static const int ks[5] = {0, 1, 2, 12, 13};
    m->noffs = 0;
    for (int r = 0; r < m->rows; r++)
        for (int i = 0; i < 5; i++) {
            int32_t w = word(m, r, ks[i]);
            if (w <= 2 || (size_t)w >= m->n) continue;
            int seen = 0;
            for (int j = 0; j < m->noffs; j++) if (m->offs[j] == (uint32_t)w) seen = 1;
            if (!seen && m->noffs < MAX_OFFS - 1) m->offs[m->noffs++] = (uint32_t)w;
        }
    qsort(m->offs, (size_t)m->noffs, sizeof m->offs[0], cmp_u32);
    m->offs[m->noffs++] = (uint32_t)m->n;
}
static const uint8_t *block(const TmstModel *m, int32_t o, size_t *size) {
    for (int i = 0; i + 1 < m->noffs; i++)
        if (m->offs[i] == (uint32_t)o) { *size = m->offs[i + 1] - m->offs[i]; return m->m + o; }
    *size = 0;
    return NULL;
}

/* ---- a row's position list (simulate.py vlist / variants, the PS1 layout) ---- */
typedef struct {
    const uint8_t *g1, *g2, *verts; uint32_t ng1, ng2, nverts;
    uint16_t tail[5][MAX_TAIL]; uint32_t ntail[5];
} List;
/* One list at b (size bytes): its bytes used, 0 when it does not parse. */
static size_t parse_list(const uint8_t *b, size_t size, List *a) {
    size_t p = 4;
    if (size < 16) return 0;
    for (int g = 0; g < 2; g++) {
        if (p + 4 > size) return 0;
        uint32_t n = u32(b + p); p += 4;
        if (p + n > size) return 0;
        if (g == 0) { a->g1 = b + p; a->ng1 = n; } else { a->g2 = b + p; a->ng2 = n; }
        p += (n + 3) & ~3u;
    }
    if (p + 4 > size) return 0;
    a->nverts = u32(b + p); p += 4;
    if (p + (size_t)a->nverts * 8 > size) return 0;
    a->verts = b + p; p += (size_t)a->nverts * 8;
    static const int bits[6] = {9, 9, 9, 9, 9, 2};
    for (int t = 0; t < 6; t++) {
        if (p + 4 > size) return 0;
        uint32_t n = u32(b + p); p += 4;
        uint32_t per = bits[t] == 9 ? 3 : 16, words = (n + per - 1) / per, mask = (1u << bits[t]) - 1, got = 0;
        if (p + (size_t)words * 4 > size) return 0;
        for (uint32_t wi = 0; wi < words; wi++) {
            uint32_t w = u32(b + p + wi * 4);
            for (uint32_t k = 0; k < per && got < n; k++, got++)
                if (t < 5 && got < MAX_TAIL) a->tail[t][got] = (uint16_t)((w >> (bits[t] * k)) & mask);
        }
        if (t < 5) a->ntail[t] = n < MAX_TAIL ? n : MAX_TAIL;
        p += (size_t)words * 4;
    }
    return p;
}
/* The block that holds offset o (from it to the block's end). */
static const uint8_t *block_at(const TmstModel *m, uint32_t o, size_t *size) {
    for (int i = 0; i + 1 < m->noffs; i++)
        if (m->offs[i] <= o && o < m->offs[i + 1]) { *size = m->offs[i + 1] - o; return m->m + o; }
    *size = 0;
    return NULL;
}
/* Row r's list. Its positions are row r - 1's word 12; where that row has a
 * table of poses too (word 13: offsets of lists), the engine puts one of them
 * there each frame (src/tekken3_ttt1_mod.c __wrap_func_80034844, wings_step):
 * the hands (rows 13 and 17; Kuma's 19, True Ogre's 21), 4 steps from open to
 * fist (17 poses where the converter did not remap them: 0, 5, 11, 16), and
 * the wings (row 1: 24 poses and more), folded at rest: pose 0. */
static int vlist(const TmstModel *m, int r, List *a) {
    int32_t o = word(m, r - 1, 12), table = word(m, r - 1, 13);
    size_t size;
    const uint8_t *b = NULL;
    if (table > 2 && (size_t)table + 4 <= m->n) {
        unsigned n = 1, idx = 0;
        uint32_t first = u32(m->m + table);
        while (n < 48 && (size_t)table + n * 4 + 4 <= m->n && u32(m->m + table + n * 4) != first) n++;
        if (n < 24) {
            int step = m->hand[r - 1 == 17 ? 1 : 0];
            idx = n >= 17 ? (unsigned)(step * 16 + 1) / 3 : n >= 4 ? (unsigned)step : 0;
            /* A Tekken 3 model's four: 0 open, 1 the fist (2, 3 flat; measured on Xiaoyu). */
            if (m->t3 && n == 4) idx = step >= 2 ? 1u : 0u;
            /* Its other tables (Gon's head and jaw: 0 the mouth shut, 1..3 open,
             * 4, 5 the eyes shut; the user's request, 2026-11-30): the first. */
            if (m->t3 && r - 1 != 13 && r - 1 != 17) idx = 0;
        }
        uint32_t at = u32(m->m + table + idx * 4);
        if (at > 2 && at < m->n) b = block_at(m, at, &size);
    }
    if (!b) {
        if (o <= 2) return 0;
        b = block(m, o, &size);
    }
    return b && parse_list(b, size, a) > 0;
}

/* ---- the pose: the rows' world transforms (anim_model.py world) ---- */
static const int P2R[22] = {0, 1, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 21, 22, 23, 24};
static const int PART_BONE[22] = {0, 1, 11, 12, 13, 14, 15, 16, 17, 3, 4, 5, 6, 7, 8, 9, 10, 2, 18, 19, 20, 21};
static int row_parent(int r) {
    static const int parent[20] = {-1, 0, -1, 0, -1, 3, 5, 6, 3, 8, 9, 1, 11, 12, 13, 1, 15, 16, 17, 1};
    return r >= 1 && r < 20 && r != 2 && r != 4 ? parent[r] : -1;
}
static int part_of(int r) { for (int i = 0; i < 22; i++) if (P2R[i] == r) return i; return -1; }
/* The row a bone's transform is on: the parts', and 22 and 23 the rows 25 and 26. */
static int row_of_bone(int b) {
    for (int i = 0; i < 22; i++) if (PART_BONE[i] == b) return P2R[i];
    return b == 22 || b == 23 ? b + 3 : -1;
}
static int32_t m12(int32_t a, int32_t b) { return (a * b) >> 12; }
static const uint8_t *g_sine;            /* the game's table, for world()'s rows */
static TmstModel *g_model;               /* the model whose springs world() moves */
static void rotation(const uint8_t *sine, const uint16_t *angle, int neg, float out[9]) {
    int32_t s[3], c[3];
    for (int i = 0; i < 3; i++) {
        uint32_t a = angle[i];
        if (neg && i < 2) a = (uint32_t)(-(int32_t)a) & 0xffff;
        uint32_t o = (a >> 3) & 0x1ffe;
        s[i] = s16(sine + o); c[i] = s16(sine + o + 0x800);
    }
    int32_t a = m12(c[0], c[2]), b = m12(c[0], s[2]), d = m12(s[0], c[2]), e = m12(s[0], s[2]);
    int32_t r[9] = {m12(c[1], c[2]), m12(d, s[1]) - b, e + m12(a, s[1]),
                    m12(c[1], s[2]), a + m12(e, s[1]), m12(b, s[1]) - d,
                    -s[1], m12(s[0], c[1]), m12(c[0], c[1])};
    for (int i = 0; i < 9; i++) out[i] = (float)r[i] / 4096.f;
}
static void mul(const float *a, const float *b, float *out) {
    float r[9];
    for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++)
        r[i * 3 + j] = a[i * 3] * b[j] + a[i * 3 + 1] * b[3 + j] + a[i * 3 + 2] * b[6 + j];
    memcpy(out, r, sizeof r);
}
static void apply(const float *R, const float *T, const float v[3], float out[3]) {
    for (int i = 0; i < 3; i++) out[i] = (T ? T[i] : 0.f) + R[i * 3] * v[0] + R[i * 3 + 1] * v[1] + R[i * 3 + 2] * v[2];
}
/* src/tekken3_ttt1_basis.h, arcade -> native: transpose(B_parent) M B_joint. */
static void to_native(float R[9], int bone) {
    static const unsigned char parent[18] = {18, 0, 1, 1, 3, 4, 5, 1, 7, 8, 9, 0, 11, 12, 13, 11, 15, 16};
    static const unsigned char basis[19] = {1, 0, 0, 1, 0, 0, 2, 1, 0, 0, 2, 0, 0, 0, 3, 0, 0, 3, 0};
    static const float B[4][9] = {{1, 0, 0, 0, 1, 0, 0, 0, 1}, {1, 0, 0, 0, -1, 0, 0, 0, -1},
                                  {1, 0, 0, 0, 0, 1, 0, -1, 0}, {-1, 0, 0, 0, -1, 0, 0, 0, 1}};
    const float *P = B[basis[parent[bone]]], *J = B[basis[bone]];
    float Pt_[9], t[9];
    for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) Pt_[i * 3 + j] = P[j * 3 + i];
    mul(Pt_, R, t); mul(t, J, R);
}
/* An accessory's spring (src/tekken3_ttt1_mod.c solve_accessory, TTT1's 0x80163B68, in
 * floats; its collision modes left out): from its rest rotation the bone turns towards
 * its tip of the last frame (its x axis, +4 long), on the floor at most (y 0, y down),
 * seen from the joint in the rest frame, mixed with gravity in the air (+6) against a
 * pull to the rest direction (+4); the tip smoothed over +2 frames. */
static void spring(TmstModel *mm, int i, const Xf *parent, const float rest[9], const float joint[3], Xf *out) {
    const int16_t *k = mm->acc[i];
    float world_rest[9], inverse[9], tip[3], d[3], g[3] = {0, 0, 0}, v[3], turn[9], local[9];
    mul(parent->R, rest, world_rest);
    for (int a = 0; a < 3; a++) for (int b = 0; b < 3; b++) inverse[a * 3 + b] = world_rest[b * 3 + a];
    if (!mm->acc_started[i]) {                    /* the first frame: the rest pose */
        mm->acc_started[i] = 1; mm->tip_started[i] = 0;
        mm->acc_last[i] = *out;
        return;
    }
    float len[3] = {(float)k[4], 0, 0};
    apply(mm->acc_last[i].R, mm->acc_last[i].T, len, tip);
    if (!mm->tip_started[i]) { memcpy(mm->acc_tip[i], tip, sizeof tip); mm->tip_started[i] = 1; }
    if (k[1] > 1) for (int a = 0; a < 3; a++) tip[a] = mm->acc_tip[i][a] = (mm->acc_tip[i][a] * (k[1] - 1) + tip[a]) / k[1];
    int air = tip[1] < 0;
    if (!air) tip[1] = 0;
    float rel[3] = {tip[0] - joint[0], tip[1] - joint[1], tip[2] - joint[2]};
    apply(inverse, NULL, rel, d);
    float length = sqrtf(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]);
    for (int a = 0; a < 3; a++) d[a] = length > 0 ? d[a] * 4096.f / length : 0;
    if (air) {
        float side = mm->t3 ? (float)(k[5] >> 4) : 0;      /* Tekken 3's solver (0x80037CBC) pulls sideways too */
        float pull[3] = {side, (float)((0x100 - k[5]) << 4), side};
        apply(inverse, NULL, pull, g);
    }
    for (int a = 0; a < 3; a++) v[a] = (d[a] * k[2] + g[a] * k[3]) / 256.f;
    v[0] += (float)((0x100 - k[2] - k[3]) << 4);
    float yaw = atan2f(-v[2], v[0]), pitch = atan2f(v[1], sqrtf(v[0] * v[0] + v[2] * v[2]));
    /* Tekken 3's solver (0x80037CBC, 0x80038274..) holds some bones to a nod:
     * Xiaoyu's hair (slot 14, bone 18; her second costume's 19, 20), slot 27's 20,
     * Dr. B's 21 (slot 38: his 18 leans 2048 at least). */
    if (mm->t3) {
        int s = mm->t3_slot;
        if ((s == 14 && i == 0) || (s == 15 && (i == 1 || i == 2)) || (s == 27 && i == 2) || (s == 38 && i == 3)) yaw = 0;
        if (s == 38 && i == 0 && pitch < 2048 * 3.14159265f / 32768) pitch = 2048 * 3.14159265f / 32768;
    }
    uint16_t ang[3] = {0, (uint16_t)(int32_t)lroundf(yaw * 32768.f / 3.14159265f), (uint16_t)(int32_t)lroundf(pitch * 32768.f / 3.14159265f)};
    rotation(g_sine, ang, 0, turn);
    mul(rest, turn, local);
    mul(parent->R, local, out->R);
    memcpy(out->T, joint, sizeof out->T);
    mm->acc_last[i] = *out;
}
static void transform(const TmstModel *m, Xf *X, const float loc[18][9], int r) {
    if (r < 0 || r >= m->rows || X[r].done) return;
    static const float I[9] = {1, 0, 0, 0, 1, 0, 0, 0, 1};
    X[r].done = 1;
    float off[3] = {(float)word(m, r, 3), (float)word(m, r, 4), (float)word(m, r, 5)};
    /* A Tekken 3 model of its own: the engine places its rows mirrored in z
     * (measured 2026-11-30 in the fight, Julia and Xiaoyu on their PS1 models:
     * the engine's rows draw by PART_BONE, row 5 (+89) on bone 12 at z -90, row 11
     * (+90) on bone 3 at -90, the hair (-216) at +216). */
    if (m->t3) off[2] = -off[2];
    int pp = word(m, r, 6) & 0xff, parent = row_parent(r);
    memcpy(X[r].R, I, sizeof I); memset(X[r].T, 0, sizeof X[r].T);
    if (r == 0) { memcpy(X[r].R, loc[0], sizeof X[r].R); return; }
    if (parent >= 0) {
        transform(m, X, loc, parent);
        mul(X[parent].R, loc[PART_BONE[part_of(r)]], X[r].R);
        apply(X[parent].R, X[parent].T, off, X[r].T);
    } else if (r == 2 || r == 4 || r == 20) {
        int from = r == 2 ? 1 : r == 4 ? 3 : 19;
        transform(m, X, loc, from); X[r] = X[from];
    } else if ((r >= 21 && r <= 24 && pp < 22) || ((r == 25 || r == 26) && m->swings[r - 21])) {
        /* An accessory on its part, at its rest angle. Rows 25 and 26 the same where the arcade
         * swings them (the import's version 32, B199): on their own bone, under the one the .acc
         * names; their word 6 is only the part they are drawn after. */
        int from = r >= 25 ? row_of_bone(m->own_parent[r - 25]) : P2R[pp]; float rest[9];
        transform(m, X, loc, from);
        uint16_t ang[3] = {(uint16_t)word(m, r, 7), (uint16_t)word(m, r, 8), (uint16_t)word(m, r, 9)};
        rotation(g_sine, ang, 0, rest);
        mul(X[from].R, rest, X[r].R);
        apply(X[from].R, X[from].T, off, X[r].T);
        if (g_model && g_model->swings[r - 21]) spring(g_model, r - 21, &X[from], rest, X[r].T, &X[r]);
    } else if ((r == 25 || r == 26) && pp < 22) {
        transform(m, X, loc, P2R[pp]); X[r] = X[P2R[pp]];
    } else {
        X[r] = X[0];
    }
    X[r].done = 1;
}
static const TmstT3Pose *g_t3;            /* a Tekken 3 pose of its own instead of `pose` (the _t3 calls) */
static void world(const TmstModel *m, const uint16_t *pose, int native, const uint8_t *sine, Xf *X) {
    g_model = (TmstModel *)m;                     /* the springs keep their state in the model */
    float loc[18][9];
    if (!pose && g_t3) {                          /* the game's own bones, its root's height */
        for (int b = 0; b < 18; b++) for (int i = 0; i < 9; i++) loc[b][i] = (float)g_t3->r[b][i] / 4096.f;
        memset(X, 0, sizeof(Xf) * MAX_ROWS);
        g_sine = sine;
        transform(m, X, loc, 0);
        X[0].T[1] = (float)g_t3->root[1];
        for (int r = 1; r < m->rows && r < MAX_ROWS; r++) transform(m, X, loc, r);
        return;
    }
    for (int b = 0; b < 18; b++) {
        rotation(sine, pose + 3 + b * 3, 1, loc[b]);
        if (b == 0) for (int i = 3; i < 9; i++) loc[b][i] = -loc[b][i];
        if (native) to_native(loc[b], b);
    }
    /* A Tekken 3 model of its own carries the legs' chains the other way round
     * from the TTT1 pose's (bones 12..14 and 15..17): crossed legs otherwise
     * (measured 2026-11-30 on Nina, Julia, Dr. B against their TTT1 models). */
    if (native)
        for (int b = 12; b < 15; b++) {
            float t[9];
            memcpy(t, loc[b], sizeof t); memcpy(loc[b], loc[b + 3], sizeof t); memcpy(loc[b + 3], t, sizeof t);
        }
    memset(X, 0, sizeof(Xf) * MAX_ROWS);
    g_sine = sine;
    /* The root's height (channel 1, the hips over the floor; PS1 y down): the
     * feet stay on the floor and the body rises and sinks, as in a fight. The
     * heading and the distance (channels 0, 2) move the fighter over the floor:
     * left out, it stays in its box. */
    transform(m, X, loc, 0);
    if (pose[1] < 0x8000) X[0].T[1] = -(float)pose[1];
    for (int r = 1; r < m->rows && r < MAX_ROWS; r++) transform(m, X, loc, r);
}

/* ---- textures: the costume band (render.py vram_from_tims) ---- */
static void lay_tims(uint16_t *v, const uint8_t *t, size_t size, size_t p) {
    while (p + 8 <= size) {
        uint32_t magic = u32(t + p), flags = u32(t + p + 4);
        if (magic != 16 || (flags != 0 && flags != 1 && flags != 8 && flags != 9)) break;
        p += 8;
        for (int part = flags & 8 ? 0 : 1; part < 2; part++) {
            if (p + 12 > size) return;
            uint32_t sz = u32(t + p);
            unsigned x = u16(t + p + 4), y = u16(t + p + 6), w = u16(t + p + 8), h = u16(t + p + 10);
            if (sz < 4) return;
            if (sz < 12) { p += sz; continue; }      /* an empty block (Gon's first TIM: 4 bytes) */
            if (p + 12 + (size_t)w * h * 2 > size) return;
            for (unsigned r = 0; r < h; r++)
                for (unsigned c = 0; c < w; c++) {
                    unsigned X, Y;
                    if (part == 0) { X = x + c; Y = PAL_Y + y + r; }
                    else { X = BAND_X + (x % 64) + c; Y = y + r + (x >= 64 ? 128 : 0); }
                    if (X < VW && Y < VH) v[Y * VW + X] = u16(t + p + 12 + ((size_t)r * w + c) * 2);
                }
            p += sz;
        }
    }
}
static int texel(const uint16_t *v, unsigned mat, unsigned u, unsigned vv, uint32_t *out) {
    unsigned cl = mat & 0x7fff, cx = (cl & 63) * 16, cy = PAL_Y + ((cl >> 6) & 0x1ff), i;
    if (cy >= VH) cy -= VH;
    vv &= 255;
    u &= 255;
    if (mat & 0x8000) i = (v[vv * VW + BAND_X + (u >> 1)] >> (8 * (u & 1))) & 255;
    else i = (v[vv * VW + BAND_X + (u >> 2)] >> (4 * (u & 3))) & 15;
    unsigned c = v[cy * VW + (cx + i) % VW];
    if (!c) return 0;
    static const uint8_t five[32] = {0, 8, 16, 24, 32, 41, 49, 57, 65, 74, 82, 90, 98, 106, 115, 123, 131, 139, 148, 156,
                                     164, 172, 180, 189, 197, 205, 213, 222, 230, 238, 246, 255};   /* x * 255 / 31 */
    *out = 0xff000000u | (uint32_t)five[c & 31] << 16 | (uint32_t)five[(c >> 5) & 31] << 8 | five[(c >> 10) & 31];
    return 1;
}

/* ---- the drawing ---- */
typedef struct { float p[3][3]; int mat; uint8_t uv[3][2]; int has_uv; } Tri;
/* The skin's tile a triangle lies in, as the renderer finds it (hd_map_find on the
 * costume band: texture page x 384, y 0; Anna's pack anchored by her face's tile). */
static const HdTextureTile *skin_tile(const TmstModel *m, const Tri *t) {
    TmstSkin *s = m->skin;
    if (!s) return NULL;
    unsigned cl = (unsigned)t->mat & 0x7fff;
    int cx = (int)(cl & 63) * 16, cy = PAL_Y + (int)((cl >> 6) & 0x1ff), depth = (t->mat & 0x8000) ? 1 : 0;
    if (cy >= VH) cy -= VH;
    int us[3], vs[3];
    for (int k = 0; k < 3; k++) { us[k] = t->uv[k][0]; vs[k] = t->uv[k][1]; }
    return (s->anna ? tekken3_anna_skin_find : hd_map_find)(&s->map, m->vram, BAND_X, 0, depth, cx, cy, us, vs);
}
typedef struct {
    const TmstModel *m; uint32_t *argb; float *z; int w, h;
    float minv[3], maxv[3]; int bbox; int drawn;
} Pass;
static void draw_tri(Pass *ps, const Tri *src) {
    const TmstModel *mm = ps->m;
    Tri turned = *src, *t = &turned;          /* turned about the vertical through the root */
    for (int k = 0; k < 3; k++) {
        float x = src->p[k][0], z = src->p[k][2];
        t->p[k][0] = x * mm->yaw_c + z * mm->yaw_s;
        t->p[k][2] = -x * mm->yaw_s + z * mm->yaw_c;
    }
    if (ps->bbox) {
        for (int k = 0; k < 3; k++) for (int i = 0; i < 3; i++) {
            if (t->p[k][i] < ps->minv[i]) ps->minv[i] = t->p[k][i];
            if (t->p[k][i] > ps->maxv[i]) ps->maxv[i] = t->p[k][i];
        }
        return;
    }
    const TmstModel *m = ps->m;
    float x[3], y[3], z[3];
    for (int k = 0; k < 3; k++) {
        x[k] = (t->p[k][0] - m->cx) * m->xscale + ps->w / 2.f;
        y[k] = (t->p[k][1] - m->cy) * m->scale + ps->h / 2.f;
        z[k] = t->p[k][2] - m->cz;
    }
    float area = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0]);
    if (area > -1e-6f && area < 1e-6f) return;
    float fx0 = x[0], fx1 = x[0], fy0 = y[0], fy1 = y[0];
    for (int k = 1; k < 3; k++) {
        if (x[k] < fx0) fx0 = x[k]; if (x[k] > fx1) fx1 = x[k];
        if (y[k] < fy0) fy0 = y[k]; if (y[k] > fy1) fy1 = y[k];
    }
    int x0 = fx0 < 0 ? 0 : (int)fx0, x1 = (int)fx1 + 1, y0 = fy0 < 0 ? 0 : (int)fy0, y1 = (int)fy1 + 1;
    if (x1 > ps->w) x1 = ps->w;
    if (y1 > ps->h) y1 = ps->h;
    ps->drawn++;
    /* The barycentric weights stepped along each row (the same values as computed at
     * each pixel centre: w0 and w1 linear in x, w2 the rest). */
    float inv = 1.f / area;
    float a0 = -(y[2] - y[1]) * inv, a1 = -(y[0] - y[2]) * inv;      /* d w0 / dx, d w1 / dx */
    float u0 = t->uv[0][0], u1 = t->uv[1][0], u2 = t->uv[2][0], v0 = t->uv[0][1], v1 = t->uv[1][1], v2 = t->uv[2][1];
    const HdTextureTile *tile = t->has_uv ? skin_tile(m, t) : NULL;
    if (tile) ((TmstModel *)m)->skinned++;
    const TmstSkin *sk = m->skin;
    for (int py = y0; py < y1; py++) {
        float X = x0 + .5f, Y = py + .5f;
        float w0 = ((x[1] - X) * (y[2] - Y) - (x[2] - X) * (y[1] - Y)) * inv;
        float w1 = ((x[2] - X) * (y[0] - Y) - (x[0] - X) * (y[2] - Y)) * inv;
        size_t at = (size_t)py * (size_t)ps->w + (size_t)x0;
        for (int px = x0; px < x1; px++, at++, w0 += a0, w1 += a1) {
            float w2 = 1.f - w0 - w1;
            if (w0 < 0 || w1 < 0 || w2 < 0) continue;
            float zz = w0 * z[0] + w1 * z[1] + w2 * z[2];
            if (zz >= ps->z[at]) continue;
            uint32_t col = 0xffc8c8c8u;
            float uu = w0 * u0 + w1 * u1 + w2 * u2, vv = w0 * v0 + w1 * v1 + w2 * v2;
            if (t->has_uv && !texel(m->vram, (unsigned)t->mat, (unsigned)uu, (unsigned)vv, &col))
                continue;
            if (tile) {                          /* the skin's texel (the renderer's HD UV, gpu_gl_renderer.c) */
                float hu = (float)(BAND_X * ((t->mat & 0x8000) ? 2 : 4)) + uu, hv = vv;
                float s = tile->map[0] * hu + tile->map[1] * hv + tile->map[2], q = tile->map[3] * hu + tile->map[4] * hv + tile->map[5];
                int ax = (int)(s * (float)sk->w), ay = (int)(q * (float)sk->h);
                ax = ((ax % (int)sk->w) + (int)sk->w) % (int)sk->w;
                if (ay < 0) ay = 0;
                if (ay >= (int)sk->h) ay = (int)sk->h - 1;
                const uint8_t *a = sk->rgba + ((size_t)ay * sk->w + (size_t)ax) * 4;
                col = 0xff000000u | (uint32_t)a[0] << 16 | (uint32_t)a[1] << 8 | a[2];
            }
            ps->z[at] = zz; ps->argb[at] = col;
        }
    }
}

/* The rows in the game's order (anim_model.py bind, its second meshes after their row). */
static int draw_order(const TmstModel *m, int *order) {
    int n = 0;
    for (int p = 1; p < 22; p++) {
        int r0 = P2R[p];
        order[n++] = r0;
        if (r0 == 1 || r0 == 3 || r0 == 19) order[n++] = r0 == 1 ? 2 : r0 == 3 ? 4 : 20;
        for (int r = 25; r <= 26; r++) {
            if (r >= m->rows || !word(m, r, 10) || word(m, r, 1) <= 2 || (word(m, r, 6) & 0xff) != p) continue;
            int seen = 0;
            for (int i = 0; i < n; i++) if (order[i] == r) seen = 1;
            if (!seen) order[n++] = r;
        }
    }
    return n;
}
/* Whether three corners face the camera, as the game's NCLIP tells (the picture's y down). */
static int faces(const TmstModel *m, const float *a, const float *b, const float *c) {
    float ax = a[0] * m->yaw_c + a[2] * m->yaw_s, bx = b[0] * m->yaw_c + b[2] * m->yaw_s, cx = c[0] * m->yaw_c + c[2] * m->yaw_s;
    return (bx - ax) * (c[1] - a[1]) - (cx - ax) * (b[1] - a[1]) > 0;
}
/* The prims of row r (blocks b and c), each triangle with its slots in buf. */
static void row_prims(Pass *ps, int r, const Pt *buf) {
    const TmstModel *m = ps->m;
    size_t bs, cs;
    const uint8_t *b = block(m, word(m, r, 1), &bs), *c = block(m, word(m, r, 2), &cs);
    if (!b) return;
    /* block c: materials, the UV table, then per family: count, per polygon material and UV indices */
    const uint8_t *uvt = NULL, *cp = NULL; unsigned uvoff = 0, nuv = 0;
    if (c && cs >= 4) {
        uvoff = u16(c);
        if (uvoff + 2 <= cs) { uvt = c + uvoff; unsigned srcoff = u16(uvt); nuv = srcoff >= 2 ? (srcoff - 2) / 2 : 0; cp = c + uvoff + srcoff; }
    }
    size_t p = 0;
    const uint8_t *cend = c ? c + cs : NULL;
    for (int k = 0; k < 4; k++) {
        if (p + 4 > bs) return;
        uint32_t n = u32(b + p); p += 4;
        size_t st = k == 3 ? 12 : 8;
        unsigned cn = 0;
        if (cp && cp < cend) cn = *cp++;
        unsigned nv = k & 1 ? 4 : 3;
        for (uint32_t i = 0; i < n; i++, p += st) {
            if (p + st > bs) return;
            uint32_t w = u32(b + p);
            int vs[4] = {(int)(((w >> 0) & 0x1fc) / 4), (int)(((w >> 7) & 0x1fc) / 4), (int)(((w >> 14) & 0x1fc) / 4),
                         (int)(((w >> 23) & 0x1fc) / 4)};
            /* The polygons turned away are left out, as the body renderer does (0x80036CAC; L22: Feng's
             * apron is two sheets in one plane, its cloth and its lining, and they flickered). Bit 24
             * of a triangle's first word, of a quad's second: drawn from both sides. A quad goes by its
             * corners 0, 1, 3, a bent one's half by its own (the Expanded's src/tekken3_bent_quads.c).
             * Not a Tekken 3 model of its own: Dr. B's second costume opens at the neck. */
            int both = ps->bbox || m->own_t3 || (u32(b + p + (nv == 4 ? 4 : 0)) >> 24 & 1);
            if (!both && nv == 4 && vs[0] < SLOTS && vs[1] < SLOTS && vs[3] < SLOTS && buf[vs[0]].ok && buf[vs[1]].ok && buf[vs[3]].ok)
                both = faces(m, buf[vs[0]].v, buf[vs[1]].v, buf[vs[3]].v);
            int mat = -1; uint8_t uv[4][2] = {{0}}; int has = 0;
            if (cp && i < cn && cp + 1 + nv <= cend) {
                unsigned mi = cp[0];
                if (2 + mi * 2 + 2 <= uvoff) mat = u16(c + 2 + mi * 2);
                has = mat >= 0;
                for (unsigned j = 0; j < nv; j++) {
                    unsigned idx = cp[1 + j];
                    if (idx < nuv) { uint16_t e = u16(uvt + 2 + idx * 2); uv[j][0] = (uint8_t)(e & 255); uv[j][1] = (uint8_t)(e >> 8); }
                    else has = 0;
                }
                cp += 1 + nv;
            }
            static const int tri_of[2][3] = {{0, 1, 2}, {1, 3, 2}};
            for (unsigned h = 0; h < (nv == 4 ? 2u : 1u); h++) {
                Tri t; int ok = 1;
                for (int q = 0; q < 3; q++) {
                    int s = vs[tri_of[h][q]];
                    if (s >= SLOTS || !buf[s].ok) { ok = 0; break; }
                    memcpy(t.p[q], buf[s].v, sizeof t.p[q]);
                    t.uv[q][0] = uv[tri_of[h][q]][0]; t.uv[q][1] = uv[tri_of[h][q]][1];
                }
                if (!ok || (!both && !faces(m, t.p[0], t.p[1], t.p[2]))) continue;
                t.mat = mat; t.has_uv = has;
                draw_tri(ps, &t);
            }
        }
        if (cp && cn > n) cp += (cn - n) * (1 + nv);   /* families of c longer than b's: skip */
    }
}
/* The game's assembly (simulate.py assemble, the PS1 rules), drawing each row as it leaves the buffer. */
static void assemble(Pass *ps, const Xf *X) {
    const TmstModel *m = ps->m;
    static Pt scratch[SLOTS], before[SLOTS], cache[SLOTS], cache0[SLOTS], L[MAX_LIST];
    memset(scratch, 0, sizeof scratch); memset(cache, 0, sizeof cache);
    int order[64], n = draw_order(m, order);
    for (int oi = 0; oi < n; oi++) {
        int r = order[oi];
        if (r >= m->rows || !word(m, r, 10) || word(m, r, 1) <= 2) continue;
        List a;
        if (!vlist(m, r, &a)) continue;
        unsigned len = 0;
        for (uint32_t i = 0; i < a.ng1 && len < MAX_LIST; i++) {
            int idx = a.g1[i] / 2 - 1;
            if (idx >= 0 && idx < SLOTS) L[len] = scratch[idx]; else L[len].ok = 0;
            len++;
        }
        for (uint32_t i = 0; i < a.ng2 && len < MAX_LIST; i++) L[len++] = cache[(a.g2[i] / 2) & 127];
        unsigned s0 = len;
        for (uint32_t i = 0; i < a.nverts && len < MAX_LIST; i++) {
            float v[3] = {(float)s16(a.verts + i * 8), (float)s16(a.verts + i * 8 + 2), (float)s16(a.verts + i * 8 + 4)};
            apply(X[r].R, X[r].T, v, L[len].v); L[len].ok = 1; len++;
        }
        memcpy(before, scratch, sizeof before); memcpy(cache0, cache, sizeof cache);
        unsigned s = s0, ncopies = 0;
        static int copy_t[MAX_LIST], copy_s[MAX_LIST];
        for (int gi = 0; gi < 5; gi++)
            for (uint32_t i = 0; i < a.ntail[gi]; i++) {
                if (s >= len) break;
                unsigned f = a.tail[gi][i], idx = (f & 0xff) / 2, flag = f >> 8;
                int t = (int)idx - 1;
                if (gi <= 1) {
                    if (flag && cache0[idx].ok && L[s].ok)
                        for (int k = 0; k < 3; k++) L[s].v[k] = (L[s].v[k] + cache0[idx].v[k]) / 2;
                    if (gi == 0) cache[idx] = L[s];
                } else if (gi == 2) {
                    if (flag && t >= 0 && t < SLOTS && before[t].ok && L[s].ok)
                        for (int k = 0; k < 3; k++) L[s].v[k] = (L[s].v[k] + before[t].v[k]) / 2;
                } else if (gi == 3) {
                    cache[idx] = L[s];
                } else if (ncopies < MAX_LIST) {
                    copy_t[ncopies] = t; copy_s[ncopies] = (int)s; ncopies++;
                }
                s++;
            }
        for (unsigned i = 0; i < len && i < SLOTS; i++) scratch[i] = L[i];
        for (unsigned i = 0; i < ncopies; i++)
            if (copy_t[i] >= 0 && copy_t[i] < SLOTS && L[copy_s[i]].ok) scratch[copy_t[i]] = L[copy_s[i]];
        row_prims(ps, r, scratch);
    }
}

TmstModel *tmst_model_load(const uint8_t *model, size_t model_size, const uint8_t *tim, size_t tim_size, size_t tim_start) {
    if (!model || model_size < 24 + 56 || !tim) return NULL;
    uint32_t rows = u32(model);
    if (!rows || rows > MAX_ROWS || 24 + (size_t)rows * 56 > model_size) return NULL;
    TmstModel *m = (TmstModel *)calloc(1, sizeof *m);
    if (!m) return NULL;
    m->m = (uint8_t *)malloc(model_size);
    m->vram = (uint16_t *)calloc((size_t)VW * VH, sizeof(uint16_t));
    if (!m->m || !m->vram) { tmst_model_free(m); return NULL; }
    memcpy(m->m, model, model_size);
    m->n = model_size; m->rows = (int)rows;
    m->hand[0] = m->hand[1] = 3;
    m->t3_slot = -1;
    offsets(m);
    lay_tims(m->vram, tim, tim_size, tim_start);
    return m;
}
float tmst_pose_distance(const uint16_t *a, const uint16_t *b, const uint8_t *sine) {
    float d = 0, ra[9], rb[9];
    if (!a || !b || !sine) return 0;
    for (int bone = 0; bone < 18; bone++) {
        rotation(sine, a + 3 + bone * 3, 1, ra); rotation(sine, b + 3 + bone * 3, 1, rb);
        for (int i = 0; i < 9; i++) d += ra[i] > rb[i] ? ra[i] - rb[i] : rb[i] - ra[i];
    }
    return d;
}
void tmst_model_set_hands(TmstModel *m, int first, int second) {
    if (!m) return;
    m->hand[0] = first < 0 ? 0 : first > 3 ? 3 : first;
    m->hand[1] = second < 0 ? 0 : second > 3 ? 3 : second;
}
int tmst_model_set_springs(TmstModel *m, const uint8_t *acc, size_t size) {
    if (!m) return 0;
    memset(m->swings, 0, sizeof m->swings);
    if (!acc || size < 8 || memcmp(acc, "ACC1", 4) || u16(acc + 6) != 28) return 0;
    int n = 0, count = u16(acc + 4);             /* 4, or 6 with the bones 22 and 23 (B199) */
    if ((count != 4 && count != 6) || size < 8 + (size_t)count * 28) return 0;
    if (count == 6 && size < 8 + 6 * 28 + 2) count = 4;      /* no parents: 22 and 23 stay on their host */
    for (int i = 0; i < count; i++) {
        const uint8_t *e = acc + 8 + i * 28;
        if (u16(e) == 0xffff) continue;
        if (i >= 4) {
            int parent = acc[8 + 6 * 28 + i - 4];
            if (parent >= 18 + i || row_of_bone(parent) < 0) continue;     /* posed after it, or none */
            m->own_parent[i - 4] = parent;
        }
        m->swings[i] = 1; n++;
        for (int k = 0; k < 12; k++) m->acc[i][k] = s16(e + 4 + k * 2);
        m->acc_started[i] = 0;
    }
    return n;
}
TmstSkin *tmst_skin_load(const char *mapping, const char *rgba, int anna) {
    TmstSkin *s = (TmstSkin *)calloc(1, sizeof *s);
    if (!s) return NULL;
    s->anna = anna;
    FILE *f = rgba ? fopen(rgba, "rb") : NULL;
    uint8_t head[16];
    if (!hd_map_load(&s->map, mapping) || !f || fread(head, 1, 16, f) != 16 || memcmp(head, "HDRGBA01", 8)) goto fail;
    s->w = u32(head + 8); s->h = u32(head + 12);
    if (!s->w || !s->h || s->w > 8192 || s->h > 8192) goto fail;
    s->rgba = (uint8_t *)malloc((size_t)s->w * s->h * 4);
    if (!s->rgba || fread(s->rgba, 4, (size_t)s->w * s->h, f) != (size_t)s->w * s->h) goto fail;
    fclose(f);
    return s;
fail:
    if (f) fclose(f);
    tmst_skin_free(s);
    return NULL;
}
void tmst_skin_free(TmstSkin *s) {
    if (!s) return;
    hd_map_clear(&s->map);
    free(s->map.tiles); free(s->rgba); free(s);
}
void tmst_model_set_skin(TmstModel *m, TmstSkin *s) {
    if (!m) return;
    m->skin = s;
    if (s) s->map.generation++;                 /* the tiles' matches checked again, on this model's band */
}
int tmst_model_set_t3_springs(TmstModel *m, const int16_t blocks[4][8], unsigned mask, int slot) {
    if (!m) return 0;
    int n = 0;
    m->t3_slot = slot;
    memset(m->swings, 0, sizeof m->swings);
    for (int i = 0; i < 4; i++) {
        int r = 21 + i;
        m->swings[i] = (mask >> i & 1) && r < m->rows && (word(m, r, 6) & 0xff) < 22 && word(m, r, 1) > 2;
        memset(m->acc[i], 0, sizeof m->acc[i]);
        for (int k = 0; k < 8; k++) m->acc[i][k] = blocks[i][k];
        m->acc[i][1] = 1;                          /* Tekken 3's solver smooths nothing */
        m->acc_started[i] = 0;
        n += m->swings[i];
    }
    return n;
}
int tmst_skin_tiles_used(const TmstModel *m) { return m ? m->skinned : 0; }
void tmst_model_free(TmstModel *m) {
    if (!m) return;
    free(m->m); free(m->vram); free(m);
}
void tmst_model_frame_t3(TmstModel *m, const TmstT3Pose *pose, const uint8_t *sine, float yaw) {
    if (!pose || !m) return;
    m->t3 = 1;
    for (int i = 0; i < BONES; i++) m->acc_started[i] = 0;
    g_t3 = pose;
    tmst_model_frame(m, NULL, 1, sine, yaw);
    g_t3 = NULL;
}
int tmst_model_render_t3(const TmstModel *m, const TmstT3Pose *pose, const uint8_t *sine, uint32_t *argb, int w, int h,
                         float aspect, int ss) {
    if (!pose) return 0;
    g_t3 = pose;
    int n = tmst_model_render(m, NULL, 1, sine, argb, w, h, aspect, ss);
    g_t3 = NULL;
    return n;
}
void tmst_model_frame(TmstModel *m, const uint16_t *pose, int native, const uint8_t *sine, float yaw) {
    if (!m || (!pose && !g_t3) || !sine) return;
    m->yaw_c = cosf(yaw); m->yaw_s = sinf(yaw);
    m->own_t3 = native;
    static Xf X[MAX_ROWS];
    Pass ps; memset(&ps, 0, sizeof ps);
    ps.m = m; ps.bbox = 1;
    for (int i = 0; i < 3; i++) { ps.minv[i] = 1e30f; ps.maxv[i] = -1e30f; }
    for (int i = 0; i < BONES; i++) m->acc_started[i] = 0;
    for (int f = 0; f < 90; f++) world(m, pose, native, sine, X);     /* the springs settle */
    assemble(&ps, X);
    if (ps.minv[0] > ps.maxv[0]) return;
    m->cx = (ps.minv[0] + ps.maxv[0]) / 2; m->cy = (ps.minv[1] + ps.maxv[1]) / 2; m->cz = (ps.minv[2] + ps.maxv[2]) / 2;
    m->sx = (ps.maxv[0] - ps.minv[0]) * 1.08f; m->sy = (ps.maxv[1] - ps.minv[1]) * 1.08f;
    m->framed = m->sx > 0 && m->sy > 0;
}
int tmst_model_render(const TmstModel *m, const uint16_t *pose, int native, const uint8_t *sine,
                      uint32_t *out, int ow, int oh, float aspect, int ss) {
    if (!m || (!pose && !g_t3) || !sine || !out || ow <= 0 || oh <= 0 || !m->framed) return 0;
    static Xf X[MAX_ROWS];
    ((TmstModel *)m)->skinned = 0;
    if (ss < 1) ss = 1;
    if (ss > 4) ss = 4;
    int w = ow * ss, h = oh * ss;
    static float *z; static uint32_t *samples; static size_t room;     /* kept from frame to frame */
    if ((size_t)w * h > room) {
        free(z); free(samples);
        z = (float *)malloc((size_t)w * h * sizeof(float)); samples = (uint32_t *)malloc((size_t)w * h * 4);
        room = z && samples ? (size_t)w * h : 0;
        if (!room) { free(z); free(samples); z = NULL; samples = NULL; return 0; }
    }
    uint32_t *argb = ss > 1 ? samples : out;
    for (size_t i = 0; i < (size_t)w * h; i++) { z[i] = 1e30f; argb[i] = 0; }
    TmstModel view = *m;
    /* The frame fits the box (render.py: the height, or the width where it is the wider at the box's shape). */
    if (aspect <= 0) aspect = 1;
    float fit = (float)h / m->sy, fitw = (float)w * aspect / m->sx;
    view.scale = fit < fitw ? fit : fitw;
    view.xscale = view.scale / aspect;              /* a texel aspect wide on the screen: narrower in texels */
    Pass ps; memset(&ps, 0, sizeof ps);
    ps.m = &view; ps.argb = argb; ps.z = z; ps.w = w; ps.h = h;
    world(m, pose, native, sine, X);
    view.skinned = 0;
    assemble(&ps, X);
    ((TmstModel *)m)->skinned = view.skinned;
    if (ss > 1) {
        /* ss x ss samples a texel: the covered ones' colour, opaque when all are
         * covered, half see-through (the overlay's 128..254) when half or more. */
        int n = ss * ss;
        for (int y = 0; y < oh; y++)
            for (int x = 0; x < ow; x++) {
                unsigned r = 0, g = 0, b = 0, k = 0;
                for (int sy = 0; sy < ss; sy++)
                    for (int sx = 0; sx < ss; sx++) {
                        uint32_t c = argb[(size_t)(y * ss + sy) * w + (size_t)(x * ss + sx)];
                        if (!(c >> 24)) continue;
                        r += c >> 16 & 255; g += c >> 8 & 255; b += c & 255; k++;
                    }
                uint32_t a = k == (unsigned)n ? 255u : k * 2 >= (unsigned)n ? 192u : 0u;
                out[(size_t)y * ow + x] = a ? a << 24 | (r / k) << 16 | (g / k) << 8 | (b / k) : 0;
            }
    }
    return ps.drawn;
}
