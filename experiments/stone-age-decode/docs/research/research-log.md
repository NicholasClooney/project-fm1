# Research log after the handover

Continues [../../handover/RESEARCH_LOG.md](../../handover/RESEARCH_LOG.md), which stays as imported ([decision](../decisions/keep-handover-verbatim.md)). Newest entry last. Read "Mistakes Claude made and corrected" there, and the mistakes noted here, before trusting a claim.

## 2026-12-23: t1 v3.6, bass and low keyboard as one voice

**The user's hunch:** the bar-start bass and the low keyboard are one instrument.

- Measured on the original: the bass notes have the low keyboard's overtones (within 1 to 2 dB of its low D), fade (8 to 12 dB/s), centre position and fast attack. The only clear difference is a slow, wide slide into pitch. The two never overlap. Confidence about 80%.
- v3.6 moves the 16 notes onto the keyboard voice: low D table transposed, measured slides, one fitted level per pitch (E2 +1.63 dB, G2 +1.33 dB). Nothing else changes. The FM1 scoop voice is no longer used for t1.
- Tone score per section, v3.5 then v3.6: bars 1-4 117 / 117%, 5-8 103 / 104%, 9-12 85 / 85%, 13-20 78 / 78%, 21-28 112 / 113%, all 98 / 98%. The score does not hear the change.
- **Mistake corrected:** the test reported 194 samples in bar 16 "touching the soft limiter". They were above its 0.85 knee, but the limiter only acts when the peak passes 0.999 and the peak was 0.9989 (0.997 in v3.6). Nothing was limited, so no level was changed.
- State: pending the user's ear. v3.5 stays the base until they confirm.
- Detail: [t1-v3.6.md](t1-v3.6.md).
