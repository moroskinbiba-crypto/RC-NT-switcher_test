# RC / Nextendo Switcher

**Package version 0.4.0.** This is a guided Ultrahand package. It manages RoomCircuit's `ldn_mitm` boot autostart and provides read-only diagnostics for the Prelude network settings.

## Important: there are two separate systems

- **Nextendo Prelude** applies the actual Nextendo / Nintendo network profile. It manages the active hosts file, DNS MITM settings, emuMMC PRODINFO policy, certificate trust resources and game-related components.
- **RC / Nextendo Switcher** manages only whether RoomCircuit's LDN sysmodule starts at boot, using Atmosphère's `boot2.flag`.

The current public Prelude NRO is a separate Homebrew Menu application. Its main menu performs the profile operation after the user selects a mode; it does not expose a documented command-line profile API. Ultrahand's `open` command opens overlay (`.ovl`) files, not arbitrary homebrew NROs. Consequently, this package cannot honestly claim to invoke Prelude or apply its profile in one button press. See [the architecture note](docs/PROFILE-SWITCH-ARCHITECTURE.md).

## Menu

| Entry | Actual effect |
| --- | --- |
| **Nextendo** | Disable RoomCircuit LDN boot autostart. Then run Prelude and select **NEXTENDO**. |
| **RoomCircuit** | Enable RoomCircuit LDN boot autostart. Prelude's network profile is not changed. |
| **Включить все** | Enable the only setting currently managed here: RoomCircuit LDN autostart. |
| **Выключить все** | Disable the only setting currently managed here: RoomCircuit LDN autostart. |
| **Откатить все настройки плагина** | Restore the saved original ON/OFF state of RoomCircuit's boot flag. |
| **Диагностика сети** | Read-only view of DNS MITM and PRODINFO values used by Prelude. |

All five state-changing entries require holding **A**. A reboot is requested only after a verified state change. The diagnostics submenu does not write anything.

## Correct two-stage switching

### To Nextendo

1. In Ultrahand, select **Nextendo**. This only disables RoomCircuit LDN autostart and reboots if required.
2. Open **Homebrew Menu → nextendo.nro**.
3. Select **NEXTENDO** in Prelude and allow it to apply the profile and reboot.
4. If Nextendo still reports `2123-0011`, inspect `/prelude_trace.txt` and the read-only **Диагностика сети** tables. Do not hand-edit PRODINFO or delete hosts files.

### To RoomCircuit

1. Run Prelude from Homebrew Menu and select **NINTENDO** to remove the Nextendo-managed profile and restore Prelude's Nintendo baseline. Prelude may ask how to handle emuMMC PRODINFO; make that choice in Prelude itself.
2. After Prelude reboots, open Ultrahand and select **RoomCircuit**. This enables RoomCircuit LDN autostart and reboots if required.
3. Open RoomCircuit and verify its server/node connection. RoomCircuit provides online **Local Wireless** multiplayer; it is not a replacement for Nintendo's official online services.

The two-stage flow is deliberate: this package must not guess or recreate Prelude's hosts, certificate, DNS or PRODINFO operations.

## Diagnostics for Nextendo error 2123-0011

The current Prelude source logs this exact warning when setting `blank_prodinfo_emummc=0` fails:

```text
29 WARN: iniSetBlankProdinfoEmummc(false) a echoue -> risque 2123-0011
```

This applies to emuMMC. In Nextendo mode, Prelude expects the emuMMC value to be `0`; the Nintendo mode uses a separate PRODINFO policy. The **Диагностика сети** submenu displays:

- `enable_dns_mitm`
- `add_defaults_to_dns_hosts`
- `blank_prodinfo_emummc`
- `blank_prodinfo_sysmmc`

Expected Nextendo values from the current Prelude source are DNS MITM enabled, Atmosphère default DNS hosts not merged, and `blank_prodinfo_emummc=0` on emuMMC. The diagnostic display only reads these values; it never changes them.

Prelude selects the hosts file for the active environment. On emuMMC it may use `emummc_<ID>.txt` (when present) or `emummc.txt`; on sysMMC it uses `sysmmc.txt`. Do not assume `default.txt` is the active file, and do not replace the entire hosts directory.

Nintendo documents 2123-0011 as a general network-service failure code, not proof by itself that RoomCircuit overwrote hosts. RoomCircuit's current console Makefile installs its LDN sysmodule, toolbox metadata and boot flag; it does not write Prelude's hosts, DNS or PRODINFO settings.

## What this package changes

Only this file is managed:

```text
/atmosphere/contents/4200000000000010/flags/boot2.flag
```

The package verifies that the RoomCircuit sysmodule exists at:

```text
/atmosphere/contents/4200000000000010/exefs.nsp
```

It does not replace, delete or move `exefs.nsp`. It never edits:

- `/atmosphere/hosts/`;
- `/atmosphere/config/system_settings.ini`;
- `/exosphere.ini` or PRODINFO;
- `/atmosphere/exefs_patches/` or `/atmosphere/nro_patches/`;
- Nextendo's `network_mitm` Title ID `4200000000000666`;
- `/config/RoomCircuit/` or RoomCircuit user data.

The Atmosphère path is shared by boots that use the same SD-card tree. The boot-flag change is therefore not isolated between emuMMC and sysMMC configurations using that SD root.

## Rollback behavior

Before the first mode action, the package records whether `boot2.flag` existed:

- original ON → `state/v3_original_enabled.flag`;
- original OFF → `state/v3_original_disabled.flag`;
- `state/v3_baseline.flag` confirms the snapshot is complete.

Rollback restores the saved ON/OFF state and leaves the snapshot in place. To begin a new rollback history, remove the package's `state/` directory while the overlay is closed. Ambiguous or incomplete snapshots block mode changes.

## Install / update

1. Install RoomCircuit normally, including its Atmosphère sysmodule.
2. Download this repository ZIP.
3. Merge `switch/.packages/RC-NT-Switcher/` into the same path on the SD card. Overwrite the four INI files (`package.ini`, `state.ini`, `operations.ini`, `diagnostics.ini`) but **keep the existing `state/` directory** so the rollback baseline survives.
4. Open **Ultrahand → Packages → RC / Nextendo Switcher**.

Requires **Ultrahand Overlay v2.6.0 or newer**. The package uses `;hold=true`, `exec` and a read-only `ini_file` table source.

## Safety and verification

- Checks the RoomCircuit flags directory and `exefs.nsp` before changing the boot flag.
- Captures the baseline before changing the boot flag.
- Checks the result after `touch` and `delete`; no reboot follows a failed postcondition.
- Checks live module state with `module_is_active` and reboots only when needed.
- Never modifies Prelude's network profile.
- Read-only diagnostics do not write system settings.
- Host-side tests model the Ultrahand v2.6.0 command behavior; they are not a substitute for testing on a physical Switch.

Run tests with:

```sh
python3 -m unittest discover -s tests -v
```
