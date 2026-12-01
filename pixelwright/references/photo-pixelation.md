# Pixelate a photograph

Run from the skill directory with a still JPEG, PNG or WebP, an input cell size in pixels and a Pixelwright palette. Use a new or empty output directory.

```sh
python scripts/pixelwright.py pixelate photo.jpg --cell-size 8 --palette examples/photo-palette.json --out-dir photo-8px
```

The palette's `colors` object maps names to distinct `#RRGGBB` or `#RRGGBBAA` entries. A photo can use any subset of those colors. [Example palette](../examples/photo-palette.json)

## Grid and representative color

1. Apply the camera's EXIF orientation, then divide the photo into square cells starting at the top left. With a cell side of 8, a 17×10 image produces a 3×2 grid. The bottom-right cell uses its two available samples.
2. For an opaque photo and palette, take the mean of the cell's decoded RGB channel values. Select the palette entry with the smallest squared RGB distance to that mean. Equal distances use the order of the entries in `colors`.
3. For images or palettes with transparency, first keep the entries whose alpha is closest to the cell's mean alpha. Among those, use the same RGB distance rule, weighting source samples by alpha. Fully transparent samples contribute no RGB weight. The chosen palette entry supplies all four output channels.
4. Write one native pixel for each cell, including partial edge cells. Enlarge each one to a full square with nearest-neighbor sampling. By default the output cell side matches the source cell side, with a minimum of 2 and an upper bound set by the audit's pixel budget. Set `--scale` to choose a specific enlargement.

## Output and verification

Use `native.png` as the 1× asset and `rendered.png` for the enlarged version. The tool reopens the rendered PNG and checks every cell for uniform RGBA, exact palette membership and the geometry declared in `profile.json`. The saved `audit/report.json` includes the results and hashes for the photo and palette. Open `audit/grid_overlay.png` for the grid view.

Each logical axis supports up to 4,096 cells. The enlarged image must fit the 12-million-pixel audit limit. Increase `--cell-size` for a coarser grid or decrease `--scale` to retain the grid with a smaller preview.
