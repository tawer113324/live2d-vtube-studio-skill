---
name: live2d-vtube-studio
description: Create and edit anime-style Live2D avatars for VTube Studio from drawings and PNG layers. Use for rigging, head turns, eyes, lips, hair, hand seams, offline previews, MOC3 and PSD export, or troubleshooting existing models.
---

# Live2D for VTube Studio

**English** · [Русский](references/ru/guide.md)

Use a separate project directory. The skill includes an original 28-layer portrait, an ArtMesh compiler, validation scripts and an offline viewer. A basic build requires only Python 3.10+ and its standard library. The preview needs a WebGL browser. Use VTube Studio to test the exported model with live tracking.

## Work as one agent

Complete the entire workflow yourself by default. Only launch subagents if the user explicitly requests them. The scripts run sequentially without calls to AI services. Respond in the user's language. For Russian instructions, use the [Russian guide](references/ru/guide.md) and its linked references.

1. Identify the approved design, scope and required layers. Read only the relevant references.
2. Prepare the artwork and facial landmarks. Build the first version and compare the front view with the approved drawing.
3. Review the rendered result independently of your intended changes. Follow the [validation checklist](references/qa.md). For each defect, record its location, pose and reproduction steps.
4. Isolate one mechanism at a time, repeat the same test and keep the last good build. Finish when the result meets the brief and passes the available checks. Report anything you could not verify.

## Quick start

Locate `scripts/avatar.py` relative to this file. These examples assume the current directory contains the unpacked `live2d-vtube-studio` folder. For an installed skill, use the actual path to the script. Use the local Python 3.10+ executable.

```sh
python -B live2d-vtube-studio/scripts/avatar.py init MyProject --name Avatar
python -B live2d-vtube-studio/scripts/avatar.py build MyProject
```

Open `MyProject/build/preview.html`. Drag to turn the head, check smiling and independent blinks, and inspect both upper diagonals. The viewer starts in English. Use **EN** or **RU** to switch in place. Pass `--lang ru` to `build` to start a new viewer in Russian. The browser remembers the choice when local storage is available.

`MyProject/build/Avatar` contains the VTube Studio runtime. Its parent directory contains the layered PSD, a composite PNG, the viewer and `checks.json`. Installation is separate. Use `--out MyProject/build-02` for the next iteration.

## Choose a workflow

- **New character.** Read the [artwork and build guide](references/build.md). Import prepared layers with `init --from-art`. For a single drawing, paint separate overlapping pieces and define landmarks first. For a written brief, adapt a working copy of `scripts/illustration.py` or create original layers. Treat the bundled example as a tool check. Compare the finished character with the requested design.
- **Existing model.** Identify the available source files, such as a CMO3, a PSD, a project from this generator or a runtime alone. Inspect the folder with `python -B scripts/check_model.py <folder>` from the skill directory. Preserve manual edits and the model ID when updating. For `--against` and the limits of each check, see [validation](references/qa.md).
- **Flat rotation, collapsing chin, floating bangs, neck movement, blinking, mouth or finger defects.** See the [rigging guide](references/rigging.md). Reproduce the symptom with fixed inputs, change one mechanism, then check the pose and the transition through it.
- **Editable CMO3.** Use `scripts/EditorExport.java` through the [optional export path](references/build.md). This requires external JDK 21 and Umamo installations.

## Before delivery

Distinguish appearance references from anatomy and motion references. Preserve the chosen style and outfit. Limit targeted fixes to affected areas.

Run the relevant [checks](references/qa.md). Compare the front view, diagonals and motion with the reference. Review masks, transitions and silhouette at streaming size. Fix visible defects. Say exactly what was tested in the browser, Cubism Core, the editor and VTube Studio. Distinguish simulated motion from live tracking. Install or publish only when requested.
