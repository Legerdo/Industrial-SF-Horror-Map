# Restore the source project

The public repository is a source snapshot, not a byte-for-byte backup of the original working directory. All game-specific Unreal assets, the saved level, project settings, C++ source and source art are retained. Engine, intermediate, cooked, staged, saved, cache and machine-local artifacts are excluded. Stock Epic template files are obtained from an installed copy of Unreal Engine rather than redistributed.

1. Install UE 5.9.0 (changelist 61469031) with the templates and feature packs option, Git (or a downloaded ZIP), Visual Studio C++ and the UE-compatible Windows SDK.
2. Clone the repository or extract the GitHub source ZIP. All committed binary assets are stored directly in Git; Git LFS is not required. The snapshot hash verification rejects missing or incomplete files.
3. Run `Tools/Restore-Project.ps1 -EngineRoot '<UE installation>' -VerifySnapshot -BuildEditor`. For Windows PowerShell, use the invocation in the root README.
4. Open `Game/Brineworks.uproject` and load `/Game/Maps/L_NB7`; Play in Editor.

The script uses `Templates/TemplateResources/High/Characters/Content/Mannequins` in the engine installation and the committed `mannequins.sha256.json` manifest. It verifies exact source bytes before copying. If the installed template version differs, obtain the matching UE build; do not substitute assets silently. The snapshot manifest covers Game/Content, Game/Source, Game/Config, the uproject and tracked Art payload, including locally restored stock assets. It is a baseline for the initial publication, not a restriction on later development.

## Build/package manually

With the editor closed, run from PowerShell:

```powershell
$UE = 'C:\Program Files\Epic Games\UE_5.9'
$Project = (Resolve-Path 'Game/Brineworks.uproject').Path
& "$UE\Engine\Build\BatchFiles\Build.bat" BrineworksEditor Win64 Development "-Project=$Project" -WaitMutex -NoHotReload
& "$UE\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun "-project=$Project" -noP4 -platform=Win64 -clientconfig=Development -target=Brineworks -build -cook -map=L_NB7 -stage -pak -iostore -compressed -package -archive "-archivedirectory=$((Get-Location).Path)\Build" -unattended -utf8output
```

For existing art/automation utilities, the original tool scripts were written for UE at `E:/UE_5.9`, Blender 5.2 and Windows fonts. The engine path in those legacy utilities may need adjustment; they are optional for opening and rebuilding the saved project. The restoration script and the commands above do not require those hard-coded paths.

The omitted reference images are research material only. Their original links and provenance remain in the reference manifest. Saved test logs, autosaves, experimental output and the previous packaged build remain local and are not needed to open the committed level. An exact historical backup of those local-only materials is outside this public snapshot.
