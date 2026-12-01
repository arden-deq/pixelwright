# Pixelwright

[English](README.md) · [한국어](README.ko.md) · Version 0.7.0 · [Apache License 2.0](LICENSE)

**Create game-ready pixel-art sprites and audit the grid, palette and transparency of the saved PNGs.** Pixelwright keeps a character's design and planted foot consistent across full-body drawings, then exports a transparent atlas and per-frame timing. [Action sprite workflow](pixelwright/references/action-sprites.md) · [Game-wide art contract](pixelwright/references/game.md)

## Action sprite examples

### Last Bell · a two-boxer exchange

![Two full-body boxers in gold and teal trunks exchange a straight and a hook](docs/examples/boxing-redraw/assets/boxing.gif)

Both fighters share each cel so glove contact, the defender's recoil and the release line up. This final **21-frame, 1.44-second** redraw adds the moment when the glove separates from the guard. The fighters share a 256×144 cell and an 88-color palette. The game atlas has a transparent background. [Transparent fighters](docs/examples/boxing-redraw/assets/fighters.png) · [Before and after](docs/examples/boxing-redraw/review/hook-revision.png) · [Production and review notes (Korean)](docs/examples/boxing-redraw/README.ko.md)

### Moonwatch · a five-pose sword swing

![A full-plate knight winds up, swings overhead with a broad cyan arc and recovers against transparency](docs/examples/knight-sword-keys/review/transparent-swing.png)

Five full-body poses carry the action from guard through wind-up, overhead swing, low follow-through and recovery. A broad cyan trail flashes for 60 ms on the third pose, then breaks into a narrow wake that meets the lowered blade. The loop lasts **0.60 seconds**. The transparent atlas holds **five 256×144 cells in one row**. Scenery can be added separately for a staged preview. [Knight and trail atlas](docs/examples/knight-sword-keys/assets/knight.png) · [Effects layer](docs/examples/knight-sword-keys/assets/fx.png) · [Frame timings](docs/examples/knight-sword-keys/assets/timing.json) · [Production and review notes (Korean)](docs/examples/knight-sword-keys/README.ko.md)

## Verification updates

- **Grid diagnostics** draw every row and column boundary. A separate detail view shows the outer edges of each cell when the full overlay is scaled down. [Grid detail](docs/examples/knight/4px/grid_detail.png)
- **Generation and repair** can be replayed with seeded variations in resolution, integer scale, palette and transparency. The published run records the inputs, failures and corrections for 32 pixel contracts, three layered scenes and an eight-frame walk. [Study records and reproduction steps (Korean)](docs/QUALITY_STUDY_ko.md)
- **Playback verification** decodes saved frames and compares their pixels and durations with the atlas. The knight checks also measure foot landmarks, blade-to-trail contact and the three poses with empty effect slots. [Independent verification](docs/examples/knight-sword-keys/review/independent.json)

## Main feature: pixel-art inspection

| Check | What it verifies |
| --- | --- |
| Dimensions and grid | The PNG matches the logical canvas multiplied by one integer scale on both axes, with the origin at `(0, 0)`. |
| Square cells | Every sample within each declared cell has exactly the same RGBA value. |
| Palette | The actual visible RGB count stays within the budget; an optional palette constrains exact RGBA values. |
| Transparency | Alpha follows the declared policy, including how hidden RGB under transparent pixels is handled. |
| Evidence | A JSON report, source/profile hashes, grid previews, and complete invalid-cell masks record the result. |
| Batch and CI | Multiple PNGs share one profile, with exit codes for acceptance, QA failures, and execution errors. |

Inspection preserves the input. Declare the intended grid before checking it. A technical PASS applies to those rules; silhouette, readability, and artistic quality still need visual review. Input must be a static PNG decodable into RGBA8. See the [full quality contract](pixelwright/references/quality-contract.md) for format limits and output details.

## Quick start

Requires **Python 3.12+**, Pillow, and NumPy. Run from the repository root:

```sh
git clone https://github.com/arden-deq/pixelwright.git
cd pixelwright
python -m venv .venv
```

Activate the environment:

```sh
# macOS / Linux
source .venv/bin/activate
```

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

