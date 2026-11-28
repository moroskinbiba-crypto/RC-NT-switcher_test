# RC / Nextendo Switcher

**Package version 0.3.1.** Ultrahand package with five actions for controlling the **RoomCircuit LDN autostart flag** and restoring its saved original state.

## Menu

| Action | Effect |
| --- | --- |
| **Nextendo** | Disable RoomCircuit `ldn_mitm` autostart |
| **RoomCircuit** | Enable RoomCircuit `ldn_mitm` autostart |
| **Включить все** | Enable every setting currently managed by this package |
| **Выключить все** | Disable every setting currently managed by this package |
| **Откатить все настройки плагина** | Restore the state captured before the first change |

All actions require holding **A**. A reboot is requested only after a verified state change. Selecting a mode that is already active does not reboot.

## Important: what “Nextendo” means in this package

This package does **not** invoke Nextendo Prelude and does **not** apply the full Nextendo network profile.

At present, it controls exactly one Atmosphère setting: whether RoomCircuit's `ldn_mitm` is launched at boot. Therefore:
- **RoomCircuit** creates/enables the RoomCircuit boot flag.
- **Nextendo** removes/disables that same RoomCircuit boot flag.
- The two “all” actions currently do the same thing as their corresponding single-mode actions because this package manages only one setting.

Nextendo Prelude is a separate application. Its official documentation says it switches between Nextendo Network and Nintendo's official servers by applying multiple Atmosphère settings and files (hosts, DNS MITM, PRODINFO handling, certificate trust, game patches, and more), then rebooting. This package deliberately leaves those files untouched. To actually enter Nextendo mode, run Prelude and select **NEXTENDO** there. Do not treat this package's **Nextendo** entry as a replacement for Prelude.

## What is changed

Only this file is managed:

```text
/atmosphere/contents/4200000000000010/flags/boot2.flag
```

Atmosphère documents `boot2.flag` as the per-program flag indicating that a program should be launched during the `boot2` process. RoomCircuit's build Makefile installs its sysmodule at Title ID `4200000000000010`, creates the `flags` directory and touches this flag.

The package verifies that the RoomCircuit sysmodule binary exists at:

```text
/atmosphere/contents/4200000000000010/exefs.nsp
```

It does not replace, delete or move `exefs.nsp`. The binary remains the user's installed version.

**Scope note:** the Atmosphère directory is on the SD card, not stored separately per emuMMC/sysMMC profile. The flag change therefore applies to boots that use this SD-card Atmosphère tree, including both emuMMC and sysMMC configurations that share the same SD root.

## Rollback behavior

Before the first mode action, the package records whether `boot2.flag` existed:
- original state ON → `state/v3_original_enabled.flag`;
- original state OFF → `state/v3_original_disabled.flag`;
- `state/v3_baseline.flag` confirms the snapshot is complete.

The snapshot preserves the marker's **presence or absence**, not arbitrary custom bytes inside it. Atmosphère treats this as a presence flag, and RoomCircuit's installer creates it as an empty file. Do not repurpose this path for custom data.\n\nThe snapshot is saved under:

```text
/switch/.packages/RC-NT-Switcher/state/
```

Rollback restores the saved ON/OFF state and leaves the snapshot in place, so it can be used repeatedly. To begin a new rollback history, remove the package's `state/` directory while the overlay is closed; the next mode action captures a new baseline.

The package can migrate the known snapshot markers from v0.2.0 on the next mode action. If the old snapshot is ambiguous or incomplete, mode changes are blocked rather than guessing.

## Install / update

1. Install RoomCircuit normally, including its Atmosphère sysmodule.
2. Download the ZIP from **Code → Download ZIP**.
3. Merge `switch/.packages/RC-NT-Switcher/` into the same path on the SD card. When updating, overwrite the three INI files but **keep the existing `state/` directory** so the rollback baseline survives.
4. Open **Ultrahand → Packages → RC / Nextendo Switcher**.

Requires **Ultrahand Overlay v2.6.0 or newer**. The package uses the current `;hold=true` directive and the current interpreter's `exec` behavior.

## Safety behavior

- Checks the RoomCircuit flags directory and `exefs.nsp` before making changes.
- Captures the baseline before changing the boot flag.
- Checks the actual result after `touch` and `delete`; Ultrahand's `touch` command is best-effort, so a failed file creation must not trigger a reboot.\n- Checks the live sysmodule with `module_is_active`; if the boot flag and process state disagree, it reboots to apply the selected state.
- Does not reboot when the desired state is already present.
- Blocks mode changes if the saved rollback markers are inconsistent.
- Never changes the RoomCircuit binary, its config, selected node, room data, or app data.
- Never changes Nextendo Prelude files or settings.

## Compatibility and limitations

The package does not check the installed RoomCircuit build against the current Atmosphère version. The presence of `exefs.nsp` only proves that a binary file exists, not that it is compatible or unmodified. Keep RoomCircuit and Atmosphère versions compatible.

The **Nextendo** menu entry only disables RoomCircuit autostart; use the official Prelude application to switch the actual network profile.

A reboot is required because Atmosphère reads the boot flag during startup. Changing the flag does not unload or launch an already-running sysmodule in place.\n\n**RoomCircuit reinstall/update note:** its current build/install Makefile creates `flags/boot2.flag`. Reinstalling the full SD package or applying a repair that restores this file can re-enable autostart. After such an update, choose **Nextendo** again if you want RoomCircuit autostart off.

## Developer verification

Run:

```sh
python3 -m unittest discover -s tests -v
```

Tests include a small host-side model of the command behavior verified against Ultrahand v2.6.0 source. They are not a substitute for testing the package on a physical Switch. See [the full audit](docs/AUDIT-2026-11-28.md).
