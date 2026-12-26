**English** · [Русский](ru/build.md)

# Artwork, project setup and export

## Choose the source

Identify which references define the appearance, palette and accessories, which show anatomy, and which demonstrate motion. Respect the approved design and avoid reopening choices the user has made.

- **Single illustration.** Locate the centerline, ears, eye centers, hairline, mouth, jaw and joints. Paint moving parts on separate transparent layers. Allow enough overlap for head turns and blinks. Restore clean skin behind the bangs, fill in the whites behind the irises and paint the mouth cavity behind the lips. For a new character, adapt the silhouette, hair, face, outfit and accessories. Replacing a comparison image does not change the rig.
- **PSD.** Export full-canvas, 8-bit RGBA layers of the same dimensions. Retain the original layer names, groups, masks and offsets for reference. Rasterize effects in a copy. The generator takes PNG files as input and writes a layered PSD.
- **Existing CMO3.** Make a versioned copy. Edit the tree, meshes, masks and physics in a compatible editor and export from there. The optional exporter creates a new project from the generated layers. It cannot automatically redraw an arbitrary CMO3.
- **MOC3 only.** Inspect the exported files, adjust the tracking profile and edit compatible textures while preserving UV coordinates and parameters. A substantial change in silhouette requires new meshes. Do not promise to recover the original editable project from the runtime.
- **Written brief.** Work in a copy of the skill, adapt `scripts/illustration.py` and run `init Portrait --name Portrait --redraw` with that copy. This optional route requires Pillow. The `draw()` function returns a back-to-front list of `(id, role, RGBA_canvas)` tuples. Pre-rendered sample layers are included in `assets/starter`.

## Import original artwork

Locate `avatar.py` relative to the skill directory. Keep generated files outside the skill. These commands assume that the current directory contains the `live2d-vtube-studio` folder.

```sh
python -B live2d-vtube-studio/scripts/avatar.py init Portrait --name Nova --from-art Layers
python -B live2d-vtube-studio/scripts/avatar.py build Portrait
python -B live2d-vtube-studio/scripts/avatar.py build Portrait --out Portrait/v02
```

Place only the required full-canvas PNGs in `Layers`. Use names such as `010_Face__face.png`, `020_WhiteR__eye_white.png` and `030_IrisR__iris.png`. Sorting is lexicographic, from back to front. Pad all numeric prefixes to the same width.

Use a unique, case-insensitive ID of up to 48 characters. Start with an ASCII letter and use only ASCII letters, digits, `-` and `_`. Write roles in lowercase. End eye and brow IDs with `R` for the character's right side (screen left) or `L` for the character's left (screen right). Test each wink separately to catch mirrored inputs.

| Role | Preparation and behavior |
|---|---|
| `back_hair`, `body`, `neck` | Separate the rear hair volume, torso and neck. The neck follows breathing while remaining stable during head turns. |
| `shadow`, `ear`, `face`, `jaw`, `blush` | Draw the neck shadow after the neck. Draw the ears behind the face and the underside of the jaw and blush over the face. |
| `eye_white`, `iris`, `lash`, `lower_lash`, `closed_eye`, `brow` | The white of the eye masks the iris. Paint highlights into the iris if desired. Draw the closed lid separately. Each eye has its own controls. |
| `nose`, `mouth`, `lip` | Draw a nose, a fully open mouth and a closed lip line. Match the centers and corners. Remove any resting lips from the face texture. |
| `fringe`, `side_hair`, `pin` | Separate bangs, long side locks and accessories. Anchor roots and leave the ends free. |
| `arm`, `hand`, `finger`, `leg`, `static` | Use these for arms, palms, individual fingers, legs and stationary pieces. See joint settings below. The example is a bust portrait. Draw the additional layers for full-body work. |

## Adjust project.json

`init` assigns a unique `modelID` to a new character. For revisions keep that ID and build into a fresh output directory. Artwork lives in `art`. Replace individual PNGs to edit the drawing. Each layer's `x` and `y` locate the top-left corner of its PNG on the canvas. Use zero for both on full-canvas layers. Preserve offsets for cropped pieces.

