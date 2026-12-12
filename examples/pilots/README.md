# N02.03 — original sine-cycle pilot (candidate)

## Design and mathematical source
16 seconds, 480 frames, silent, one scene. A rotating point and radius on a schematic unit circle above a phase-matched sine graph. Vertical displacement divided by radius is sin(theta), one period is 2pi. Shared phase advances uniformly. Lower dot follows the 60-segment sampled sine curve, with per-segment arc-length progress computed to preserve phase. No physics solver or claim of physical simulation. Original wording/layout and procedural shapes, no stock footage.

Sources: [OpenStax unit circle](https://openstax.org/books/precalculus-2e/pages/5-2-unit-circle-sine-and-cosine-functions), [OpenStax sine graphs](https://openstax.org/books/algebra-and-trigonometry-2e/pages/8-1-graphs-of-the-sine-and-cosine-functions). Source facts only, no copied illustration. Development font uses existing reviewed DejaVu Sans identity; capture actual SHA-256 and distribution copyright, [upstream terms](https://dejavu-fonts.github.io/License.html). No audio, voice, external images or music. Commercial release not approved.

## Budget and resolution boundary
User confirmed the next N02.03 step (preview followed by 1080x1920) on 2026-12-12. Continue within the existing R04 synthetic development pilot resource ceilings: 600 frames, 180 seconds per isolated worker, 2 GiB RSS, 3 GiB scratch, 2 CPUs, one worker at a time. No cap increase, paid service, production permission or publication. The new trusted local --resolution final option changes native raster size only; job-supplied arbitrary dimensions remain unavailable. Preview and final share exact canonical input, profile lock, frame grid and logical coordinates; distinct run roots and settings hashes.

## Acceptance
The first render passed the incorrectly widened CI bounds but failed the approved R04 gate. The corrected layout shifts the title/footer inward, narrows graph width, clarifies normalized height, and tests a stronger foreground mask (RGB distance from background >24) against the original bounds. No relaxation of acceptance criteria.
Technical candidate: exact CFR frames, full decode, matching checkpoint digest, marker position in all 480 frames of both versions, shared normalized phase, foreground bounds and title visibility samples. Common-grid tolerance 2 pixels, cross-resolution 2 pixels; original R04 foreground safe area x40..450 y90..775 at 540x960. Sampling curve analytic interpolation max y error bounded by R*(2pi/60)^2/8 logical units. Intended axis/radius overlaps documented. Full resolution rendered natively, not upscaled preview. Review human playback of exact final artifact hash and normalized silent-pilot rubric remains mandatory; automated checks or sampled contact sheet alone cannot close N02.03.

## Accepted corrected candidate
Owner confirmed full viewing and visual acceptance on 2026-12-12. See [hash-bound acceptance](../../docs/evidence/N02.03/acceptance.json) and [technical correction](../../docs/evidence/N02.03/correction-report.json). Human confirmation is separate from the assistant's documented rubric assessment. Silent development pilot only; no commercial or production release.
