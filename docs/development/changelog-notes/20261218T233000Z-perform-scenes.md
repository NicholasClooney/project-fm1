---
subject: "feat(perform): compose and perform StoneAge scenes with recipe voices"
title: "Scene voices"
---

- `perform.py --scene town|battle|dungeon --seed N out.wav` composes a piece and renders it with lead, accompaniment, bass and drum voices built from the instrument recipes (`scene_voices.py`, `voices/<scene>-<role>.vced`).
