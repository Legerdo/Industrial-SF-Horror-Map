# Restoration verification — 2026-12-28

Tested source snapshot: `cfa7b1e1a18abdbe413c8c2a94d305e47d7c5b4f`.

| Check | Result |
| --- | --- |
| Clean local Git clone (no original build/cache directories) | PASS |
| Stock UE mannequin restoration | 128/128 SHA-256 matches |
| Complete project/source-art snapshot | 1,613/1,613 SHA-256 matches |
| BrineworksEditor Win64 Development build | PASS (18 build actions, UBT succeeded) |
| Startup map /Game/Maps/L_NB7 | PASS |
| Brineworks editor automation suite | 14 passed, 0 failed; process exit 0 |
| Missing-asset/linker error scan | 0 matches |
| Independent GitHub HTTPS clone | PASS (1,593 tracked files in tested source snapshot) |
| GitHub clone git fsck --full | PASS |
| Restoration from GitHub clone | 128 stock files and 1,613 snapshot files verified by SHA-256 |
| Screenshot gallery | 24 JPEGs decoded and visually reviewed |

Environment: Windows 11, Unreal Engine 5.9.0 (changelist 61469031), MSVC 14.44, Windows SDK 10.0.26100.0. Build and automated tests were executed in the clean local clone; the separate GitHub clone was compared against the identical source snapshot using the SHA-256 manifests. This report-only commit does not modify game/source-art payloads.

Automation results:

- Camera.ShoulderKeepsItsDistance
- Character.SuitFitsTheAnimations
- Interact.DoorNeedsItsEvents
- Interact.LeverFiresWhenTurned
- Map.IsComplete
- Render.RaysSeeTheRealGeometry
- Story.EventsFireOnce
- Story.ObjectiveFollowsProgress
- UI.EveryControlIsShownAndUnique
- UI.SettingsApplyAndPersist
- World.LampFlickerIsBelievable
- World.LightsAndRotorFollowPower
- World.SteamBlocksUntilIsolated
- World.SwitchboardFollowsPower

The restoration test used the editor's null rendering interface. The existing gallery represents actual earlier runtime captures of the same saved map and assets. A new full playthrough, Shipping package, physical controller test and other-PC test were not performed as part of restoration verification.

All committed assets are stored directly in Git; the initial Git LFS approach was abandoned when GitHub rejected the LFS upload due to the account budget. No paid LFS allocation was enabled.
