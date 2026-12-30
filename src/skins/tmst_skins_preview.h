/* tmst.ui.skin-selector: the COSTUME panel's 3D preview (the user's request,
 * 2026-11-29: the fighter's model in its idle, as TTT1's arcade select shows
 * it, instead of captured meshes; docs/handoffs/handoff_skin_selector.md F4).
 *
 * A PS1-format fighter model (.3dm: a converted TTT1 one from the import; a
 * Tekken 3 one of its own works too, native = 1) with its textures (TIMs,
 * laid as the game lays a costume: pixels folded into the band at x 384,
 * palettes from row 504), posed by one frame of a TTT1 idle (57 channels,
 * <Name>-TTT1-idle.poses), drawn from the front in software into an ARGB
 * picture. The steps are the game's, replayed as tools/ttt1/model/simulate.py
 * (assemble: the 128-slot buffer, the cache, the welds halved) and
 * tools/ttt1/anim_model.py (the rows' hierarchy, the pose's rotations,
 * src/tekken3_ttt1_motion.c rotation()) do; a Tekken 3 model of its own turns
 * the pose into its bases (src/tekken3_ttt1_basis.h). The hands' rows take
 * their last position list (the fist). Built and tested alone. */
#ifndef TMST_SKINS_PREVIEW_H
#define TMST_SKINS_PREVIEW_H
#include <stddef.h>
#include <stdint.h>
#include "tmst_mips.h"
#ifdef __cplusplus
extern "C" {
#endif

enum { TMST_POSE_CHANNELS = 57, TMST_SINE_BYTES = 0x2800 };
typedef struct TmstModel TmstModel;
typedef struct TmstSkin TmstSkin;

/* A model and its textures (copied); NULL when they cannot be read.
 * tim_start: where the TIMs begin (0 a .tim, 48 a costume's archive). */
TmstModel *tmst_model_load(const uint8_t *model, size_t model_size, const uint8_t *tim, size_t tim_size,
                           size_t tim_start);
void tmst_model_free(TmstModel *m);
/* The hands' poses, 0 open .. 3 fist (3 by default), and the accessory bones'
 * springs (the costume's .acc: 'ACC1', 4 bones 18..21, or 6 with 22 and 23,
 * rows 25 and 26 on their own bone, and the bones those hang from; returns the
 * bones that swing), before tmst_model_frame. */
void tmst_model_set_hands(TmstModel *m, int first, int second);
int tmst_model_set_springs(TmstModel *m, const uint8_t *acc, size_t size);
/* An Expanded skin pack (F5: an EXTRA row): its mapping.bin and its atlas
 * (<name>.rgba, 'HDRGBA01', width, height, RGBA rows); anna: Anna's pack, its
 * tiles anchored by her face's (tekken3_anna_skin_match.h). NULL unreadable.
 * Set on a model (kept by the caller, freed after the model), its textures
 * drawn from the atlas wherever the renderer would (gpu_hd_texture_match.h
 * hd_map_find on the costume band: the tiles' pixels and palette hashed). */
TmstSkin *tmst_skin_load(const char *mapping, const char *rgba, int anna);
void tmst_skin_free(TmstSkin *s);
void tmst_model_set_skin(TmstModel *m, TmstSkin *s);
/* The triangles of the last drawing the skin's atlas textured (tests, the log). */
int tmst_skin_tiles_used(const TmstModel *m);
/* The pose's frame for the model: its centre and scale fixed from `pose`
 * (the idle's first frame), so the idle does not wobble in its box.
 * native: a Tekken 3 model of its own. sine: the game's table (0x8001E8C4,
 * TMST_SINE_BYTES). yaw: the model turned about the vertical (radians, 0
 * from the front), for the frame and every drawing after it. */
void tmst_model_frame(TmstModel *m, const uint16_t *pose, int native, const uint8_t *sine, float yaw);
/* One frame drawn into argb (w x h, cleared: 0 see-through), from the front.
 * aspect: a texel's width over its height on the screen (the game's 368 x 480
 * units shown 4:3 are 1.74 times as wide as tall): the model keeps its shape.
 * ss: ss x ss samples a texel (1 none), its edges half see-through where half
 * covered. Each drawing moves the springs a frame on: one a frame, in order.
 * Returns the triangles drawn. */
int tmst_model_render(const TmstModel *m, const uint16_t *pose, int native, const uint8_t *sine,
                      uint32_t *argb, int w, int h, float aspect, int ss);
/* The same with a Tekken 3 model's own pose (tmst_mips.h tmst_t3_pose: the
 * game's bones of its motion clip), for a Tekken 3 model (F4c). */
void tmst_model_frame_t3(TmstModel *m, const TmstT3Pose *pose, const uint8_t *sine, float yaw);
int tmst_model_render_t3(const TmstModel *m, const TmstT3Pose *pose, const uint8_t *sine, uint32_t *argb, int w, int h,
                         float aspect, int ss);
/* A Tekken 3 model's accessory springs (bones 18..21 on rows 21..24): the
 * game's blocks (0x8009623C + model * 24: six pointers, model = ID * 2 +
 * costume; 16 bytes each: +4 pull, +6 damping, +8 length, +10 gravity, as
 * tmst_model_set_springs's), the bones in mask swinging; slot the model's
 * (its solver's exceptions: Xiaoyu's hair only nods); before
 * tmst_model_frame_t3. Returns the bones that swing. */
int tmst_model_set_t3_springs(TmstModel *m, const int16_t blocks[4][8], unsigned mask, int slot);
/* How far two poses are, their joints' rotation matrices summed (an Euler
 * triple and its flipped twin are the same rotation): a loop's jump. */
float tmst_pose_distance(const uint16_t *a, const uint16_t *b, const uint8_t *sine);

#ifdef __cplusplus
}
#endif
#endif
