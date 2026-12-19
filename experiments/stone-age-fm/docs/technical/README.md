# Technical docs

Architecture, interfaces, data formats. One topic per file; add a line here for each.

- [StoneAge scenes](stoneage.md) — Generate and check track-based and eight-bar game music loops.
- [EVE style](eve.md) — half-time pads and RAM voice selection.
- [FM1 drawbar organ](fm1-organ.md) — RAM voice, audition and carrier probes.
- [Mac emulator backend](mac-emulator.md) — render on a Mac emulator with several voices; what the FM1 can match.
- [Marinas lab tooling](marinas-lab.md) — excerpt selection, overnight runner and clustering for the Stone Age instrument library.
- [Marinas metrics](marinas-metrics.md) — six-axis scoring, equal loudness and blind A/B pages.
- [Marinas G fit](marinas-g-fit.md) — score/timbre/perf/renderer split, two-level fit, F vs G table.
- [Composer grammar](composer-grammar.md) — JSON schema of the rules `composer.py` reads.
- [Performance](performance.md) — render composed multi-channel MIDI to WAV, one FM voice per layer.
- [Composer](composer.md) — grammar driven piece writer, MIDI output, originality check.
- [Blind listening](blind-listening.md) — local page to judge M23-1 candidates by ear, shuffled and loudness matched.
