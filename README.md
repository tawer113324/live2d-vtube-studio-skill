**English** · [Русский](README.ru.md)

# Live2D for VTube Studio

[Install in Codex](#install-in-codex) · [Try the example without Codex](#try-the-example-without-codex) · [Create your own character](#create-your-own-character)

![Hitori turns her head, speaks and winks in a looping Live2D animation](docs/hitori.webp)

*Hitori is shown here as an animation only. The tutorial uses a separate character.*

Create a Live2D avatar from layered artwork with a single Codex agent, or run the included Python tools directly. The skill includes an original 28-layer portrait, a MOC3 exporter and an offline WebGL viewer. The basic build uses only the **Python 3.10+ standard library**.

## Install in Codex

Ask Codex to install the [skill folder](skills/live2d-vtube-studio).

```text
Install the skill from https://github.com/tawer113324/live2d-vtube-studio-skill/tree/main/skills/live2d-vtube-studio
```

For manual installation, [download the ZIP](https://github.com/tawer113324/live2d-vtube-studio-skill/archive/refs/heads/main.zip), extract it and copy the entire `skills/live2d-vtube-studio` folder into `~/.codex/skills/`. If you set `CODEX_HOME`, use its `skills` directory instead. Start a new chat. If the skill is missing, restart Codex.

Attach your artwork and try this prompt.

> Use $live2d-vtube-studio to build an avatar from my drawing. Keep the character’s face and outfit. Check head turns, blinking and speech, then show me the interactive preview. Work as a single agent.

## Try the example without Codex

Run both commands from the repository root. Substitute `python3` if needed.

```sh
python -B skills/live2d-vtube-studio/scripts/avatar.py init MyProject --name Avatar
python -B skills/live2d-vtube-studio/scripts/avatar.py build MyProject
```

Open `MyProject/build/preview.html` in a WebGL browser. Drag to turn the head, scroll to zoom and double-click to reset. Select **Auto** to play a test sequence.

The viewer starts in English. Use **EN** or **RU** to switch languages without resetting the pose. The browser remembers your choice when local storage is available. To start a new preview in Russian, append `--lang ru` to the build command.

| Output | Location |
|---|---|
| VTube Studio model with MOC3, textures and tracking profile | `MyProject/build/Avatar/` |
| Source layers and build settings | `MyProject/art/` and `MyProject/project.json` |
| Layered artwork | `MyProject/build/Avatar.psd` |
| Mesh checks across keyforms and 110 test poses | `MyProject/build/checks.json` |

For the next iteration, use a fresh output directory, such as `build MyProject --out MyProject/v02`. Install the model in VTube Studio separately.

## Create your own character

Follow the [artwork and build guide](skills/live2d-vtube-studio/references/build.md) for PNG naming, drawing order, clipping masks and facial landmarks. If you have a single flat drawing, separate the moving parts and paint the hidden areas before rigging.

The [rigging guide](skills/live2d-vtube-studio/references/rigging.md) covers jaw shape, hair roots, eyelids, lips and hands. The [validation checklist](skills/live2d-vtube-studio/references/qa.md) helps diagnose seams and differences between the preview and VTube Studio.

Optional CMO3 export requires JDK 21 and Umamo 0.6.0. Binary verification requires a local Cubism Core library. These dependencies are not bundled. The preview interpolates keyforms. Test live camera tracking in VTube Studio.

## License

The [MIT License](LICENSE) covers the skill, documentation and starter portrait. It excludes the Hitori animation.

Hitori uses a custom drawing and an adapted rig from [Kurisu 08](https://github.com/Linaqruf/kurisu-04) by @linaqruf_ × Astra · STEINS;GATE fan model.
