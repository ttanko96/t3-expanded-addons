/* tmst.ui.skin-selector: the sandboxed R3000 + GTE interpreter (tmst_mips.h). */
#include "tmst_mips.h"
#include <string.h>

enum { RETURN_MAGIC = 0xFFFFFFF0u, SCRATCH = 0x1F800000u, PHYS_PRIVATE = TMST_MIPS_PRIVATE & 0x1FFFFFFFu };

static int16_t s16(uint32_t v) { return (int16_t)(uint16_t)v; }

uint8_t *tmst_mips_private(TmstMips *m, uint32_t a, uint32_t size) {
    uint32_t p = a & 0x1FFFFFFFu;
    if (p >= PHYS_PRIVATE && p + size <= PHYS_PRIVATE + TMST_MIPS_PRIVATE_SIZE) return m->mem + (p - PHYS_PRIVATE);
    if (p >= SCRATCH && p + size <= SCRATCH + sizeof m->scratch) return m->scratch + (p - SCRATCH);
    return NULL;
}
static uint32_t load(TmstMips *m, uint32_t a, int size) {
    uint8_t *q = tmst_mips_private(m, a, (uint32_t)size);
    if (q) return size == 4 ? (uint32_t)q[0] | (uint32_t)q[1] << 8 | (uint32_t)q[2] << 16 | (uint32_t)q[3] << 24
                 : size == 2 ? (uint32_t)(q[0] | q[1] << 8) : q[0];
    uint32_t p = a & 0x1FFFFFFFu, w = m->read(0x80000000u | (p & ~3u), m->ctx);
    unsigned sh = (p & 3) * 8;
    return size == 4 ? w : size == 2 ? (w >> sh) & 0xffff : (w >> sh) & 0xff;
}
static void store(TmstMips *m, uint32_t a, uint32_t v, int size) {
    uint8_t *q = tmst_mips_private(m, a, (uint32_t)size);
    if (!q) { if (!m->error) { m->error = "write outside the sandbox"; m->error_pc = m->pc; } return; }
    for (int i = 0; i < size; i++) q[i] = (uint8_t)(v >> (8 * i));
}

/* ---- the GTE: the registers those routines use ---- */
static uint32_t gte_read(TmstMips *m, int r) {
    int32_t v = m->cop2d[r];
    switch (r) {
    case 1: case 3: case 5: case 8: case 9: case 10: case 11: return (uint32_t)(int32_t)s16((uint32_t)v);
    case 7: case 16: case 17: case 18: case 19: return (uint32_t)v & 0xffff;
    default: return (uint32_t)v;
    }
}
static void gte_write(TmstMips *m, int r, uint32_t v) {
    m->cop2d[r] = (int32_t)v;
    if (r == 30) {                                     /* LZCS -> LZCR: the leading bits like the sign */
        uint32_t x = (int32_t)v < 0 ? ~v : v;
        int n = 0;
        while (n < 32 && !(x & 0x80000000u)) { x <<= 1; n++; }
        m->cop2d[31] = n;
    }
}
static int32_t clamp_ir(int64_t v, int lm) {
    int64_t lo = lm ? 0 : -0x8000;
    return (int32_t)(v < lo ? lo : v > 0x7fff ? 0x7fff : v);
}
static int gte_op(TmstMips *m, uint32_t w) {
    int cmd = (int)(w & 63), sf = (w >> 19) & 1, mx = (w >> 17) & 3, vv = (w >> 15) & 3, cv = (w >> 13) & 3, lm = (w >> 10) & 1;
    int shift = sf ? 12 : 0;
    if (cmd == 0x12) {                                 /* MVMVA: the rotation, no translation */
        if (mx != 0 || cv != 3) return 0;
        int32_t v[3];
        if (vv == 0) { v[0] = s16((uint32_t)m->cop2d[0]); v[1] = s16((uint32_t)m->cop2d[0] >> 16); v[2] = s16((uint32_t)m->cop2d[1]); }
        else if (vv == 3) { v[0] = s16((uint32_t)m->cop2d[9]); v[1] = s16((uint32_t)m->cop2d[10]); v[2] = s16((uint32_t)m->cop2d[11]); }
        else return 0;
        uint32_t *c = (uint32_t *)m->cop2c;
        int32_t R[9] = {s16(c[0]), s16(c[0] >> 16), s16(c[1]), s16(c[1] >> 16), s16(c[2]), s16(c[2] >> 16),
                        s16(c[3]), s16(c[3] >> 16), s16(c[4])};
        for (int i = 0; i < 3; i++) {
            int64_t mac = ((int64_t)R[i * 3] * v[0] + (int64_t)R[i * 3 + 1] * v[1] + (int64_t)R[i * 3 + 2] * v[2]) >> shift;
            m->cop2d[25 + i] = (int32_t)mac;
            m->cop2d[9 + i] = clamp_ir(mac, lm);
        }
        return 1;
    }
    if (cmd == 0x3d) {                                 /* GPF: IR0 times IR */
        int32_t ir0 = s16((uint32_t)m->cop2d[8]);
        for (int i = 0; i < 3; i++) {
            int64_t mac = ((int64_t)ir0 * s16((uint32_t)m->cop2d[9 + i])) >> shift;
            m->cop2d[25 + i] = (int32_t)mac;
            m->cop2d[9 + i] = clamp_ir(mac, lm);
        }
        return 1;
    }
    return 0;
}

