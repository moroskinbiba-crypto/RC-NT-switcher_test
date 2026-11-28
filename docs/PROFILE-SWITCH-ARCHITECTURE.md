# Profile-switch architecture and implementation boundary

## Ownership of settings

| Layer | Owner | Current behavior |
| --- | --- | --- |
| Nextendo hosts, DNS policy, PRODINFO policy, certificate trust and game patches | Nextendo Prelude | Applied by the Prelude NRO |
| RoomCircuit LDN autostart | RC / Nextendo Switcher | Controls only /atmosphere/contents/4200000000000010/flags/boot2.flag |
| RoomCircuit module, overlay and user configuration | RoomCircuit installer/app | Installed and updated by the RoomCircuit SD package |

RoomCircuit's current console Makefile places ldn_mitm.nsp at Title ID 4200000000000010, copies toolbox.json and creates flags/boot2.flag. It does not write Prelude's hosts file, system_settings.ini or exosphere.ini. This describes the upstream console build target, not arbitrary third-party bundles.

## Why this package cannot invoke Prelude

The inspected Prelude mainline is v5.0.2 (commit c406284d22, 2026-11-20). It is a Homebrew Menu NRO. Its main(argc, argv) uses argv[0] to locate the running NRO for self-update; the network profile is selected through its interactive UI. No documented command-line profile argument or external request API is exposed.

Ultrahand's documented open command opens overlay files (.ovl), not arbitrary homebrew NROs. An INI package therefore cannot safely call Prelude's internal profile functions just by adding a command.

Prelude is licensed under PolyForm Shield 1.0.0, whose stated exception restricts using the code to provide a product competing with Nextendo Network or products it provides. This project does not copy, fork or reimplement Prelude's profile engine.

**A true one-press switch requires an upstream-supported interface from Prelude's maintainer**, such as a documented request/status file protocol, IPC service or explicit CLI mode. The switcher could then request a mode, wait for a result marker, verify postconditions and only then reconcile RoomCircuit's boot flag. Until that interface exists, advertising one-button profile switching would be false.

## Safe guided workflow in v0.4.0

### Target Nextendo

1. Use the switcher's Nextendo entry to disable RoomCircuit LDN autostart. The action only changes the RoomCircuit boot flag and reboots if the running module must be unloaded.
2. Launch /switch/nextendo.nro from Homebrew Menu.
3. Choose NEXTENDO in Prelude. Prelude applies its own hosts, DNS, PRODINFO and trust-stack procedure and reboots.
4. If connectivity still fails, use the read-only diagnostics submenu and inspect /prelude_trace.txt.

### Target RoomCircuit

1. Launch Prelude and choose NINTENDO to remove the Nextendo-managed resources and apply Prelude's Nintendo-side policy. On emuMMC, make the PRODINFO choice inside Prelude; do not edit the file manually.
2. After Prelude reboots, use the switcher's RoomCircuit entry to enable LDN autostart.
3. Reboot and open RoomCircuit. Its purpose is online Local Wireless multiplayer; it is not a replacement for Nintendo's official online services.

Prelude's NINTENDO selection is a specific security/configuration policy, not a promise that every official Nintendo online endpoint is reachable. Review the current Prelude screen and its PRODINFO explanation before confirming.

## 2123-0011 diagnostic path

The current Prelude source applies Nextendo DNS settings with iniSetDnsMitm(true, false). On emuMMC it also attempts iniSetBlankProdinfoEmummc(false), and explicitly writes this trace warning if that operation fails:

    29 WARN: iniSetBlankProdinfoEmummc(false) a echoue -> risque 2123-0011

For a Nextendo emuMMC boot, inspect:

- /exosphere.ini -> [exosphere] -> blank_prodinfo_emummc=0;
- /atmosphere/config/system_settings.ini -> [atmosphere] -> enable_dns_mitm=u8!0x1;
- add_defaults_to_dns_hosts=u8!0x0;
- /prelude_trace.txt for the first failed operation, especially lines around 29 WARN.

The active Prelude hosts path is selected by boot environment. In emuMMC, Prelude reads the emuMMC ID and uses emummc_<ID>.txt if it exists, otherwise emummc.txt. On sysMMC it uses sysmmc.txt. The shared default.txt and the other NAND's explicit hosts file are not blindly overwritten.

The package diagnostic tables read the two INI files only; they do not prove network reachability or parse hosts contents. Do not repair a failure by deleting all hosts, changing PRODINFO directly or renaming arbitrary Atmosphere Title ID folders.

Nintendo documents 2123-0011 as a general network-service failure code. The Prelude warning is a specific code-level lead for the emuMMC case, not proof that every 2123-0011 is caused by PRODINFO.

## Required upstream work for full automation

1. Ask Prelude maintainers for an officially supported profile request/status API.
2. Define stable request states (queued, applying, applied, failed), target profile, request ID and result/error reporting.
3. Preserve Prelude's own confirmation for emuMMC PRODINFO decisions; never silently choose a destructive or privacy-sensitive policy.
4. Make the switcher wait for verified success before changing the RoomCircuit LDN boot flag.
5. On failure, leave the prior RoomCircuit state untouched and expose the Prelude error/trace path.
6. Test on both emuMMC and sysMMC, including interrupted requests, SD write failures, stale requests and RoomCircuit update reinstalls.

## Safety boundary

v0.4.0 never edits:

- /atmosphere/hosts/;
- /atmosphere/config/system_settings.ini;
- /exosphere.ini or PRODINFO;
- /atmosphere/exefs_patches/ or /atmosphere/nro_patches/;
- Nextendo's separate network_mitm Title ID 4200000000000666;
- /config/RoomCircuit/ or RoomCircuit user data.

Only the RoomCircuit boot flag is changed. The new diagnostics are read-only.