# N07.04 — optional generative media decision
**Decision: DEFER.** Generative image/video media are not required for the procedural scientific baseline. Do not install or invoke a model/provider; preserve the existing free-only/no-paid policy. This is a research decision on a draft branch, not new architecture approval or a benchmark.

## Evidence and selection (2026-12-13)
The actual N07.03 local probe has no physical GPU device, software Mesa EGL, a 4 GiB cgroup memory limit, and VTK 9.6.2 already installed. The user's production PC GPU/VRAM is not verified. A headless vector/3D render is not evidence that diffusion fits the same target.
| Candidate | Upstream evidence | Decision |
|---|---|---|
| Diffusers | Python pipelines with model offload, quantization and memory-speed tradeoffs; optimization does not guarantee fit | Defer a separate, pinned image-only worker until a real need and measured hardware. |
| ComfyUI | Separate Python environment, multiple GPU backends; CPU mode is slower. Node-based workflow | Defer; no unreviewed custom nodes, remote execution or hosted service. |
| FLUX.1-schnell | Model card: 12B parameters, Apache-2.0, 1–4 inference steps. BF16 transformer parameters alone are roughly 24 GB before auxiliary models/activations; this is a size estimate, not a minimum VRAM claim. Gated download requires acceptance of access terms. | Candidate for original non-evidentiary illustrations only; no download or inference. |
| Wan2.2-TI2V-5B | Model card: Apache-2.0; reference 720P single-GPU command with offload documents 24 GB VRAM. | Defer; not measured and no qualified GPU. |
| Wan2.2-T2V-A14B | Model card: Apache-2.0; reference single-GPU command documents 80 GB VRAM; optional external prompt extension exists. | Defer; no external prompt extension or model downloads. |

## Operational and quality rules
No claim that open model license makes inference free. Electricity, hardware, downloads/storage, GPU rental or API costs, runtime and failed jobs remain unmeasured; no paid service approved. Do not send project prompts, private research or credentials to external services. If later selected, use a separate worker with pinned model revisions, weight checksums, transitive dependency lock, local-only cache, explicit model license and access-terms review, known GPU/VRAM/free disk/RAM, secret-free offline runtime and hard wall/RSS/scratch caps. Prefer safetensors and trusted fixed adapters. Do not execute model-authored code or arbitrary ComfyUI custom nodes. Test a tiny illustration first with a measured budget, record wall/peak VRAM/RSS/disk/output hashes and rights; do not claim output commercial clearance from model license alone.
Keep equations, factual diagrams, physics, text and motion relationships procedural/verified. Generated illustrations are explicitly schematic/non-evidentiary and must pass scientific/editorial and rights review; never fabricate proof or replace required numerical motion. Preserve renderer fallback without generation: approved procedural capabilities or explicit unsupported result. No mandatory generative component.

## Official sources
- https://huggingface.co/docs/diffusers/en/optimization/memory
- https://docs.comfy.org/installation/system_requirements
- https://huggingface.co/black-forest-labs/FLUX.1-schnell
- https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B
- https://huggingface.co/Wan-AI/Wan2.2-T2V-A14B

No weights downloaded, no model installed, no model inference, no provider request, no paid action. Upstream task acceptance remains pending; task registry/main unchanged.
