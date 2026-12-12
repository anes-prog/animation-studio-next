# N02.02 — reusable visual operation adapter
Scope: synthetic single-scene Linux development previews under the approved R04 budget. No production profile, final-quality approval, API or publication.

## Implemented operation families
- Circle, rectangle, line, polyline, sampled curve; generic object data, not topic templates.
- Plain Pango text: one trusted DejaVu Sans system font, printable ASCII only, at most 80 characters, calibrated bounding-box height in logical units (size_px/120), left/center/right anchors. Font asset ID, metadata, byte count, SHA-256 and actual fontconfig match verified before native launch and again inside the worker. No user-controlled file paths; other assets and audio rejected. Development font only; no commercial clearance.
- Axes: numeric ranges and ticks, fixed 6x4 logical extent, no numeric labels, max 20 intervals per axis. Sampled curves are explicit logical points, not code/equation evaluation. No TeX, symbolic expressions, or physics solver.
- Groups: flatten local transforms recursively, multiply scale/opacity, sum rotations/z-index, derive world positions. Frozen schema disallows overlapping ancestor transform writes. Group styles, group relation endpoints and morphs inside groups remain blocked. Stable IDs are retained.
- Move, rotate, scale, fade, bounded variable tracks: absolute frame samples; half-open spans and terminal carry. Concurrent disjoint writes supported.
- Create: open line/polyline/curve stroke reveal via explicit arc-length prefix reconstruction using native VMobject points; closed, filled, text, axes and group creation remain unsupported; no repeated create.
- Style: explicit matching key sets, RGB interpolation and stroke width. No alpha-color or gradient interpolation, text/axes/group style events blocked.
- Morph: circle/rectangle leaf pairs, hidden destination template, same base pose and style, no other source/destination events or group/relation composition. Align copied points and interpolate; retain source identity; never render the destination as a second visible object.
- Orbit and follow_path: dependency-ordered absolute world positions; path follows piecewise-linear arc length, including static transformed source geometry. Animated relation endpoints and grouped relations deliberately blocked.
- Moving camera: concurrent absolute pan and zoom; 9:16 logical projection via Manim Camera center and frame extents; zoom 0.5–3. Camera recreated when pose changes. No 3D.
- Fixed trusted easing functions, geometry/transform/tick/z-index bounds checked before native allocation.

References (Manim CE 0.22.1): [VMobject](https://docs.manim.community/en/stable/reference/manim.mobject.types.vectorized_mobject.VMobject.html), [Mobject](https://docs.manim.community/en/stable/reference/manim.mobject.mobject.Mobject.html), [Camera](https://docs.manim.community/en/stable/reference/manim.camera.camera.Camera.html), [Text](https://docs.manim.community/en/stable/reference/manim.mobject.text.text_mobject.Text.html). No new library or lock changes.

## Verification
The source fixture generator defines four independent graph inputs; no special-case topic logic in the worker. Decoded-frame oracles independently check marker trajectories, morph area, group child transform, style color, path arc length, reveal width in a dedicated ROI (thicker stroke for compression legibility), visible label, camera projection/area and previous orbit. Exact 450-frame, 30 CFR, SAR, codec and full decode checks from N02.01 remain mandatory. Evidence is sample-based, not exhaustive visual or human review; no universal proof for arbitrary allowed combinations. Actual run metrics are retained separately.

The candidate registry is expanded, but approval remains empty; explicit development supervisor only. Native setup, process isolation and sampled resource monitoring retain N02.01 limitations. Final 1080x1920 pilot, full human playback, commercial rights, Windows, audio and production integration remain later gates.
