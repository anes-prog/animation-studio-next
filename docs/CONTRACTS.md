# Shared protocol v1 — R03.01 candidate (not frozen)
The authoritative planned design remains docs/plan/DESIGN_CONTRACTS.md. This branch introduces a candidate resolved-job schema, a synthetic orbit example and a separate offline semantic validator. It does not approve a renderer, change runtime budgets, or call a provider.

- Schema: schemas/protocol-v1.schema.json (Draft 2020-12; exact version 1.0).
- Fixture: examples/contracts/orbit-v1.json (schematic, not an orbital physics model).
- Parser: tools/validate_protocol_v1.py, rejects duplicate keys/nonfinite numbers, unknown properties, invalid references, cycles, invalid half-open frame spans and overlapping writes within its covered subset.
- Targeted test command from repository root with a reviewed jsonschema installation: `python -m unittest discover -s tests -p test_protocol_v1.py -v`.
- No executable expressions, arbitrary module selection or external network resolution. Input text is data only. Render-time paths must additionally be resolved beneath an owned work directory, checked for symlinks and verified by hash; this is not yet implemented here.
- Coordinates use the planned center-origin y-up logical frame; radians, frame intervals [start,end), 30/1 CFR and 48 kHz mono. Development parsing limits are not approved runtime ceilings.
- Exact version matching only. Incompatible versions reject; future minor changes require explicit migration and cross-repository fixture tests. No implicit compatibility claim.

## Open before freeze
Complete typed model and normalization/canonical hash specification and tests, audio/narration and timeline envelopes, complete asset and rights manifest contract, worker IO/results, budgets and error fixtures. Review group/relationship dependency and transform conflict semantics, numeric limits, invisible motion checks and frame-count mode distinction; validate path safety and capability coverage without silent fallback. Verify fixtures against the private control plane using only synthetic content and record a pinned renderer revision. Run targeted and affected regression on exact sources and record versions, commands, hashes and results before promoting TASKS and PROJECT_STATE. No R03.02 promotion or merge until acceptance.
