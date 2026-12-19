---
subject: "feat(stone-age-fm-mk2): make the review page work on a phone"
title: "Review page on a phone"
---

- Narrow screens get one column, bigger buttons for the reference, play, ratings and tags, and no keyboard hints.
- Audio starts on the first tap (AudioContext resume plus a silent looping audio so iOS plays with the ring switch on silent); switching candidates by tap keeps the playhead.
- Checked at 390x844 in headless Chrome: no script errors, no horizontal overflow. Not tried on a real iPhone.
