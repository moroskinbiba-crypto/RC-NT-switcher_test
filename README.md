# RC / Nextendo Switcher

**Package version 0.5.0.** Reversible RoomCircuit LDN folder switch for Ultrahand. Prelude remains responsible for changing the network profile.

## Two separate controls

- **Prelude** chooses the network: NEXTENDO or NINTENDO. It manages hosts, DNS MITM, PRODINFO policy, certificate trust and Nextendo game resources.
- **RC / Nextendo Switcher** enables or disables only the RoomCircuit LDN sysmodule by moving its complete Atmosphère content directory out of or back into the exact Title ID path.

The switcher does not try to reproduce Prelude's network-profile operations. You explicitly select the network in Prelude yourself.

## Menu

| Entry | Actual effect |
| --- | --- |
| **Nextendo** | Rename the complete RoomCircuit directory from `4200000000000010` to `_4200000000000010`, then reboot. Afterwards select **NEXTENDO** in Prelude yourself. |
| **RoomCircuit** | Restore the directory name, ensure `flags/boot2.flag` exists, then reboot. Select **NINTENDO** in Prelude yourself before this when returning to official servers. |
| **Включить все** | Alias for enabling RoomCircuit. |
| **Выключить все** | Alias for disabling RoomCircuit. |
| **Восстановить RoomCircuit** | Restore the normal RoomCircuit directory and LDN autostart. |
| **Диагностика сети** | Read-only view of Prelude's DNS MITM and PRODINFO settings. |

All state-changing actions require holding **A**. A reboot occurs only after a verified folder or boot-flag change, except when an already-renamed folder still has a live RoomCircuit process that must be unloaded.

## Switching to Nextendo

1. Open **Ultrahand → Packages → RC / Nextendo Switcher**.
2. Select **Nextendo** and hold **A**.
3. The package moves:
   `/atmosphere/contents/4200000000000010/`
   to:
   `/atmosphere/contents/_4200000000000010/`
4. The complete RoomCircuit folder is preserved, including `exefs.nsp`, `toolbox.json`, `flags/`, configuration and other files. Only its directory name changes.
5. The console reboots. Open Prelude and select **NEXTENDO**.

The leading underscore makes the directory no longer match Atmosphère's expected `/atmosphere/contents/<program id>/` path. It is a reversible disable: the module's files are not deleted.

## Switching to RoomCircuit and official Nintendo servers

1. Open Prelude from Homebrew Menu and select **NINTENDO**. Let Prelude finish its own cleanup and reboot. This removes its Nextendo host redirections and trust-stack resources and restores its Nintendo-side network configuration.
2. If Prelude asks about emuMMC PRODINFO, read the prompt carefully. Your supplied trace shows that you selected **keep the real PRODINFO** and Prelude wrote `blank_prodinfo_emummc=0`. That is consistent with preserving the real console identity for official authentication; it also means the real device identity is used with Nintendo's official servers. Do not edit PRODINFO manually.
3. After Prelude reboots, open the switcher and select **RoomCircuit**.
4. The package moves `_4200000000000010` back to `4200000000000010`, makes sure `flags/boot2.flag` exists, verifies the result and reboots.
5. RoomCircuit LDN is now configured to start at boot. Open RoomCircuit and verify its server/node connection.

**Important:** RoomCircuit provides online Local Wireless multiplayer. It does not replace Nintendo's official online services. The two can be active together: Prelude controls the network configuration, while the RoomCircuit LDN sysmodule provides the local-wireless tunnel.

## What the package changes

Only these RoomCircuit paths are changed:

```text
/atmosphere/contents/4200000000000010/
/atmosphere/contents/_4200000000000010/
```

The package uses a directory rename, not a file-by-file copy. It also ensures this marker exists when RoomCircuit is enabled:

```text
/atmosphere/contents/4200000000000010/flags/boot2.flag
```

Before changing anything, it checks that the RoomCircuit module contains `exefs.nsp` and a `flags/` directory. It refuses to proceed if both directory names exist, neither exists, or the expected module structure is incomplete. It verifies the rename before notifying success or rebooting.

It never edits or deletes:

- `/atmosphere/hosts/`;
- `/atmosphere/config/system_settings.ini`;
- `/exosphere.ini` or PRODINFO;
- `/atmosphere/exefs_patches/` or `/atmosphere/nro_patches/`;
- Nextendo's separate `network_mitm` Title ID `4200000000000666`;
- RoomCircuit's `exefs.nsp`, `toolbox.json`, config or user data.

The Atmosphère directory lives on the SD card, so this folder toggle affects boots that use the same SD Atmosphère tree, including emuMMC and sysMMC configurations sharing that SD root.

## Prelude diagnostics and 2123-0011

The read-only **Диагностика сети** page displays:

- `enable_dns_mitm`;
- `add_defaults_to_dns_hosts`;
- `blank_prodinfo_emummc`;
- `blank_prodinfo_sysmmc`;
- the path of Prelude's trace log (`/prelude_trace.txt`).

The current Prelude source logs this warning when it cannot set `blank_prodinfo_emummc=0` during Nextendo setup:

```text
29 WARN: iniSetBlankProdinfoEmummc(false) a echoue -> risque 2123-0011
```

This is a diagnostic lead for emuMMC, not proof that all 2123-0011 errors have the same cause. The package's diagnostics only read INI values; they do not prove network reachability or parse your active hosts file.

Prelude chooses the active hosts file according to the boot environment: an emuMMC-specific file (`emummc_<ID>.txt` or `emummc.txt`) for emuMMC and `sysmmc.txt` for sysMMC. Do not assume `default.txt` is the active file and do not delete the hosts directory manually.

## Install / update

1. Install RoomCircuit normally, including its Atmosphère sysmodule.
2. Download this repository ZIP.
3. Merge `switch/.packages/RC-NT-Switcher/` into the same path on the SD card. Overwrite `package.ini`, `operations.ini` and `diagnostics.ini`.
4. Keep the existing RoomCircuit directory as-is. The switcher will rename it when you choose a mode.
5. Open **Ultrahand → Packages → RC / Nextendo Switcher**.

Requires **Ultrahand Overlay v2.6.0 or newer**. It uses the supported directory `move` command, `;hold=true`, and the forwarder package source.

The old v0.3.x state-marker files are no longer used. They may remain on the SD card; v0.5.0 does not delete them.

## Developer verification

Run:

```sh
python3 -m unittest discover -s tests -v
```

The host-side tests model the folder move, boot-flag repair, conflict guards and read-only diagnostics. CI success does not replace testing on a physical Switch. See [the architecture note](docs/PROFILE-SWITCH-ARCHITECTURE.md).
