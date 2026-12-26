**English** · [Русский](ru/qa.md)

# Validate the build

One person or agent can run all checks. Inspect the actual output of the current iteration. Use a fresh `--out` directory for a new build. If a command fails, treat partial files as incomplete.

## Built-in checks

The builder checks local asset references, the MOC3 header, texture channels, clipping masks, finite coordinates, triangle winding and nonzero triangle area at every keyform and across 110 test poses. Read `checks.json`. A value of `core: null` means the validator checked generated geometry without loading the binary in Cubism Core. Pose counts do not measure artistic quality.

With `--core` the validator also loads the MOC3 and checks parameters, vertex counts, UVs, masks, draw order, opacity and deviation from the expected interpolated positions. Tolerances are 0.08 pixels for coordinates and 0.0001 for opacity. With `--editor` and `--core` together, it checks the CMO3 re-export in the same way. Load only trusted libraries.

## Visual review

Open `preview.html` directly in a WebGL browser. No server or network connection is needed. Select **EN** or **RU** in the header to change languages. Drag with the left mouse button to turn the head, right-drag to pan and scroll to zoom. Double-click to reset. Stop automatic movement to inspect individual poses. If a browser is unavailable, inspect `artwork.png` and numeric results and clearly identify untested motion.

| Action | Expected result |
|---|---|
| Compare the front view and silhouette to the reference at matching scale | The eyes, head shape, proportions, clothing and detail level match. |
| Sweep X and Y from −30 through zero to +30 | The crown stays smooth. Ears and hair remain attached, with no sudden motion. The neck stays anchored. |
| At both upper corners, open the mouth from zero to one and vary Z tilt | The chin stays recognizable, the jaw shows depth and the shadow remains inside the neck. |
| Close each eye separately, then both, and change gaze | The open eye stays steady. Irises stay round and behind the lids. |
| Check quiet speech and smiling | The mouth corners stay joined, with no doubled edge, abrupt jump or gap. |
| Hold the head still and sweep the hair slider | Roots and highlights stay aligned with their owners. Free ends move. |
| For full-body art, inspect both hands and legs, then zoom out | Fingers and elbows retain their shape. No seams, missing details or fabric intersections appear. |
| Run automatic motion against light and dark backgrounds | Transitions remain clean, with no new gaps or filtering artifacts. |

After each significant change, compare the affected poses with the approved reference again. The viewer simulates inputs. Test VTube Studio rendering, physics and live camera data separately.

## When VTube Studio looks different

1. Confirm which folder is loaded. From the skill directory run `python -B scripts/check_model.py <folder>`. Add `--against <second-folder>` to compare copies. If a folder contains multiple descriptors, specify the exact `.model3.json` file.
2. The script checks local references, the MOC3 header, textures, JSON, motion sounds and the matching profile's links to the model and icon. It compares SHA-256 digests and model IDs. Local profile settings may differ. It does not load Core, check every hotkey or inspect files outside the references.
3. Match pose, saved expression, physics, zoom, output size and background. For tracking-only defects, compare the raw tracker signal, its input mapping and the resulting rig parameter. Look for zero signals, overlapping mappings or a range that clips movement.
4. For seams that pull apart during bends at full resolution, inspect topology, masks, overlap and drawing order. For rectangular dark edges that appear only at reduced sizes, inspect the RGB values of transparent pixels. Filtering RGB and alpha separately can produce a different edge from filtering premultiplied colors.
5. After packing, `scripts/raster.py` extends color into fully transparent pixels inside each tile with an 8-pixel margin. It verifies alpha, visible RGB and the decoded PNG. If an external optimizer processed the atlas, check that it preserved the hidden color. Compare the semitransparent edge at full, half, quarter and eighth scale. Inspect both hands at the actual stream size.

## Delivery and installation

For playback, deliver the directory containing `.model3.json` and its referenced files. Supply the editable project separately when requested. The viewer embeds textures and geometry, so treat it as a copy of the artwork. Exclude private paths, tokens, recordings, caches, third-party libraries and content without permission to share.

For requested installations, locate the actual `VTube Studio_Data/StreamingAssets/Live2DModels` directory. Back up the current version outside it before replacing anything. Preserve compatible live `.vtube.json` preferences, ID, hotkeys and calibration. A different hash alone is insufficient reason to replace user settings. Verify loading and blinking in the application when available and when doing so will not interrupt the user. Leave network settings and previous models alone unless asked to change them.
