# M24 layered hit: known issues

M24 (layered percussion hit, see [the plan](m24-layered-hit-plan.md)) was paused after blind round 4. This lists the open problems and what was left unapplied.


## Known issues

- The sub layer starts with a hard step (a low click at every hit) in v2, v3 and v4: `render_sub` has t=0 at the click onset while `sub.json` has `t_on_ms = -17.2`, so the pre-onset rise is cut.
- The reviewer's doc fixes are not applied: the band-by-band table (the stack is worse than the hybrid in every band on this metric, not only above 3 kHz), the shared click tau versus the fast 4-10 kHz fall, params pinned at fit bounds, and the noise-layer accent band mapping.
- M24 was paused by the user after blind round 4, which was hard to tell apart. No verdict was recorded.
