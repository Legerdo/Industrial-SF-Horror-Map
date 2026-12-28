# License scope and third-party notices

The root MIT license covers the repository owner's original software and associated documentation, and grants the same permissions for the owner's original art and audio **only to the extent that the owner holds the rights**. It does not sublicense third-party components, fonts, Epic technology or derivative portions covered by separate terms. No claim of ownership is made over third-party work.

| Component | Location / use | Terms |
| --- | --- | --- |
| Original gameplay code, procedural art/audio and project documentation | `Game/Source`, `Art`, `Tools`, `Tests`, original portions of `Game/Content` | MIT, subject to the exceptions below |
| Unreal Engine 5.9 | Separate installation; Epic template skeleton/animations restored locally | [Unreal Engine EULA](https://www.unrealengine.com/eula/unrealengine). [Local copy, dated 2026-12-10](Licenses/Unreal-Engine-EULA-2026-12-10.txt) |
| Epic-derived rig/skeleton data and associated suit exports/imports | `Art/lib/manny_bones.json`, `Art/out_skel/`, `Game/Content/Char/` and related derived portions | Unreal Engine EULA for Epic-derived portions; MIT for independently authored portions only |
| Poly Haven concrete textures | `Art/tex/polyhaven/`, `Game/Content/Tex/T_Conc*` and derivatives | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/); [Poly Haven license](https://polyhaven.com/license). Assets: concrete_wall_008, concrete_floor_worn_001, concrete_layers_02 |
| Noto Sans KR | Fixed rendered labels and text; no font file distributed | [SIL OFL 1.1](https://openfontlicense.org/) applies to font software |
| Bahnschrift, Consolas, Malgun Gothic | Fixed-word rendered signs/graphics and locally installed Windows font use; no font file or reusable glyph atlas distributed | [Microsoft font redistribution FAQ](https://learn.microsoft.com/en-us/typography/fonts/font-faq). No rights in font software or typeface are granted by this repository. |
| Third-party visual research | `references/manifest.json`, `REFERENCE_GUIDE.md` | Attribution/links only. Source images and contact sheets are excluded. No redistribution permission is claimed. |

The 128 stock mannequin assets are intentionally not shipped. The restore script verifies and copies the exact matching files from the user's own UE 5.9 installation. No Unreal Engine binaries, engine source, marketplace downloads, fonts or cooked game output are distributed.

NB-7 BRINEWORKS uses Unreal® Engine. Unreal® is a trademark or registered trademark of Epic Games, Inc. in the United States of America and elsewhere.

Unreal® Engine, Copyright 1998 – 2026, Epic Games, Inc. All rights reserved.

This independent project is not affiliated with or endorsed by Epic Games, Electronic Arts or Striking Distance Studios. Names of other games in the research notes identify references only.
