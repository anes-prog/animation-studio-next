# R01.02 — dependency license inventory review (development only)
Source: actual inventory.json from artifact 16575605547, verified SHA256 d89fe3573453ddbbd58e06aaa42f5790976028f30e927c1d35ddaa611c9fd0e0. These are observed metadata, not a legal opinion or verified full upstream notices. 32 installed distributions. Original inventory and available native copyright files must be preserved with the lock.
| Distribution | Version | Observed license metadata | Notice hashes |
|---|---|---|---|
| av | 19.0.2 | BSD-3-Clause | 3; bundled FFmpeg separate audit |
| beautifulsoup4 | 4.15.0 | MIT | 2 |
| click | 8.5.1 | BSD-3-Clause | 1 |
| cloup | 4.1.0 | BSD-3-Clause | 1 |
| decorator | 5.3.2 | BSD-2-Clause | 1 |
| glcontext | 3.2.0 | MIT | 1 |
| isosurfaces | 0.1.2 | MIT | 1 |
| manim | 0.22.1 | MIT | 2 |
| ManimPango | 0.7.1 | MIT | 1; native libraries separate |
| mapbox_earcut | 2.1.0 | ISC classifier | 1 |
| markdown-it-py | 4.3.0 | MIT classifier | 2 |
| mdurl | 0.1.2 | MIT classifier | 1 |
| moderngl | 5.13.0 | MIT | 1 |
| moderngl-window | 3.1.1 | MIT classifier | 1 |
| networkx | 3.7 | BSD-3-Clause | 1 |
| numpy | 2.4.2 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | 20 |
| pillow | 13.0.0 | MIT-CMU | 1 |
| pycairo | 1.29.2 | LGPL-2.1-only OR MPL-1.1 | 0; retrieve exact source notice |
| pydub | 0.25.1 | MIT | 1 |
| pyglet | 2.1.19 | unknown in collected metadata | 1; inspect exact upstream notice |
| pyglm | 2.8.5 | Zlib AND MIT | 3 |
| Pygments | 2.21.0 | BSD-2-Clause | 2 |
| rich | 15.0.0 | MIT | 1 |
| scipy | 1.18.1 | BSD-style text, inspect full notices | 5 |
| screeninfo | 0.8.1 | MIT | 1 |
| skia-pathops | 0.9.2 | BSD-3-Clause | 1 |
| soupsieve | 4.1.4 | MIT | 1 |
| srt | 3.5.3 | MIT | 1 |
| svgelements | 1.9.6 | MIT | 1 |
| tqdm | 4.70.1 | MPL-2.0 AND MIT | 1 |
| typing_extensions | 4.16.0 | PSF-2.0 | 1 |
| watchdog | 7.1.1 | Apache-2.0 | 3 |
Font: DejaVu Sans with Bitstream Vera notice and DejaVu changes in public domain; exact font SHA from inventory. No redistribution of font binaries in this commit. System Cairo/Pango/FFmpeg copyright records collected; bundled native libraries and source-build dependency metadata not automatically cleared. Pilot code original synthetic geometry/text. No commercial publication or profile approval. Before completing R01.02: review exact build deps for srt/pycairo/manimpango and bootstrap tool, resolve missing notices, record native package versions and reproducibility limits. Use actual upstream license text, not classifier inference. Windows remains NOT_RUN.