- **Landmarks.** Set `anchors.center` to the horizontal centerline, `eyeY` to eye center height, `eyeSpan` to the distance between eye centers, `chinY` to the chin tip, `mouthY` to the lip center and `faceWidth` to face width at eye level without hair. Coordinates are in source pixels from the top left. Measure them on the new drawing, especially for full-body models. The initial values only scale the example's proportions.
- **Motion.** `yaw`, `pitch`, `roll` and `sway` scale horizontal turns, vertical turns, head tilt and hair movement. Start at 1. The accepted range is 0 to 1.5. Adapt the projection functions in a working copy of `scripts/rig.py` if the silhouette differs significantly.
- **Layers.** `layers` defines draw order. Optional `grid` values specify 1 to 25 columns and rows. Set `mask` to the ID of an earlier layer. By default, each iris uses its corresponding eye white, `blush` and `jaw` use the face, and `shadow` uses the neck. Specify the exact ID when several masks qualify. Explicit `null` disables masking.
- **Hands.** For articulated hands, give the arm, hand and finger layers on one side the same wrist position, such as `"wrist": [490,645]`. Add the L or R suffix to each ID. Give each finger a base position such as `"knuckle": [488,684]`. Replace the sample coordinates with actual landmarks. `ParamWristL/R` and `ParamCurlL/R` work through sliders and optional bindings. The default face profile leaves them unassigned.
- **Limits.** Use up to 180 layers, 20 million canvas pixels and 8192 pixels per side. After cropping transparent borders, each piece must fit within 2032 × 2032 pixels. Split larger pieces along natural seams or scale the artwork and landmarks together. Save non-interlaced, 8-bit RGBA PNGs.

## Output and viewer language

The `build/<name>` directory contains the runtime, atlas pages, model descriptor, parameter names, icon, tracking profile and a `physics3.json` file for models with moving hair. The parent `build` directory contains a layered PSD, `artwork.png`, `checks.json` and a standalone `preview.html` with embedded geometry and textures.

The viewer interpolates the same keyforms as the exporter. Use **EN** or **RU** in the header to change languages offline. The initial language is English. For a Russian preview run `python -B live2d-vtube-studio/scripts/avatar.py build Portrait --out Portrait/ru --lang ru`. The browser remembers language choices when storage is available. The language option affects the viewer only.

Keep `art` and `project.json` for future builds. Edits to the exported PSD or tracking profile do not automatically flow back into the source project.

## Optional CMO3 export and Core verification

Use `--editor` and `--core` independently or together. The standard build requires neither. The editable export was tested with JDK 21 and the Windows x64 JAR from [Umamo 0.6.0](https://github.com/umamoorg/umamo/releases/tag/v0.6.0). The exporter checks its SHA-256 digest against `3F25639E752845C828374227B22842BA02748A39F5E5976F0D9424975C942F15`.

For runtime verification, provide a trusted local Cubism Core library such as `VTube Studio_Data/Plugins/x86_64/Live2DCubismCore.dll` from VTube Studio. Match the Python and library architectures. In PowerShell, set the variables below to the actual skill directory, library, JAR and JDK paths.

```powershell
python -B "$skill/scripts/avatar.py" build Portrait --out Portrait/v03 --core "$core" --editor "$jar" --jdk "$jdk"
```

`--jdk` points to the JDK root. Omit it if both java and javac are on PATH. The exporter creates a blank project, binds the original layers and atlas pages, saves the CMO3, reopens it and writes a diagnostic `proof.moc3`. With `--core` the validator checks the re-exported geometry too. Deliver the primary MOC3 from the model directory.

This rig uses direct ArtMesh keyforms. Add a custom deformer hierarchy, editor physics or complex speech shapes separately when needed. A third-party round trip does not establish compatibility with the official Cubism Editor.
