// Thin C wrapper around the msfa DX7 core (Apache-2.0, see LICENSE), written
// for project-fm1. One Part is one DX7 voice with 16 note slots, driven
// directly through Dx7Note (no MIDI parsing, no resonant filter).
// Mirrors the note handling and output scaling of msfa's SynthUnit.
#include <string.h>
#include <stdint.h>

#include "synth.h"
#include "freqlut.h"
#include "sin.h"
#include "exp2.h"
#include "pitchenv.h"
#include "patch.h"
#include "controllers.h"
#include "lfo.h"
#include "dx7note.h"
#include "aligned_buf.h"

namespace {
const int kSlots = 16;

struct Slot {
  int note = -1;
  bool keydown = false;
  bool live = false;
  Dx7Note dx;
};

struct Part {
  Slot slots[kSlots];
  int next = 0;
  Lfo lfo;
  Controllers ctrl;
  char patch[156];
};

double g_rate = 0;
}  // namespace

extern "C" {

void fm1_init(double sample_rate) {
  if (sample_rate == g_rate) return;
  g_rate = sample_rate;
  Freqlut::init(sample_rate);
  Exp2::init();
  Tanh::init();
  Sin::init();
  Lfo::init(sample_rate);
  PitchEnv::init(sample_rate);
}

// vced: the 155-byte DX7 voice (VCED), operator 6 first.
void *fm1_part_new(const uint8_t *vced) {
  Part *p = new Part();  // value-init: zero the Dx7Note state msfa leaves uninitialised
  memcpy(p->patch, vced, 155);
  p->patch[155] = 0x3f;  // all six operators on
  p->lfo.reset(p->patch + 137);
  memset(&p->ctrl, 0, sizeof(p->ctrl));
  p->ctrl.values_[kControllerPitch] = 0x2000;
  return p;
}

void fm1_part_free(void *part) { delete (Part *)part; }

void fm1_note_on(void *part, int note, int velocity) {
  Part *p = (Part *)part;
  for (int i = 0; i < kSlots; i++) {
    Slot &s = p->slots[p->next];
    p->next = (p->next + 1) % kSlots;
    if (!s.keydown) {
      p->lfo.keydown();
      s.note = note;
      s.keydown = true;
      s.live = true;
      s.dx.init(p->patch, note, velocity);
      return;
    }
  }
}

void fm1_note_off(void *part, int note) {
  Part *p = (Part *)part;
  for (int i = 0; i < kSlots; i++) {
    Slot &s = p->slots[i];
    if (s.keydown && s.note == note) {
      s.dx.keyup();
      s.keydown = false;
    }
  }
}

// Renders n samples (n a multiple of 64) as float mono into out.
void fm1_render(void *part, int n, float *out) {
  Part *p = (Part *)part;
  for (int i = 0; i < n; i += N) {
    AlignedBuf<int32_t, N> buf;
    for (int j = 0; j < N; j++) buf.get()[j] = 0;
    int32_t lfovalue = p->lfo.getsample();
    int32_t lfodelay = p->lfo.getdelay();
    for (int k = 0; k < kSlots; k++) {
      if (p->slots[k].live)
        p->slots[k].dx.compute(buf.get(), lfovalue, lfodelay, &p->ctrl);
    }
    for (int j = 0; j < N; j++) {
      int32_t v = buf.get()[j] >> 4;
      if (v < -(1 << 24)) v = -(1 << 24);
      if (v > (1 << 24) - 1) v = (1 << 24) - 1;
      out[i + j] = v / (float)(1 << 24);
    }
  }
}

}  // extern "C"