Install the dependencies and inspect the included knight PNG:

```sh
python -m pip install -r pixelwright/requirements.txt
python pixelwright/scripts/pixelwright.py inspect docs/examples/knight/4px/rendered.png --profile docs/examples/knight/4px/profile.json --out-dir runs/knight-4px-audit-v1
```

This checks an existing **1024×1536 PNG** against a **256×384 logical canvas at 4× scale**, with 31 visible colors plus transparency. It does not generate or repair an image. Open `report.json` and `grid_overlay.png` in the output directory alongside the input PNG. Output directories must be new or empty; use a different name for each run.

## Pixelate a photo with a fixed palette

![NASA astronaut portrait on the left and the same portrait on a 64×64 grid on the right](docs/images/photo-pixelation.png)

The 512×512 photo on the left becomes 4,096 solid cells on the right. Each 8×8 block takes the palette color closest to its average RGB. The saved result uses all 16 colors in the example palette, with zero pixels outside it. [Original NASA photograph](https://github.com/scikit-image/scikit-image/blob/v0.25.2/skimage/data/astronaut.png) · [Example palette](pixelwright/examples/photo-palette.json)

```sh
python pixelwright/scripts/pixelwright.py pixelate photo.jpg --cell-size 8 --palette pixelwright/examples/photo-palette.json --out-dir runs/photo-8px
```

Open `native.png` for the one-pixel-per-cell image, `rendered.png` for the enlarged artwork, and `audit/grid_overlay.png` to inspect the grid. Partial cells at the right and bottom use all remaining source pixels. Set `--scale` to change the output cell size independently. [Color selection and output rules](pixelwright/references/photo-pixelation.md)

## Inspection example: one knight, two grids

![The same knight checked at 4×4 and 8×8 dots, with enlarged grid cells, a shared palette, and actual QA results](docs/images/knight-conditions.png)

Both PNGs are **1024×1536** and use the same **32 RGBA colors including transparency**. These are measured results from the saved images:

| Example | Logical canvas | Cell size | Uniform cells | Result |
| --- | --- | --- | ---: | --- |
| [Fine dots](docs/examples/knight/4px/rendered.png) | 256×384 | 4×4 px | 98,304 / 98,304 | [PASS report](docs/examples/knight/4px/report.json) |
| [Larger dots](docs/examples/knight/8px/rendered.png) | 128×192 | 8×8 px | 24,576 / 24,576 | [PASS report](docs/examples/knight/8px/report.json) |

Both inspections found zero nonuniform cells, partially transparent pixels, or samples outside the declared palette. Independent [4 px](docs/examples/knight/4px/verification.json) and [8 px](docs/examples/knight/8px/verification.json) records also confirm exact nearest-neighbor enlargement of the native images.

View the complete [4 px grid](docs/examples/knight/4px/grid_overlay.png) or [8 px grid](docs/examples/knight/8px/grid_overlay.png). Grid lines are separate diagnostic overlays; use the underlying PNG's report for exact color measurements. The [example files](docs/examples/knight/) preserve the profiles, source/derived images, and verification records. These results certify the inspected technical constraints, not automatic artistic acceptance.

The checker also writes a close-up with space between cells and around the crop. Open the [4 px detail](docs/examples/knight/4px/grid_detail.png) or [8 px detail](docs/examples/knight/8px/grid_detail.png) to see each edge at native display size.

## Declare a quality profile

Save the intended rules as `profile.json`:

```json
{
  "schema_version": 1,
  "name": "24px game items",
  "logical_size": "24x24",
  "scale": 8,
  "max_colors": 10,
  "alpha": "binary",
  "transparent_rgb": "exact"
}
```

This requires a **192×192 PNG with 8×8 px cells**, at most 10 visible RGB colors, and alpha values of 0 or 255. Strict profiles require a scale of at least 2. `transparent_rgb: "exact"` checks hidden RGB too; choose `"visible"` explicitly to normalize alpha-zero RGB during inspection. Optional `allowed_palette` restricts complete RGBA values. Adjacent cells can share a color and form irregular shapes.

Inspect one image or a batch under the same profile:

```sh
python pixelwright/scripts/pixelwright.py inspect input.png --profile profile.json --out-dir runs/audit-v1
python pixelwright/scripts/pixelwright.py batch item-a.png item-b.png --profile profile.json --out-dir runs/batch-v1
```

| Exit code | Meaning |
| --- | --- |
| `0` | All declared technical checks PASS. |
| `2` | At least one QA result is FAIL or REVIEW. |
| `1` | An input, profile, or execution error occurred. |

Geometry failures stop cell-color acceptance. Inspect the status, exact violation counts, and previews together. Each single-image audit writes `report.json` and grid diagnostics; a batch adds `batch.json` and separate numbered directories. Full artifact descriptions are in the [quality contract](pixelwright/references/quality-contract.md).

## Game contracts: one pixel size for a whole game

New in 0.7.0. A profile checks one PNG; a **game contract** (`game.json`) declares the shared grid, palette, sizes and style brief for a whole game. Technical checks and visual art review have separate results.

<picture>
  <source media="(max-width: 1279px)" srcset="docs/examples/demon-castle-sd/field-native.png">
  <img src="docs/images/game-native-field-preview.png" alt="Clean 384x288 SD RPG Maker field: a two-head knight, princess and demon king outside their castle">
</picture>

[Full-size PNG: 2304×1728, 6×](docs/images/game-native-field-6x.png). Wide screens use a 2× preview and narrower screens use 1×; all exports preserve the same native dots.

The [production sizes and layout were fixed before drawing](docs/examples/demon-castle-sd/design-contract.json): **32×32 tiles, 32×64 characters (1×2 tiles), a 192×128 castle (6×4 tiles), and a 384×288 map (12×9 tiles)**. Every asset is authored directly as native indexed cells using one 64-color palette plus transparency. Eyes, highlights, eyebrows and mouths are designed at their final game resolution. [Editable sources and validation record](docs/examples/demon-castle-sd/) document the native workflow.

<picture>
  <source media="(max-width: 479px)" srcset="docs/examples/demon-castle-sd/characters-2x.png">
  <source media="(max-width: 959px)" srcset="docs/examples/demon-castle-sd/characters-3x.png">
  <source media="(max-width: 1279px)" srcset="docs/examples/demon-castle-sd/characters-4x.png">
  <img src="docs/examples/demon-castle-sd/characters-6x.png" alt="Native-cell SD knight, princess and demon king at 6x: distinct expressions designed at 32x64">
</picture>

The character close-up enlarges the same native cells by 6× (4×, 3× or 2× in smaller windows). [Independent assets](docs/images/game-sd-assets-preview.png) · [Actual checker grid](docs/examples/demon-castle-sd/characters-grid_overlay.png).

<picture>
  <source media="(max-width: 959px)" srcset="docs/examples/demon-castle-sd/faces-3x.png">
  <img src="docs/examples/demon-castle-sd/faces-6x.png" alt="Authored facial cells: the knight's calm smile, princess's continuous U-shaped smile and demon king's smirk">
</picture>

These face crops preserve the authored **20×18 facial regions, 4×6 eyes and 5×3 mouth layouts**. The [expression preservation check](docs/examples/demon-castle-sd/face-preservation.json) compares authored cells, native PNGs, the composed map and actual browser pixels. It does not score artistic quality. This production path uses no high-resolution raster reduction or automatic palette remapping; the previous generated concepts remain historical references.

Thirteen independent 1× PNGs compose the **384×288 field**: three characters, a 192×128 castle, eight 32×32 terrain variants and a 28×6 contact shadow. The final 4× assets, 6× character close-up and 2× field preview are also audited as enlarged PNGs. [Visual review](docs/examples/demon-castle-sd/art-review.json) evaluates readability and coherence separately from technical PASS.

Run `python -m http.server 8000` from the repository root and open the [SD field demo](http://localhost:8000/pixelwright/examples/demon-castle-sd/). Arrow keys translate the static knight sprite; **R** resets and **F** toggles fullscreen. This is a composition example without walking animation frames. The [browser verification](docs/examples/demon-castle-sd/runtime-verification.json) covers asset loading, movement, collision, depth ordering and integer scaling. The actual browser image [matches the independent native composition](docs/examples/demon-castle-sd/composition-verification.json) and [passes the screen check](docs/examples/demon-castle-sd/runtime-clean-report.json).

The contract fixes:

- **Screen:** one base resolution (384×288 here), enlarged by whole numbers, with letterbox bars filling the rest of the window.
- **Pixel size:** every sprite, tile, effect, UI element and font drawn at 1×, so one image pixel is one game pixel.
- **Colors and sizes:** palette ramps, color budget, transparency and a canvas per kind of asset.
- **Style brief:** perspective, light direction, shading, outline, dithering, anti-aliasing, mood and reference assets. Artistic execution still needs visual review.
- **Runtime:** font size, animation rate, rotation policy, effect blending and engine.

`brief` turns the contract into rules for artists and image-generation prompts. The [example game](pixelwright/examples/demon-castle-sd/) declares every field.

```sh
python pixelwright/scripts/pixel_game.py brief --contract pixelwright/examples/demon-castle-sd/game.json
python pixelwright/scripts/pixel_game.py asset pixelwright/examples/demon-castle-sd/build/knight.png --category character --contract pixelwright/examples/demon-castle-sd/game.json --out-dir runs/knight-v1
python pixelwright/scripts/pixel_game.py intake new_enemy.png --category character --contract pixelwright/examples/demon-castle-sd/game.json --out-dir runs/intake-v1
python pixelwright/scripts/pixel_game.py screen capture.png --contract pixelwright/examples/demon-castle-sd/game.json --out-dir runs/screen-v1
```

**Before adding an asset**, `intake` places it beside native references. The [enlarged-knight comparison](docs/images/game-sd-intake.png) deliberately supplies a 2× export instead of a 1× asset; it [fails with `COARSE_PIXELS`, `PIXEL_SIZE_DIFFERS` and `CATEGORY_SIZE`](docs/examples/demon-castle-sd/intake-report.json).

**In the running game**, `screen` checks a lossless screenshot against the base-resolution grid. The representative field above is clean artwork. Its [actual grid diagnostic](docs/examples/demon-castle-sd/scene-preview-grid_overlay.png) is a separate image.

<details>
<summary>Intentional failure example: what the red character means</summary>

`?fault=1` deliberately draws a duplicate knight two screen pixels off the grid and adds a 50%-transparent rectangle. The [checker overlay](docs/examples/demon-castle-sd/runtime-injected-errors-overlay.png) fills nonuniform cells red and marks out-of-palette pixels magenta. The red character is a diagnostic highlight, not part of the clean artwork. See the [negative audit](docs/examples/demon-castle-sd/runtime-injected-errors-report.json).

</details>

| What the game got wrong | Code |
| --- | --- |
| An asset exported enlarged, or stretched in one direction | `COARSE_PIXELS` |
| Part of an asset, or a sprite, font or UI element on screen, drawn at 2× or more | `COARSE_REGION` (review) |
| Sub-pixel positions or camera, runtime rotation, linear filtering, mipmaps, fractional scaling | `CELL_NOT_UNIFORM` |
| Translucent or additive effects, tinting, color grading | `COLOR_OUTSIDE_PALETTE` |
| Bars that are not the letterbox color | `LETTERBOX_NOT_UNIFORM` |
| Colors, transparency, category size, dithering or outline against the style | `COLOR_OUTSIDE_PALETTE`, `PARTIAL_ALPHA`, `CATEGORY_SIZE`, `DITHERING_FOUND`, `OUTLINE_*` |

`viewport` prints the whole-number scale and bars for any window size. The [game contract reference](pixelwright/references/game.md) lists every field and code. [Engine settings](pixelwright/references/engines.md) covers Unity, Godot 4, Phaser 3, PixiJS, web canvas, LÖVE and GameMaker. Dot size is measured from color edges, so plain 1× art with only a few edges is reported for review rather than failed. Light, shading quality and mood are not measured; judge them from the side-by-side image.

## Use as an AI skill

Install the **entire `pixelwright/` folder**, including scripts, references, and examples:

| Host | Personal skill directory | Invocation |
| --- | --- | --- |
| Codex | `~/.agents/skills/pixelwright/` | `$pixelwright` |
| Claude Code | `~/.claude/skills/pixelwright/` | `/pixelwright` |

The host needs access to the original PNG and a Python environment with the dependencies installed. After loading the skill, a review request can be:

> Inspect this PNG as 24×24 logical pixels at 8× scale, with at most 10 visible colors and binary transparency. Show the original, grid overlay, and actual PASS/FAIL report.

For a game, start with the style:

> We're making a 384×288 SD RPG Maker-style field, with 32×32 tiles, 32×64 two-head characters and selective 1-pixel dark contours. Fix the final sizes before drawing and design expressions in native cells. Use the SD demon-castle game's shared palette and references. Show me the brief, then inspect a new 1× enemy beside the knight, princess and demon king.

Without the original file and a successful checker run, the result remains **unverified**. See [SKILL.md](pixelwright/SKILL.md) and the [platform compatibility guide](docs/COMPATIBILITY_ko.md) for installation and execution details.

## Features in development

The following workflows remain in development. This README introduces them briefly; their implementation notes, experiments, and limitations are in the linked documents.

| Feature | Development focus | Details |
| --- | --- | --- |
| Pixel-art generation and grid repair | Logical-canvas rendering and derived correction candidates that require reinspection. | [Creation](pixelwright/references/creation.md) · [Repair](pixelwright/references/quality-contract.md#artifacts-and-coordinates) |
| Palette editing | Reusable palettes, extraction, shading ramps, and remapping. | [Palettes](pixelwright/references/palettes.md) |
| Layer composition | Shared-grid composition with per-layer and final checks. | [Layers](pixelwright/references/layers.md) |
| External sprite-sheet validation | Palette, margin, and silhouette-size checks from sprite-gen PNGs and manifests. | [Atlas contract](pixelwright/references/external-atlases.md) · [Validation record](docs/VALIDATION_external_atlases_ko.md) |
| Animation and motion validation | Selected 2D designs, observed parts, frame consistency, and optional 3D pose guides. | [2D workflow](docs/SPRITE_2D_ko.md) · [3D workflow](docs/SPRITE_3D_ko.md) · [Progress](docs/SPRITE_REQUIREMENTS_AND_STATUS_ko.md) |

The sprite-sheet integration follows [sprite-gen](https://github.com/aldegad/sprite-gen)'s output contract. The [packaged upstream declaration](pixelwright/upstream-integrations.json) records its repository, license, tested version/commit, and `data_format` relationship with `runtime_required: false`. These development features do not imply production acceptance of generated artwork or natural motion. Published v0.7.0 archives remain unchanged; source builds may include these tools.

## Reproduce the quality study

From a source checkout or development kit, run the seeded contract, layered-scene and walking-sprite studies together. The verifier reopens the saved PNGs, checks the ordered evidence and compares the repaired results with the frozen inputs.

```sh
python tools/quality_study.py run --seed 20261201 --cases 32 --out-dir runs/quality-study-01
python tools/quality_study.py verify --out-dir runs/quality-study-01
```

The [study report and example artwork](docs/QUALITY_STUDY_ko.md) include the initial drafts, diagnoses, controls and measured outcomes.

## Validation and packaging

```sh
python -m unittest discover -s pixelwright/tests -v
python tools/package_skill.py --out-dir dist
python tools/package_skill.py --verify dist/pixelwright-v0.7.0.zip
```

Packaging produces an installation ZIP and a development-kit ZIP. The package verifier checks archive layout and SHA-256 coverage. The [v0.7.0 validation record](docs/VALIDATION_v070_ko.md) covers this release, earlier [validation records](docs/VALIDATION_v051_ko.md) document square-grid diagnostics, and the [design notes](docs/DESIGN_ko.md) explain the implementation.

## License and security

Pixelwright is licensed under **Apache License 2.0**. See [LICENSE](LICENSE), [NOTICE](NOTICE), and [SECURITY.md](SECURITY.md). The repository includes [CI](.github/workflows/ci.yml), [CodeQL](.github/workflows/codeql.yml), and [dependency update configuration](.github/dependabot.yml).
