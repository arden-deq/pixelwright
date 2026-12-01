# Strict static PNG contract

## Project profile

Use UTF-8 JSON. Unknown fields fail validation to catch misspelled constraints.

| Field | Rule |
| --- | --- |
| `schema_version` | Required integer `1` |
| `name` | Optional descriptive string |
| `logical_size` | Required `WIDTHxHEIGHT`, each 1..4096 |
| `scale` | Required integer 2..4096; rendered area at most 12,000,000 samples |
| `max_colors` | Optional 1..256 visible RGB colors in the actual source, not a sampled preview |
| `alpha` | `binary` (default): only 0 or 255; `opaque`: only 255; `any`: intentional translucency allowed |
| `transparent_rgb` | `exact` (default): compare every decoded RGBA channel; `visible`: normalize alpha-zero RGB to zero before comparison |
| `allowed_palette` | Optional array of 1..256 `#RRGGBB` or `#RRGGBBAA` entries. A 256-visible-color palette may include one additional fully transparent entry. Every decoded sample must belong, including transparent pixels. |

`render_size` is computed from `logical_size × scale`; it cannot conflict with a separately declared size. Audit does not infer a new grid, crop borders, rotate from EXIF, or resize input. The image origin is `(0,0)`. For sprite sheets, atlases and animations, declare the frame layout in a sprite spec and use `pixel_sprite.py check`; see [sprites.md](sprites.md).

Input is a static PNG decodable losslessly into RGBA8, including low-bit indexed/grayscale PNG. Animated PNG, non-PNG, and 16-bit channel PNG are rejected instead of silently inspecting a frame or dropping precision. The contract concerns decoded channel values, not gamma-corrected appearance or encoded PNG compression bytes. The source SHA-256 identifies the encoded bytes.

## Acceptance

`pass`: every declared technical rule holds. `review`: a measurement is inconclusive or needs a decision. `fail`: at least one technical rule fails. `error` is a batch item/aggregate execution error, not an art assessment.

Every exact nonuniform cell fails regardless of mean grid score or diagnostic tolerance. The profile interface always uses strict cells with zero tolerance. The ad hoc checker offers `--tolerance`, `--min-grid-score`, and `--relaxed-grid` for diagnosis; these settings cannot certify strict profile acceptance. Native 1× inputs require review because intra-cell fidelity has no independent samples. A controlled builder can supply construction evidence, while the final enlarged PNG still needs independent auditing.

`alpha: any` permits uniform semitransparent blocks. It does not permit different alpha values inside a cell. A visible RGB palette budget counts RGB separately from opacity; use `allowed_palette` to constrain full RGBA combinations.

## Artifacts and coordinates

- `report.json`: status, settings or contract, geometry, exact violation count, bounded coordinate samples, and source/profile hashes when the corresponding entrypoint supplies them.
- `grid_overlay.png` shows the source at its original size with red highlighting on cells whose RGBA varies. The boundary ink switches between light cyan and dark teal according to the source brightness. With invalid geometry, orange lines show the rounded partition and may coincide when the proposed cells are smaller than one source pixel.
- `grid_lines.png` is the transparent layer used for the overlay. On a valid grid it marks every in-canvas boundary at the declared spacing in both axes. The right and bottom exterior edges fall at the image width and height.
- `grid_detail.png` shows up to 24 × 24 whole cells with two-tone gutters and a closed exterior border. The checker copies the same highlighted source cells used for the overlay and uses equal integer nearest-neighbor magnification on both axes. The gutters occupy space between cells, so 1× source pixels are visible. Each axis has a 384-pixel budget before gutters or retains one whole source cell if it is already larger. `report.json` records the half-open logical crop and magnification in `grid_preview.detail`. The crop centers on the first nonuniform cell in row order, or the center of the canvas when all cells are uniform. Geometry failures produce only the approximate full-size grid.
- `violation_mask.png`: logical-size binary mask; white marks every exact invalid cell. Produced for valid geometry, including a black mask for 1× inputs.
- `logical_preview.png`: representative-cell preview for visual review. It is a derived diagnostic, not evidence that the original passed.
- `correction_prompt.txt`: targeted redesign guidance.
- `batch.json`: aggregate status and an entry for every explicit input; numeric subdirectories avoid duplicate-basename collisions.

Coordinates are zero-based from the top-left. Existing `source_box` arrays use inclusive end coordinates: `[x0,y0,x1,y1]`. Cell `(x,y)` spans `[x*S,(x+1)*S)` and `[y*S,(y+1)*S)` in half-open notation. Masks supply all invalid cells even when JSON samples are capped.

Show the clean PNG alongside `grid_overlay.png` with the logical size, physical cell size and technical status. Include `grid_detail.png` when the viewer scales down a large overlay or when a one-pixel grid leaves little room to see the artwork. Use the underlying PNG's report for exact RGBA equality. Historical overlays that sampled axes independently can look rectangular even when the audited cells are square. Regenerate those previews with the current checker.

Explicit `pixel_qa.py fix` additionally writes native/enlarged corrected PNGs, a comparison, an impact report and a post-repair report. It chooses a representative observed color in each cell, then enlarges it. Optional palette quantization and alpha thresholding can remove design details. Record both original and corrected statuses and visually review before adoption. Hashes and changed-pixel fractions establish provenance, not artistic safety.

All CLIs require an empty or nonexistent output directory. Choose a new run directory for each attempt. Input/output collisions and existing artifacts are rejected. Do not write unrelated files inside the output directory before auditing.

## Exit codes

| Command | 0 | 1 | 2 |
| --- | --- | --- | --- |
| `pixelwright.py inspect/batch` | All technical statuses pass | Invalid input, profile, or execution error | At least one fail/review, with no execution error |
| `pixel_qa.py inspect` | Pass; review unless `--fail-on-violation` | Execution error | Fail; review with `--fail-on-violation` |
| `pixel_qa.py fix` | Corrected technical pass; review unless strict exit requested | Execution error | Corrected fail, or review with strict exit requested |
| `pixel_build.py` | Export succeeded | — | Validation, execution, or argument parsing error |
| `pixel_sprite.py check` | Sheet, frames, animations and rig all pass | Invalid spec, profile, input, or execution error | At least one fail/review |
| `pixel_sprite.py list/build` | Valid plan or export written | Invalid spec, input, or execution error | Argument parsing error |

For CI use the profile interface. A `fix` exit code concerns the corrected candidate, and must not be cited as the original's status. CLI argument misuse may also return argparse's conventional code 2.
