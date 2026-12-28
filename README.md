# NB-7 BRINEWORKS

**Industrial science-fiction horror environment · Unreal Engine 5.9 · C++**

An explorable brine-processing facility beneath the ice of Enceladus. Restore power, isolate steam, navigate a collapsed service spine, and return to the crew airlock through a connected three-level industrial complex.

![Separator hall — in-game capture](Docs/shots/play_06_hall.jpg)

![Engine](https://img.shields.io/badge/Unreal%20Engine-5.9.0-313131)
![Platform](https://img.shields.io/badge/Platform-Windows%2011-0078D4)
![Language](https://img.shields.io/badge/C%2B%2B-gameplay-00599C)
![License](https://img.shields.io/badge/License-MIT%20%2B%20third--party%20terms-green)

## In-game gallery

Captured from the current project on **2026-12-28** after the final recorded map and mesh edits. These are actual runtime screenshots, not concept art or generated marketing images.

| Service spine | Pump gallery |
| --- | --- |
| ![Service spine](Docs/shots/play_02_spine.jpg) | ![Pump gallery](Docs/shots/play_04_pump_gallery.jpg) |
| **Control room** | **Quarantine** |
| ![Control room](Docs/shots/play_08_control_room.jpg) | ![Quarantine](Docs/shots/play_11_quarantine.jpg) |
| **First-person HUD** | **Third-person view** |
| ![First person](Docs/shots/ui_06_play_hud.jpg) | ![Third person](Docs/shots/ui_08_third_person.jpg) |

[Full screenshot gallery and map cutaways](Docs/GALLERY.md)

## Features

- Continuous, multi-level environment with modular industrial architecture, environmental storytelling and connected traversal.
- First- and third-person perspectives, flashlight, interactive doors, valves, power and progression.
- Procedurally authored meshes, textures and audio; original C++ gameplay and UI.
- Nanite, Lumen, hardware ray tracing, virtual shadow maps and DX12/SM6.
- Runtime route tests, editor automation tests, art-generation tools and editable source assets.

## Restore and open the Unreal project

### Requirements

- Windows 11 and Git (or download the repository ZIP).
- **Unreal Engine 5.9.0**, launcher build changelist **61469031**. Install the engine's template and feature pack content (Third Person / high-quality character template).
- Visual Studio with the C++ game development workload and a Windows SDK supported by UE 5.9.
- A DX12/SM6-capable GPU; the original visual settings target hardware ray tracing.

Clone the repository. All committed assets are ordinary Git binary files; no Git LFS account or quota is required. GitHub's Code → Download ZIP also contains the full committed files.

```powershell
git clone https://github.com/Legerdo/Industrial-SF-Horror-Map.git
cd Industrial-SF-Horror-Map
```

Restore the stock Epic mannequin assets from your legally installed engine. Use the actual engine directory on your PC:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File Tools/Restore-Project.ps1 -EngineRoot "C:\Program Files\Epic Games\UE_5.9" -VerifySnapshot -BuildEditor
```

Then open `Game/Brineworks.uproject`. The startup map is `/Game/Maps/L_NB7`. Press Play in Editor. If the editor requests module compilation, allow it using the installed C++ toolchain.

The restore script checks the engine version, verifies all 128 expected stock mannequin files by SHA-256, and copies only missing files. It refuses to overwrite mismatching local files. `-VerifySnapshot` additionally compares the restored game and source-art files against the initial publication snapshot; omit that switch after intentionally editing assets. `-BuildEditor` compiles the project with UnrealBuildTool. See [restoration details](Docs/RESTORE.md).

## Repository layout

| Path | Purpose |
| --- | --- |
| `Game/Brineworks.uproject` | Unreal project entry point |
| `Game/Content/` | Saved Unreal map, assets and materials; exact committed versions |
| `Game/Source/` | Runtime C++ code and automation tests |
| `Game/Config/` | Project defaults |
| `Art/` | Procedural source, FBX, texture and audio masters |
| `Tools/` | Restore, build, import and game automation tools |
| `Tests/` | Runtime routes, performance and visual checks |
| `Docs/` | Design, licensing, restore instructions and screenshots |

Do not rebuild the art pipeline merely to restore the game: some generator sources are newer than the assets currently imported in the map. The committed Unreal content is the canonical playable snapshot. Art regeneration is a separate development activity.

## Restore verification

**Verified on 2026-12-28:** an independent GitHub clone passed Git object integrity and SHA-256 verification of all 1,613 restored project/source-art files. A separate clean clone of the identical source snapshot built with UE 5.9.0, loaded the map, and passed all 14 editor automation tests. [Verification record](Docs/VALIDATION.md).

## Status and limitations

Development prototype, not a production release. The original development log records 14 passing editor automation tests and a full 151-step gameplay route with no failures; the packaged build was Development, not Shipping. Known remaining issues include localized z-fighting, some decal edges and dark third-person suit lighting. Performance was evaluated on an RTX 5080 at 1440p; other machines and hardware controllers were not verified.

## License

Original work is MIT-licensed within the scope described in [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Epic-derived content remains under the Unreal Engine EULA, and Poly Haven assets remain CC0. Third-party reference images, engine installations, font files, generated builds and local caches are excluded. See [asset provenance](Docs/LICENSES.md).

This is an independent environment study, not an official product of any referenced game or studio.
