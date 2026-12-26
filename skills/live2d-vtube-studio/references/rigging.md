**English** · [Русский](ru/rigging.md)

# Preserve the design in motion

The same principles apply to hand-built rigs. Treat the portable example as a starting point. Measure proportions and tune motion ranges for each new character.

## Neutral pose and proportions

Compare silhouettes at the same scale. Preserve eye height, lower facial proportions, the tips of the bangs, arm length, hemline and shoe shape. For a full-body design, measure shoulder, elbow, wrist, knee and sole positions in units of head height. When shortening legs, adjust the segments together to preserve the knee position and contact with the ground. Review a solid silhouette before checking the line art.

Paint hidden surfaces with enough overlap for relative motion and texture filtering. Apply the same deformation to shared edges of the fill, shadow and outline. Separate sleeves, arms and the front panel of the garment. Clip prints to the fabric.

## Flat-looking turns

1. Disable roll, breathing and secondary motion. Compare a 3 × 3 grid of `ParamAngleX/Y` poses against the front view. `scripts/rig.py` starts with five X keys and three Y keys. For abrupt transitions, try seven X keys in 10° increments and five Y keys in 15° increments. Watch the mesh size. A layer's keyform count is the product of its axis key counts.
2. With an authorized motion reference, measure eye centers, temples, ears, cheeks, jawline, chin, lips and locks of hair in neutral and at each key pose. Subtract neutral positions and normalize displacements by head width. Transfer the needed motion. Vertex indices and coefficients depend on the source topology.
3. In `project`, keep the skull silhouette stable while moving details at different depths. The nose tip leads the face. The far eye narrows and the projected eye spacing decreases. Align the eyes, nose and lips along a common transverse axis. When looking up, pivot near the ear canal. The near ear should rise less than the eyes and nose while remaining tucked under the temple.
4. Check whether both a measured landmark and the added projection already include foreshortening. Apply it once. In hierarchical rigs, check that child layers do not duplicate roll inherited from the parent.
5. For more precise profiles, model the jaw as horizontal sections. Store height, half-width r, center depth and front-to-back radius d for each section. For an ellipse rotated by θ, the projected half-width is `hypot(r·cos θ, d·sin θ)`. Fit the silhouette to the tangent points and interpolate between neighboring sections. Preserve the character's taper at the chin.

## Jaw and neck

- When the character looks up and sideways, measure lip center to chin height and the widths at 50% and 75% of that height. Compare with the front view at the same pitch. If the chin suddenly shrinks, link its rise to lip movement on the upper keys. Preserve the relationship through speech.
- For an inward dent, draw a chord from the chin tip toward the near ear. Measure the alpha contour at the quarter points and midpoint. Add a slight outward bow using `4t(1−t)`, where t runs from 0 to 1 along the chord. Increase the correction as the head lifts, especially on the near side. Adjust skin, ink and underside together. Leave the crown unchanged.
- For depth, place an underside layer with role `jaw` beneath the features. Increase visibility as the head tilts up and clip it to the face. Add separate cheek planes if the near side needs more definition. Fade them in smoothly.
- Anchor the neck to the torso. Clip the moving shadow under the chin to the neck. Keep the outline above the shadow when necessary. Test every angle for adequate overlap, visible gaps or shadows bleeding onto the hair.

## Hair and accessories

Move the crown, part and fringe roots over a common surface. Give the roots zero physics weight and increase it smoothly toward the free ends. Hold the head still and vary `ParamHairFront` between its extremes. Root movement indicates sliding. Motionless tips make the hair look stuck to the head.

Preserve the width of side locks near the ear by moving complete transverse rows. Tuck each root under an adjacent layer. Check the accessory attachment and temple junction on both sides. Paint small highlights into their locks. For separate gloss layers, match the owner's topology, vertex order, keys and mask to prevent slipping.

## Eyes and mouth

Test three stages separately. Drive the rig manually, inspect incoming profile values and then test actual camera tracking. Fix defects visible in the first stage before tuning the camera.

- Narrow the eye white and lids while keeping the iris round behind the mask. Substitute a separate closed-lid line when the lashes would collapse. Try both eyes at 0, 0.18, 0.55 and 1, then vary each independently. For viewers wearing glasses, check how glare and head rotation affect the raw signals. Preserve independent channels when filtering noise.
- Use matching mesh columns to keep mouth corners together. Preserve positive cavity thickness even on the closed key and hide it with opacity. Inspect the first visible opening, normal speech and full opening at different smile settings on both upper diagonals. For advanced speech, draw separate lips, teeth and tongue and drive them with a shared contour function. Author separate vowel shapes when needed.
- For a startled resting expression, inspect eyelids, brow height and mouth corners together. If `MouthOpen` stays near zero, compare raw rest, conversation and wide-open values before smoothing. Adjust the input range to measured values for weak responses. For a constant zero, check the tracker's own threshold. Keep microphone input off unless requested.

## Hands and feet

Match the reference's detail level. Avoid adding realistic nails, joint creases and highlights to simple anime line art. Keep the forearm and palm fill continuous. Overlap the roots of four fingers with the palm and place the thumb in front. Compare segment lengths and thumb orientation on both hands at rest.

Increase mesh density around joints. Use the same wrist center and matching sampling rows across overlaps. Curl fingers first, then rotate the whole hand. For complex rigs, use barycentric coordinates to measure drift between matching points at rest and at the extremes. Check triangle winding after mirroring, bracelet contact and clearance from clothing. If seams darken only when scaled down, check [texture filtering](qa.md).