int tmst_t3_frames(const uint8_t *clip, size_t size, size_t *bytes) {
    if (bytes) *bytes = 0;
    if (!clip || size < 50 || !clip[0]) return 0;
    size_t n = 50 + 2u * clip[1];
    for (int i = 2; i < 50; i++) n += 2u * clip[i];
    if (n > size) return 0;
    if (bytes) *bytes = n;
    return clip[0];
}
enum { T3_CLIP = TMST_MIPS_PRIVATE, T3_POSE = TMST_MIPS_PRIVATE + 0x10000, T3_BONES = TMST_MIPS_PRIVATE + 0x10200 };
int tmst_t3_pose(TmstMips *m, const uint8_t *clip, size_t size, int frame, TmstT3Pose *out) {
    size_t bytes;
    if (!m || !out || !tmst_t3_frames(clip, size, &bytes) || bytes > 0x10000) return 0;
    uint8_t *c = tmst_mips_private(m, T3_CLIP, (uint32_t)bytes);
    memcpy(c, clip, bytes);
    memset(tmst_mips_private(m, T3_POSE, 0x200), 0, 0x200);
    memset(tmst_mips_private(m, T3_BONES, 18 * 32), 0, 18 * 32);
    tmst_mips_call(m, 0x80038B4Cu, T3_CLIP, T3_POSE, (uint32_t)frame, 0, 200000);
    if (m->error) return 0;
    tmst_mips_call(m, 0x8003AD10u, T3_POSE, T3_BONES, 0, 0, 400000);
    if (m->error) return 0;
    const uint8_t *p = tmst_mips_private(m, T3_POSE, 6), *b = tmst_mips_private(m, T3_BONES, 18 * 32);
    for (int k = 0; k < 18; k++)
        for (int i = 0; i < 9; i++) out->r[k][i] = (int16_t)(b[k * 32 + i * 2] | b[k * 32 + i * 2 + 1] << 8);
    for (int i = 0; i < 3; i++) out->root[i] = (int16_t)(p[i * 2] | p[i * 2 + 1] << 8);
    return 1;
}

int tmst_t3_chain_frames(const uint8_t *chain, size_t size) {
    int total = 0;
    size_t at = 0, bytes;
    int n;
    while (at < size && (n = tmst_t3_frames(chain + at, size - at, &bytes)) > 0) { total += n; at += bytes; }
    return total;
}
int tmst_t3_chain_pose(TmstMips *m, const uint8_t *chain, size_t size, int frame, TmstT3Pose *out) {
    size_t at = 0, bytes;
    int n;
    while (at < size && (n = tmst_t3_frames(chain + at, size - at, &bytes)) > 0) {
        if (frame < n) return tmst_t3_pose(m, chain + at, bytes, frame, out);
        frame -= n; at += bytes;
    }
    return 0;
}

