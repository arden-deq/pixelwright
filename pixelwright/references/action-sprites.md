# Short whole-body action sprites

For a short game action, deliver a transparent native sprite sheet and its frame rectangles and hold times. Start with four or five distinct poses per action. A painted environment is optional. When the user wants a staged preview, composite it separately after the transparent sprites pass review.

## Choose poses that read at game size

1. Select one full-body model drawing. Fix the camera, native canvas, character scale, identifying colors and a few visible features. Mark the supporting sole and floor row on the empty canvas. A floor coordinate suffices for registration.
2. Pick the moments with the clearest changes in silhouette, weight or prop direction. The five-pose sword example uses guard, wind-up, overhead swing, low follow-through and recovery. For four poses, combine beats that read the same at native size. Give anticipation and recovery time to read and shorten the fastest pose.
3. Give each key-pose request the same model drawing, with its own pose and support-foot instructions. Generate independent whole-body cels in parallel when available. Draw hands and held props together. Draw interacting characters in one cel when their overlap or contact defines the action. Existing whole-body drawings can also supply the keys.
4. Align the entire cel to its intended foot placement with one uniform scale and translation. Preserve the common framing and palette. Review the silhouettes side by side and play them at the declared speed. If a key is ambiguous, redraw it or adjust its hold within the chosen frame budget. Keep the rejected drawing and the reason for the change.

## Place effects on the timed poses

When the action calls for an effect, use a transparent layer with the same frame size, origins and timing as the body. For a sword swipe, follow the drawn blade from the wind-up towards the active tip. Use a broad bright stroke at peak speed and a thinner broken wake in the follow-through. Leave the other effect slots clear. Inspect where the stroke meets the blade at native size and composite the weapon in front where it covers the trail. Check planted feet on the body layer so an effect near the floor does not become a foot landmark.

## Export and check transparency

Pack the native cels in playback order. With separate effects, also retain clean body and effect sheets so the game can composite them. Check that the saved cutouts reproduce the intended poses, frame rectangles and alpha, including empty FX slots. Compare each combined cel to the actual layer composition.

Review the isolated animation directly on transparency or on a temporary neutral viewer surface. For a transparent playback file, use a lossless RGBA animation such as APNG, then decode the saved frames and compare their RGBA pixels and durations with the sheet. A viewer checkerboard is only a display aid. Apply the usual grid audit to an integer nearest-neighbor enlargement using the declared alpha and palette profile. Both the sprite and its effects can be verified this way before any scenery exists.
