from pathlib import Path
import shlex
import unittest


ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = "switch/.packages/RC-NT-Switcher"
PACKAGE = ROOT / PACKAGE_DIR / "package.ini"
OPS_INI = ROOT / PACKAGE_DIR / "operations.ini"
DIAG_INI = ROOT / PACKAGE_DIR / "diagnostics.ini"

CONTENTS = "/atmosphere/contents"
MODULE = CONTENTS + "/4200000000000010"
DISABLED = CONTENTS + "/_4200000000000010"
EXEFS = "exefs.nsp"
FLAGS = "flags"
BOOT_FLAG = "flags/boot2.flag"

ACTIONS = {
    "Nextendo",
    "RoomCircuit",
    "Включить все",
    "Выключить все",
    "Восстановить RoomCircuit",
}
MENU_ENTRIES = ACTIONS | {"*Диагностика сети"}


def parse_sections(text):
    result = {}
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(";"):
            continue
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1]
            result[current] = []
        elif current:
            result[current].append(line)
    return result


class UltrahandInterpreterModel:
    """Host model for the package's filesystem branches and Ultrahand v2.6.0 try semantics."""

    def __init__(
        self, *, folder="active", bootflag=True, active=True, module=True,
        exefs=True, flags=True, fail_moves=(), fail_touches=(),
    ):
        self.files = set()
        self.dirs = {"/", "/atmosphere", CONTENTS}
        self.notifications = []
        self.reboots = 0
        self.active = bool(active)
        self.fail_moves = set(fail_moves)
        self.fail_touches = set(fail_touches)

        if module and folder in {"active", "disabled"}:
            base = MODULE if folder == "active" else DISABLED
            self.dirs.add(base)
            if flags:
                self.dirs.add(base + "/flags")
            if exefs:
                self.files.add(base + "/exefs.nsp")
            self.files.add(base + "/toolbox.json")
            self.dirs.add(base + "/config")
            self.files.add(base + "/config/roomcircuit.ini")
            if bootflag:
                self.files.add(base + "/" + BOOT_FLAG)
        self.ini = {
            "package.ini": parse_sections(PACKAGE.read_text(encoding="utf-8")),
            "operations.ini": parse_sections(OPS_INI.read_text(encoding="utf-8")),
        }

    def exists(self, path):
        return path in self.files or path in self.dirs

    def _move_tree(self, source, destination):
        if source in self.fail_moves or not self.exists(source) or self.exists(destination):
            return False
        for collection in (self.files, self.dirs):
            moving = [p for p in collection if p == source or p.startswith(source + "/")]
            for old in moving:
                collection.remove(old)
                collection.add(destination + old[len(source):])
        return True

    def run_section(self, ini_name, section_name):
        commands = self.ini[ini_name][section_name]
        in_try = False
        command_success = True

        for raw in commands:
            parts = shlex.split(raw)
            if not parts:
                continue
            op = parts[0]

            if op == "try:":
                if in_try and command_success:
                    return True
                command_success = True
                in_try = True
                continue

            if in_try and not command_success:
                continue

            if op == "path_exists":
                command_success = len(parts) >= 2 and self.exists(parts[1])
            elif op == "!path_exists":
                command_success = len(parts) >= 2 and not self.exists(parts[1])
            elif op == "move":
                command_success = len(parts) >= 3 and self._move_tree(parts[1], parts[2])
            elif op == "touch":
                if len(parts) >= 2:
                    path = parts[1]
                    if path not in self.fail_touches:
                        parent = path.rsplit("/", 1)[0]
                        if parent:
                            self.dirs.add(parent)
                        self.files.add(path)
                # Ultrahand touch is best-effort; explicit path_exists verifies it.
            elif op == "module_is_active":
                command_success = self.active
            elif op == "!module_is_active":
                command_success = not self.active
            elif op == "notify":
                self.notifications.append(" ".join(parts[1:]))
            elif op == "reboot":
                self.reboots += 1
                self.active = MODULE in self.dirs and MODULE + "/" + BOOT_FLAG in self.files
            elif op == "exec":
                if len(parts) < 3:
                    command_success = False
                    continue
                target_name = Path(parts[2]).name
                target_ini = "operations.ini" if target_name == "operations.ini" else target_name
                nested_success = self.run_section(target_ini, parts[1])
                command_success = command_success and nested_success
            else:
                raise AssertionError(f"Unmodelled Ultrahand command: {raw}")

        return command_success

    def action(self, name):
        return self.run_section("package.ini", name)


class PackageContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.package_text = PACKAGE.read_text(encoding="utf-8")
        cls.package_sections = parse_sections(cls.package_text)
        cls.ops_text = OPS_INI.read_text(encoding="utf-8")
        cls.ops_sections = parse_sections(cls.ops_text)
        cls.diag_text = DIAG_INI.read_text(encoding="utf-8")

    def test_package_has_two_modes_bulk_aliases_restore_and_diagnostics(self):
        self.assertEqual(set(self.package_sections), MENU_ENTRIES)
        self.assertIn("exec Disable ./operations.ini", self.package_sections["Nextendo"])
        self.assertIn("exec Enable ./operations.ini", self.package_sections["RoomCircuit"])
        self.assertIn("exec Enable ./operations.ini", self.package_sections["Включить все"])
        self.assertIn("exec Disable ./operations.ini", self.package_sections["Выключить все"])
        self.assertIn("exec Enable ./operations.ini", self.package_sections["Восстановить RoomCircuit"])
        self.assertIn("package_source './diagnostics.ini'", self.package_sections["*Диагностика сети"])

    def test_package_header_and_hold_syntax(self):
        for key in ("title", "version", "creator", "about"):
            self.assertRegex(self.package_text, rf"(?m)^;{key}=")
        self.assertIn(";version=0.5.0", self.package_text)
        for action in ACTIONS:
            section = self.package_text.split(f"[{action}]", 1)[1].split("[", 1)[0]
            self.assertIn(";hold=true", section)
        self.assertRegex(self.package_text, r"(?ms)^\[\*Диагностика сети\]\n;mode=forwarder\n")

    def test_forwarder_is_configured_with_ultrahand_marker(self):
        self.assertIn("[*Диагностика сети]", self.package_text)
        self.assertIn(";mode=forwarder", self.package_text)

    def test_helpers_use_only_supported_command_families(self):
        allowed = {
            "try:", "path_exists", "!path_exists", "move", "touch",
            "module_is_active", "!module_is_active", "notify", "reboot", "exec",
        }
        for section, commands in self.ops_sections.items():
            for raw in commands:
                op = shlex.split(raw)[0]
                self.assertIn(op, allowed, (section, raw))

    def test_only_roomcircuit_directory_is_renamed(self):
        moves = []
        touches = []
        for commands in self.ops_sections.values():
            for raw in commands:
                parts = shlex.split(raw)
                if parts[0] == "move":
                    moves.append(parts[1:])
                elif parts[0] == "touch":
                    touches.append(parts[1])
        self.assertEqual(
            moves,
            [[MODULE, DISABLED], [DISABLED, MODULE]],
        )
        self.assertTrue(all(path in {
            MODULE + "/" + BOOT_FLAG,
            DISABLED + "/" + BOOT_FLAG,
        } for path in touches))

    def test_network_and_prodinfo_files_are_never_written(self):
        forbidden = (
            "/atmosphere/hosts/",
            "/atmosphere/config/system_settings.ini",
            "/exosphere.ini",
            "/atmosphere/exefs_patches/",
            "/atmosphere/nro_patches/",
            "/config/RoomCircuit/",
        )
        for raw in self.ops_text.splitlines():
            line = raw.strip()
            if line.startswith(("move ", "touch ", "delete ", "copy ")):
                self.assertFalse(any(token in line for token in forbidden), line)
        self.assertNotIn("4200000000000666", self.package_text + self.ops_text)

    def test_diagnostics_read_only_views_cover_prelude_settings(self):
        self.assertIn("ini_file /atmosphere/config/system_settings.ini", self.diag_text)
        self.assertIn("ini_file /exosphere.ini", self.diag_text)
        self.assertIn("{ini_file(atmosphere, enable_dns_mitm)}", self.diag_text)
        self.assertIn("{ini_file(atmosphere, add_defaults_to_dns_hosts)}", self.diag_text)
        self.assertIn("{ini_file(exosphere, blank_prodinfo_emummc)}", self.diag_text)
        forbidden = {"touch", "delete", "move", "copy", "set-ini-val", "set-ini-key"}
        for raw in self.diag_text.splitlines():
            line = raw.strip()
            if not line or line.startswith((";", "[", "'")):
                continue
            self.assertNotIn(shlex.split(line)[0], forbidden, raw)

    def test_nextendo_renames_whole_directory_and_preserves_everything(self):
        model = UltrahandInterpreterModel(folder="active", bootflag=True, active=True)
        before_files = {p for p in model.files if p.startswith(MODULE + "/")}
        before_dirs = {p for p in model.dirs if p.startswith(MODULE)}
        self.assertTrue(model.action("Nextendo"))
        self.assertNotIn(MODULE, model.dirs)
        self.assertIn(DISABLED, model.dirs)
        for old in before_files:
            self.assertIn(DISABLED + old[len(MODULE):], model.files)
        for old in before_dirs:
            self.assertIn(DISABLED + old[len(MODULE):], model.dirs)
        self.assertEqual(model.reboots, 1)
        self.assertFalse(model.active)

    def test_nextendo_is_idempotent_when_already_disabled(self):
        model = UltrahandInterpreterModel(folder="disabled", bootflag=True, active=False)
        model.action("Nextendo")
        self.assertIn(DISABLED, model.dirs)
        self.assertNotIn(MODULE, model.dirs)
        self.assertEqual(model.reboots, 0)

    def test_nextendo_reboots_to_unload_an_already_running_module(self):
        model = UltrahandInterpreterModel(folder="disabled", bootflag=True, active=True)
        model.action("Nextendo")
        self.assertEqual(model.reboots, 1)
        self.assertFalse(model.active)

    def test_nextendo_refuses_when_both_folder_names_exist(self):
        model = UltrahandInterpreterModel(folder="active")
        model.dirs.add(DISABLED)
        model.files.add(DISABLED + "/exefs.nsp")
        model.dirs.add(DISABLED + "/flags")
        model.action("Nextendo")
        self.assertIn(MODULE, model.dirs)
        self.assertIn(DISABLED, model.dirs)
        self.assertEqual(model.reboots, 0)
        self.assertTrue(any("Conflict" in n for n in model.notifications))

    def test_nextendo_refuses_when_module_missing(self):
        model = UltrahandInterpreterModel(module=False, folder=None, active=False)
        model.action("Nextendo")
        self.assertEqual(model.reboots, 0)
        self.assertTrue(any("not found" in n.lower() for n in model.notifications))

    def test_nextendo_refuses_incomplete_active_directory(self):
        model = UltrahandInterpreterModel(folder="active", exefs=False, active=False)
        model.action("Nextendo")
        self.assertIn(MODULE, model.dirs)
        self.assertNotIn(DISABLED, model.dirs)
        self.assertEqual(model.reboots, 0)

    def test_roomcircuit_restores_disabled_directory_and_boot_flag(self):
        model = UltrahandInterpreterModel(folder="disabled", bootflag=False, active=False)
        model.action("RoomCircuit")
        self.assertNotIn(DISABLED, model.dirs)
        self.assertIn(MODULE, model.dirs)
        self.assertIn(MODULE + "/" + BOOT_FLAG, model.files)
        self.assertEqual(model.reboots, 1)
        self.assertTrue(model.active)

    def test_roomcircuit_repairs_boot_flag_removed_by_old_package(self):
        model = UltrahandInterpreterModel(folder="active", bootflag=False, active=False)
        model.action("RoomCircuit")
        self.assertIn(MODULE + "/" + BOOT_FLAG, model.files)
        self.assertEqual(model.reboots, 1)
        self.assertTrue(model.active)

    def test_roomcircuit_is_idempotent_when_module_is_active(self):
        model = UltrahandInterpreterModel(folder="active", bootflag=True, active=True)
        model.action("RoomCircuit")
        self.assertIn(MODULE, model.dirs)
        self.assertEqual(model.reboots, 0)

    def test_roomcircuit_reboots_when_bootflag_exists_but_module_is_not_active(self):
        model = UltrahandInterpreterModel(folder="active", bootflag=True, active=False)
        model.action("RoomCircuit")
        self.assertEqual(model.reboots, 1)
        self.assertTrue(model.active)

    def test_roomcircuit_refuses_folder_name_conflict(self):
        model = UltrahandInterpreterModel(folder="active", active=True)
        model.dirs.add(DISABLED)
        model.files.add(DISABLED + "/exefs.nsp")
        model.dirs.add(DISABLED + "/flags")
        model.action("RoomCircuit")
        self.assertIn(MODULE, model.dirs)
        self.assertIn(DISABLED, model.dirs)
        self.assertEqual(model.reboots, 0)

    def test_roomcircuit_refuses_missing_module_or_missing_flags(self):
        missing = UltrahandInterpreterModel(module=False, folder=None, active=False)
        missing.action("RoomCircuit")
        self.assertEqual(missing.reboots, 0)

        bad_flags = UltrahandInterpreterModel(folder="disabled", flags=False, active=False)
        bad_flags.action("RoomCircuit")
        self.assertIn(DISABLED, bad_flags.dirs)
        self.assertNotIn(MODULE, bad_flags.dirs)
        self.assertEqual(bad_flags.reboots, 0)

    def test_failed_touch_does_not_restore_disabled_directory(self):
        flag_path = DISABLED + "/" + BOOT_FLAG
        model = UltrahandInterpreterModel(
            folder="disabled", bootflag=False, active=False, fail_touches={flag_path}
        )
        model.action("RoomCircuit")
        self.assertIn(DISABLED, model.dirs)
        self.assertNotIn(MODULE, model.dirs)
        self.assertEqual(model.reboots, 0)
        self.assertTrue(any("Could not create" in n for n in model.notifications))

    def test_failed_directory_move_does_not_claim_success_or_reboot(self):
        model = UltrahandInterpreterModel(
            folder="active", bootflag=True, active=False, fail_moves={MODULE}
        )
        model.action("Nextendo")
        self.assertIn(MODULE, model.dirs)
        self.assertNotIn(DISABLED, model.dirs)
        self.assertEqual(model.reboots, 0)
        self.assertTrue(any("Could not rename" in n for n in model.notifications))

    def test_bulk_actions_match_individual_modes(self):
        bulk_on = UltrahandInterpreterModel(folder="disabled", bootflag=True, active=False)
        single_on = UltrahandInterpreterModel(folder="disabled", bootflag=True, active=False)
        bulk_on.action("Включить все")
        single_on.action("RoomCircuit")
        self.assertEqual(MODULE in bulk_on.dirs, MODULE in single_on.dirs)
        self.assertEqual(bulk_on.reboots, single_on.reboots)

        bulk_off = UltrahandInterpreterModel(folder="active", bootflag=True, active=True)
        single_off = UltrahandInterpreterModel(folder="active", bootflag=True, active=True)
        bulk_off.action("Выключить все")
        single_off.action("Nextendo")
        self.assertEqual(DISABLED in bulk_off.dirs, DISABLED in single_off.dirs)
        self.assertEqual(bulk_off.reboots, single_off.reboots)


if __name__ == "__main__":
    unittest.main()
