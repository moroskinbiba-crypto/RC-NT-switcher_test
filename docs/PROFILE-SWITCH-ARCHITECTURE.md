# Profile-switch architecture — v0.5.0

## Responsibility split

| Component | Responsibility |
| --- | --- |
| Nextendo Prelude | Applies NEXTENDO or NINTENDO network profile: hosts redirection, DNS MITM, PRODINFO policy, certificate trust and Nextendo game resources |
| RC / Nextendo Switcher | Enables/disables RoomCircuit LDN by reversible rename of its Atmosphère content directory and ensures the boot2 flag on enable |
| RoomCircuit | Runs the LDN Local Wireless tunnel and provides its room/node client |

The user explicitly selects the network profile in Prelude. The Ultrahand package does not attempt to duplicate or automate Prelude.

## Directory switch

RoomCircuit's upstream console Makefile installs its sysmodule at:

```text
/atmosphere/contents/4200000000000010/
  exefs.nsp
  toolbox.json
  flags/boot2.flag
```

v0.5.0 uses the Ultrahand `move` command to rename the entire directory:

- RoomCircuit disabled: `/atmosphere/contents/_4200000000000010/`
- RoomCircuit enabled: `/atmosphere/contents/4200000000000010/`

Atmosphère's content override interface resolves a program using its exact `/atmosphere/contents/<program id>/` path. A directory with a leading underscore is no longer at the RoomCircuit program ID path, so its `exefs.nsp` and boot flag are not found by the RoomCircuit Title ID lookup. The entire tree remains on the SD card and is restored by moving it back.

The package checks for exactly one of the two directory names and checks `exefs.nsp` plus `flags/` before moving. If both names exist, neither exists, or the tree is incomplete, it refuses the operation. After a successful move, it verifies the source disappeared and the destination exists before rebooting.

## Mode transitions

### Nextendo

1. Ultrahand checks the normal RoomCircuit directory and the expected module structure.
2. It renames `4200000000000010` to `_4200000000000010`.
3. It reboots so a running LDN sysmodule is unloaded and the next boot cannot resolve the module from the exact program-ID path.
4. The user opens Prelude and selects NEXTENDO.

The package does not change hosts, DNS, PRODINFO, certificates, patches, or Nextendo files.

### RoomCircuit with official Nintendo network profile

1. The user opens Prelude and selects NINTENDO. Prelude removes its own Nextendo redirections/resources and applies its Nintendo-side settings, then reboots.
2. The user opens Ultrahand and selects RoomCircuit.
3. If the directory is under the underscore name, the package first ensures `flags/boot2.flag` exists while the module remains disabled, then moves the whole directory back to its exact program-ID name.
4. It verifies the module binary, boot flag and resulting directory name, then reboots.

If the folder is already in its normal location but the old v0.3.1 switcher removed `boot2.flag`, v0.5.0 recreates and verifies that flag before rebooting.

The "Включить все" entry is an alias for RoomCircuit; "Выключить все" is an alias for Nextendo. "Восстановить RoomCircuit" restores the canonical active RoomCircuit directory and boot flag. There is no separate per-file snapshot because v0.5.0's managed operation is a reversible directory rename; the previous v0.3.x state-marker files are no longer used.

## PRODINFO and official Nintendo authentication

Prelude's NINTENDO mode owns PRODINFO policy. The source README explains that PRODINFO handling is a per-mode choice and that blanked identity on emuMMC cannot authenticate to official Nintendo online services. The user's supplied trace records a choice to keep the real PRODINFO and the resulting `blank_prodinfo_emummc=0`. The switcher preserves this choice and never edits `/exosphere.ini` or PRODINFO.

Do not hand-edit PRODINFO or infer that the switcher changed this setting.

## 2123-0011 diagnostics

The current Prelude source logs this warning when it fails to set `blank_prodinfo_emummc=0` during the Nextendo path:

```text
29 WARN: iniSetBlankProdinfoEmummc(false) a echoue -> risque 2123-0011
```

This is a specific emuMMC diagnostic lead, not proof that every 2123-0011 is caused by PRODINFO. The package's diagnostics page only reads:

- `/atmosphere/config/system_settings.ini`: `enable_dns_mitm`, `add_defaults_to_dns_hosts`;
- `/exosphere.ini`: `blank_prodinfo_emummc`, `blank_prodinfo_sysmmc`.

It also points to `/prelude_trace.txt`. It never writes these settings.

## Safety boundary

v0.5.0 only performs:

- rename `/atmosphere/contents/4200000000000010` to `/atmosphere/contents/_4200000000000010`;
- rename it back;
- create `flags/boot2.flag` in the RoomCircuit tree when enabling, with a post-write existence check.

It does not edit:

- `/atmosphere/hosts/`;
- `/atmosphere/config/system_settings.ini`;
- `/exosphere.ini` or PRODINFO;
- `/atmosphere/exefs_patches/` or `/atmosphere/nro_patches/`;
- Nextendo's separate `network_mitm` Title ID `4200000000000666`;
- RoomCircuit's binary, `toolbox.json`, config, server selection, room data or user data.

The Atmosphère tree is on the SD card and can be shared by emuMMC/sysMMC boots; the directory rename therefore affects boots using the same SD root.

## Verification boundary

Host tests model the Ultrahand command semantics and the directory state machine. They do not execute on Atmosphère and cannot prove that the installed RoomCircuit build is ABI-compatible with the user's firmware. Physical Switch testing remains required.