uint32_t tmst_mips_call(TmstMips *m, uint32_t pc, uint32_t a0, uint32_t a1, uint32_t a2, uint32_t a3, unsigned max_steps) {
    uint32_t *r = m->r;
    memset(r, 0, sizeof m->r);
    r[4] = a0; r[5] = a1; r[6] = a2; r[7] = a3;
    r[29] = TMST_MIPS_PRIVATE + TMST_MIPS_PRIVATE_SIZE - 64;
    r[31] = RETURN_MAGIC;
    m->error = NULL;
    uint32_t npc = pc + 4;
    m->pc = pc;
    for (unsigned step = 0; m->pc != RETURN_MAGIC; step++) {
        if (step >= max_steps) { m->error = "too many steps"; m->error_pc = m->pc; break; }
        uint32_t w = load(m, m->pc, 4), next = npc + 4;
        int op = (int)(w >> 26), rs = (w >> 21) & 31, rt = (w >> 16) & 31, rd = (w >> 11) & 31, sh = (w >> 6) & 31, fn = (int)(w & 63);
        int32_t si = s16(w);
        uint32_t imm = w & 0xffff, br = npc + ((uint32_t)si << 2), ea = r[rs] + (uint32_t)si;
        int bad = 0;
        switch (op) {
        case 0:
            switch (fn) {
            case 0: r[rd] = r[rt] << sh; break;
            case 2: r[rd] = r[rt] >> sh; break;
            case 3: r[rd] = (uint32_t)((int32_t)r[rt] >> sh); break;
            case 4: r[rd] = r[rt] << (r[rs] & 31); break;
            case 6: r[rd] = r[rt] >> (r[rs] & 31); break;
            case 7: r[rd] = (uint32_t)((int32_t)r[rt] >> (r[rs] & 31)); break;
            case 8: next = r[rs]; break;
            case 9: { uint32_t t = r[rs]; r[rd] = npc + 4; next = t; break; }
            case 16: r[rd] = m->hi; break;
            case 17: m->hi = r[rs]; break;
            case 18: r[rd] = m->lo; break;
            case 19: m->lo = r[rs]; break;
            case 24: { int64_t p = (int64_t)(int32_t)r[rs] * (int32_t)r[rt]; m->lo = (uint32_t)p; m->hi = (uint32_t)((uint64_t)p >> 32); break; }
            case 25: { uint64_t p = (uint64_t)r[rs] * r[rt]; m->lo = (uint32_t)p; m->hi = (uint32_t)(p >> 32); break; }
            case 26: {
                int32_t n = (int32_t)r[rs], d = (int32_t)r[rt];
                if (d == 0) { m->lo = n >= 0 ? 0xffffffffu : 1; m->hi = (uint32_t)n; }
                else if (n == INT32_MIN && d == -1) { m->lo = (uint32_t)n; m->hi = 0; }
                else { m->lo = (uint32_t)(n / d); m->hi = (uint32_t)(n % d); }
                break;
            }
            case 27:
                if (r[rt] == 0) { m->lo = 0xffffffffu; m->hi = r[rs]; }
                else { m->lo = r[rs] / r[rt]; m->hi = r[rs] % r[rt]; }
                break;
            case 32: case 33: r[rd] = r[rs] + r[rt]; break;
            case 34: case 35: r[rd] = r[rs] - r[rt]; break;
            case 36: r[rd] = r[rs] & r[rt]; break;
            case 37: r[rd] = r[rs] | r[rt]; break;
            case 38: r[rd] = r[rs] ^ r[rt]; break;
            case 39: r[rd] = ~(r[rs] | r[rt]); break;
            case 42: r[rd] = (int32_t)r[rs] < (int32_t)r[rt]; break;
            case 43: r[rd] = r[rs] < r[rt]; break;
            default: bad = 1;
            }
            break;
        case 1: {
            int take = (rt & 1) ? (int32_t)r[rs] >= 0 : (int32_t)r[rs] < 0;
            if (rt & 16) r[31] = npc + 4;
            if (take) next = br;
            break;
        }
        case 2: next = (npc & 0xf0000000u) | ((w & 0x3ffffff) << 2); break;
        case 3: r[31] = npc + 4; next = (npc & 0xf0000000u) | ((w & 0x3ffffff) << 2); break;
        case 4: if (r[rs] == r[rt]) next = br; break;
        case 5: if (r[rs] != r[rt]) next = br; break;
        case 6: if ((int32_t)r[rs] <= 0) next = br; break;
        case 7: if ((int32_t)r[rs] > 0) next = br; break;
        case 8: case 9: r[rt] = r[rs] + (uint32_t)si; break;
        case 10: r[rt] = (int32_t)r[rs] < si; break;
        case 11: r[rt] = r[rs] < (uint32_t)si; break;
        case 12: r[rt] = r[rs] & imm; break;
        case 13: r[rt] = r[rs] | imm; break;
        case 14: r[rt] = r[rs] ^ imm; break;
        case 15: r[rt] = imm << 16; break;
        case 18:
            if (w & (1u << 25)) { if (!gte_op(m, w)) bad = 1; }
            else if (rs == 0) r[rt] = gte_read(m, rd);
            else if (rs == 2) r[rt] = rd == 4 ? (uint32_t)(int32_t)s16((uint32_t)m->cop2c[4]) : (uint32_t)m->cop2c[rd];
            else if (rs == 4) gte_write(m, rd, r[rt]);
            else if (rs == 6) m->cop2c[rd] = (int32_t)r[rt];
            else bad = 1;
            break;
        case 32: r[rt] = (uint32_t)(int32_t)(int8_t)load(m, ea, 1); break;
        case 33: r[rt] = (uint32_t)(int32_t)s16(load(m, ea, 2)); break;
        case 35: r[rt] = load(m, ea, 4); break;
        case 36: r[rt] = load(m, ea, 1); break;
        case 37: r[rt] = load(m, ea, 2); break;
        case 40: store(m, ea, r[rt], 1); break;
        case 41: store(m, ea, r[rt], 2); break;
        case 43: store(m, ea, r[rt], 4); break;
        case 50: gte_write(m, rt, load(m, ea, 4)); break;
        case 58: store(m, ea, gte_read(m, rt), 4); break;
        default: bad = 1;
        }
        r[0] = 0;
        if (bad) { m->error = "unknown instruction"; m->error_pc = m->pc; break; }
        if (m->error) break;
        m->pc = npc; npc = next;
    }
    return r[2];
}
