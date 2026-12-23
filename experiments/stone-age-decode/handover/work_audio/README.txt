Working audio that the render scripts read. Kept here so a new session can re-render without redoing hours of fitting.

GAME_AUDIO_t1_drum_layer_drums4.flac      t1's drum layer: slices of the ORIGINAL recording's drum-only bars. Game audio. Do not commit or publish.
GAME_AUDIO_t0_drum_layer_bars_1-20.flac   t0's drum layer for bars 1 to 20: the ORIGINAL recording's bars 1 to 4, reused bar by bar. Game audio. Do not commit or publish.
synth_only_t1_fm1_bass_v3_5.flac          t1's bar-start bass notes rendered on the FM1 simulator. Synthesized, no game audio.

The .gitignore in this folder ignores all of them. restore_workdir.sh turns them back into the WAV files the scripts expect.
