"""Performance: how notes are played, kept apart from the score and the timbre."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Performance:
    vel_scale: float = 1.0     # global loudness multiplier on note velocity
    vel_exp: float = 1.0       # amp = vel_scale * vel**vel_exp  (1 = linear, F default)
    vib_depth: float = 0.016   # fractional frequency deviation (flute)
    vib_rate: float = 5.25     # Hz
    vib_delay: float = 0.45    # s before vibrato starts
    vib_ramp: float = 10.0     # 1/s growth rate after the delay
    glide_semitones: float = 0.0   # start this many semitones below, glide up (flute)
    glide_time: float = 0.06       # s time constant of that glide

    def amp(self, vel: float) -> float:
        return self.vel_scale * max(vel, 0.0) ** self.vel_exp
