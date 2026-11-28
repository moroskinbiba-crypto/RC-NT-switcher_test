from pathlib import Path
import shlex
import unittest


ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = "switch/.packages/RC-NT-Switcher"
PACKAGE = ROOT / PACKAGE_DIR / "package.ini"
STATE_INI = ROOT / PACKAGE_DIR / "state.ini"
OPS_INI = ROOT / PACKAGE_DIR / "operations.ini"
DIAG_INI = ROOT / PACKAGE_DIR / "diagnostics.ini"

MODULE = "/atmosphere/contents/4200000000000010"
FLAGS_DIR = MODULE + "/flags"
FLAG = FLAGS_DIR + "/boot2.flag"
EXEFS = MODULE + "/exefs.nsp"

STATE = "/switch/.packages/RC-NT-Switcher/state"
BASELINE = STATE + "/v3_baseline.flag"
ORIGINAL_ON = STATE + "/v3_original_enabled.flag"
ORIGINAL_OFF = STATE + "/v3_original_disabled.flag"
INVALID = STATE + "/v3_invalid.flag"

ACTIONS = {
    "Nextendo",
    "RoomCircuit",
    "Включить все",
    "Выключить все",
    "Откатить все настройки плагина",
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
    """Small host model of the command behavior verified in Ultrahand v2.6.0 source.

    It intentionally models try: as the current source does: a successful try block
    returns when the next try: label is reached; a failed block falls through.
    It also models touch as best-effort and requires an explicit path_exists
    postcondition to prove the file operation worked.
    """

    def __init__(self, *, initial_flag=False, active=None, module=True, flags_dir=True,
                 fail_touches=(), fail_deletes=()):
        self.files = set()
        self.dirs = {"/", "/atmosphere", "/atmosphere/contents",
                     "/switch", "/switch/.packages",
                     "/switch/.packages/RC-NT-Switcher"}
        self.notifications = []
        self.reboots = 0
        self.fail_touches = set(fail_touches)
        self.fail_deletes = set(fail_deletes)
        self.active = bool(initial_flag) if active is None else bool(active)
        if module:
            self.dirs.add(MODULE)
            if flags_dir:
                self.dirs.add(FLAGS_DIR)
            self.files.add(EXEFS)
        elif flags_dir:
            self.dirs.add(MODULE)
            self.dirs.add(FLAGS_DIR)
        if initial_flag:
            self.files.add(FLAG)

        self.ini = {
            "package.ini": parse_sections(PACKAGE.read_text(encoding="utf-8")),
            "state.ini": parse_sections(STATE_INI.read_text(encoding="utf-8")),
            "operations.ini": parse_sections(OPS_INI.read_text(encoding="utf-8")),
        }

    @staticmethod
    def resolve(path):
        if path.startswith("./"):
            return "/switch/.packages/RC-NT-Switcher/" + path[2:]
        return path

    def exists(self, path):
        resolved = self.resolve(path)
        return resolved in self.files or resolved in self.dirs

    def ensure_parent_dirs(self, path):
        parent = path.rsplit("/", 1)[0]
        if not parent:
            return
        pieces = parent.split("/")
        current = ""
        for piece in pieces:
            if not piece:
                current = "/"
                continue
            if current == "/":
                current += piece
            else:
                current += "/" + piece
            self.dirs.add(current)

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
            elif op == "touch":
                if len(parts) >= 2:
                    path = self.resolve(parts[1])
                    if path not in self.fail_touches:
                        self.ensure_parent_dirs(path)
                        self.files.add(path)
                # The actual Ultrahand touch handler does not set command failure
                # when fopen fails; package logic must verify with path_exists.
            elif op == "delete":
                if len(parts) >= 2:
                    path = self.resolve(parts[1])
                    if path not in self.fail_deletes:
                        self.files.discard(path)
            elif op == "module_is_active":
                command_success = self.active
            elif op == "!module_is_active":
                command_success = not self.active
            elif op == "notify":
                self.notifications.append(" ".join(parts[1:]))
            elif op == "reboot":
                self.reboots += 1
                self.active = FLAG in self.files
            elif op == "exec":
                if len(parts) < 3:
                    command_success = False
                    continue
                section = parts[1]
                target = Path(parts[2]).name
                target_ini = "state.ini" if target == "state.ini" else "operations.ini"
                previous_success = command_success
                nested_success = self.run_section(target_ini, section)
                command_success = previous_success and nested_success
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
        cls.state_text = STATE_INI.read_text(encoding="utf-8")
        cls.state_sections = parse_sections(cls.state_text)
        cls.ops_text = OPS_INI.read_text(encoding="utf-8")
        cls.ops_sections = parse_sections(cls.ops_text)
        cls.diag_text = DIAG_INI.read_text(encoding="utf-8")
        cls.diag_sections = parse_sections(cls.diag_text)

    def test_package_has_five_requested_actions_and_helpers(self):
        self.assertEqual(set(self.package_sections), MENU_ENTRIES)
        self.assertTrue(STATE_INI.is_file())
        self.assertTrue(OPS_INI.is_file())
        self.assertTrue(DIAG_INI.is_file())
        self.assertRegex(self.package_text, r"(?ms)^\[\*Диагностика сети\]\n;mode=forwarder\n")
        self.assertIn("package_source './diagnostics.ini'", self.package_sections["*Диагностика сети"])
        self.assertIn("exec Capture ./state.ini", self.package_sections["RoomCircuit"])
        self.assertIn("exec Enable ./operations.ini", self.package_sections["RoomCircuit"])
        self.assertIn("exec Disable ./operations.ini", self.package_sections["Nextendo"])

    def test_correct_ultrahand_header_and_hold_syntax(self):
        for key in ("title", "version", "creator", "about"):
            self.assertRegex(self.package_text, rf"(?m)^;{key}=")
        self.assertIn(";version=0.4.0", self.package_text)
        self.assertNotIn(";mode=hold", self.package_text)
        for action in ACTIONS:
            self.assertIn(";hold=true", self.package_text.split(f"[{action}]", 1)[1].split("[", 1)[0])

    def test_helpers_use_only_supported_command_families(self):
        allowed = {"try:", "path_exists", "!path_exists", "module_is_active",
                    "!module_is_active", "touch", "delete", "notify", "reboot", "exec"}
        for label, sections in (("state.ini", self.state_sections),
                                ("operations.ini", self.ops_sections)):
            for section, commands in sections.items():
                for raw in commands:
                    op = shlex.split(raw)[0]
                    self.assertIn(op, allowed, (label, section, raw))

    def test_diagnostics_uses_supported_table_sections_only(self):
        for section in self.diag_text.split("\\n[")[1:]:
            pass
        self.assertNotIn(";mode=text", self.diag_text)
        self.assertGreaterEqual(self.diag_text.count(";mode=table"), 3)
        self.assertIn("[*Диагностика сети]", self.package_text)
        self.assertIn(";mode=forwarder", self.package_text)

    def test_diagnostics_read_only_views_cover_prelude_settings(self):
        self.assertIn("ini_file /atmosphere/config/system_settings.ini", self.diag_text)
        self.assertIn("ini_file /exosphere.ini", self.diag_text)
        self.assertIn("{ini_file(atmosphere, enable_dns_mitm)}", self.diag_text)
        self.assertIn("{ini_file(atmosphere, add_defaults_to_dns_hosts)}", self.diag_text)
        self.assertIn("{ini_file(exosphere, blank_prodinfo_emummc)}", self.diag_text)
        self.assertIn("/prelude_trace.txt", self.diag_text)
        forbidden = {"touch", "delete", "move", "copy", "mirror_delete",
                     "mirror_copy", "set-ini-val", "set-ini-key",
                     "remove-ini-key", "add-ini-section"}
        for raw in self.diag_text.splitlines():
            line = raw.strip()
            if not line or line.startswith((";", "[", "'")):
                continue
            self.assertNotIn(shlex.split(line)[0], forbidden, raw)

    def test_state_capture_guards_against_missing_sysmodule_binary(self):
        self.assertIn(f"path_exists {EXEFS}", self.state_text)
        self.assertIn(f"!path_exists {EXEFS}", self.state_text)
        self.assertIn(f"notify 'RoomCircuit exefs.nsp is missing. Reinstall the RoomCircuit sysmodule.'",
                      self.state_text)

    def test_only_roomcircuit_boot_flag_is_changed_in_atmosphere(self):
        allowed_system_target = FLAG
        for section_name, commands in self.ops_sections.items():
            for raw in commands:
                parts = shlex.split(raw)
                if parts[0] in {"touch", "delete"} and parts[1].startswith("/"):
                    self.assertEqual(parts[1], allowed_system_target, (section_name, raw))
        for raw in self.state_text.splitlines():
            line = raw.strip()
            if line.startswith(("touch ", "delete ")):
                target = shlex.split(line)[1]
                if target.startswith("/"):
                    self.assertEqual(target, allowed_system_target, raw)
        self.assertNotIn("4200000000000666", self.package_text + self.state_text + self.ops_text + self.diag_text)
        self.assertNotRegex(
            self.package_text + self.state_text + self.ops_text + self.diag_text,
            r"(?m)^(?:delete|touch|move|copy|mirror_delete|mirror_copy)\s+/(?:atmosphere/hosts|atmosphere/config|exefs_patches|nro_patches|exosphere\.ini|config/RoomCircuit)",
        )

    def test_original_enabled_state_is_restored_after_disable(self):
        model = UltrahandInterpreterModel(initial_flag=True)
        self.assertTrue(model.action("Nextendo"))
        self.assertNotIn(FLAG, model.files)
        self.assertIn(ORIGINAL_ON, model.files)
        self.assertEqual(model.reboots, 1)

        self.assertTrue(model.action("Откатить все настройки плагина"))
        self.assertIn(FLAG, model.files)
        self.assertEqual(model.reboots, 2)

    def test_original_disabled_state_is_restored_after_enable(self):
        model = UltrahandInterpreterModel(initial_flag=False)
        self.assertTrue(model.action("RoomCircuit"))
        self.assertIn(FLAG, model.files)
        self.assertIn(ORIGINAL_OFF, model.files)
        self.assertEqual(model.reboots, 1)

        self.assertTrue(model.action("Откатить все настройки плагина"))
        self.assertNotIn(FLAG, model.files)
        self.assertEqual(model.reboots, 2)

    def test_bulk_actions_match_individual_actions(self):
        bulk_on = UltrahandInterpreterModel(initial_flag=False)
        item_on = UltrahandInterpreterModel(initial_flag=False)
        bulk_on.action("Включить все")
        item_on.action("RoomCircuit")
        self.assertEqual(FLAG in bulk_on.files, FLAG in item_on.files)
        self.assertEqual(bulk_on.reboots, item_on.reboots)

        bulk_off = UltrahandInterpreterModel(initial_flag=True)
        item_off = UltrahandInterpreterModel(initial_flag=True)
        bulk_off.action("Выключить все")
        item_off.action("Nextendo")
        self.assertEqual(FLAG in bulk_off.files, FLAG in item_off.files)
        self.assertEqual(bulk_off.reboots, item_off.reboots)

    def test_enable_from_saved_disabled_baseline_really_enables(self):
        model = UltrahandInterpreterModel(initial_flag=False)
        model.action("Выключить все")  # Captures OFF; no-op.
        model.reboots = 0
        model.action("RoomCircuit")
        self.assertIn(FLAG, model.files)
        self.assertEqual(model.reboots, 1)

    def test_repeated_same_mode_is_idempotent(self):
        model = UltrahandInterpreterModel(initial_flag=True)
        model.action("Nextendo")
        self.assertEqual(model.reboots, 1)
        model.action("Nextendo")
        self.assertEqual(model.reboots, 1)
        self.assertNotIn(FLAG, model.files)

    def test_flag_on_but_inactive_module_reboots_to_apply_enabled_mode(self):
        model = UltrahandInterpreterModel(initial_flag=True, active=False)
        model.action("RoomCircuit")
        self.assertIn(FLAG, model.files)
        self.assertTrue(model.active)
        self.assertEqual(model.reboots, 1)

    def test_flag_off_but_active_module_reboots_to_unload_disabled_mode(self):
        model = UltrahandInterpreterModel(initial_flag=False, active=True)
        model.action("Nextendo")
        self.assertNotIn(FLAG, model.files)
        self.assertFalse(model.active)
        self.assertEqual(model.reboots, 1)

    def test_failed_touch_does_not_reboot_or_claim_success(self):
        model = UltrahandInterpreterModel(
            initial_flag=False, fail_touches={FLAG}
        )
        model.action("RoomCircuit")
        self.assertNotIn(FLAG, model.files)
        self.assertEqual(model.reboots, 0)
        self.assertFalse(any("Rebooting" in n for n in model.notifications))

    def test_failed_delete_does_not_reboot_or_claim_success(self):
        model = UltrahandInterpreterModel(
            initial_flag=True, fail_deletes={FLAG}
        )
        model.action("Nextendo")
        self.assertIn(FLAG, model.files)
        self.assertEqual(model.reboots, 0)
        self.assertFalse(any("Rebooting" in n for n in model.notifications))

    def test_missing_module_or_flags_folder_is_non_destructive(self):
        model = UltrahandInterpreterModel(module=False, flags_dir=False)
        model.action("RoomCircuit")
        self.assertNotIn(FLAG, model.files)
        self.assertNotIn(BASELINE, model.files)
        self.assertEqual(model.reboots, 0)

        broken = UltrahandInterpreterModel(module=False, flags_dir=True)
        broken.action("RoomCircuit")
        self.assertNotIn(FLAG, broken.files)
        self.assertNotIn(BASELINE, broken.files)
        self.assertEqual(broken.reboots, 0)

    def test_missing_exefs_binary_is_non_destructive(self):
        model = UltrahandInterpreterModel(module=True, flags_dir=True)
        model.files.discard(EXEFS)
        model.action("RoomCircuit")
        self.assertNotIn(FLAG, model.files)
        self.assertNotIn(BASELINE, model.files)
        self.assertEqual(model.reboots, 0)

    def test_rollback_without_snapshot_does_not_create_one(self):
        model = UltrahandInterpreterModel(initial_flag=True)
        model.action("Откатить все настройки плагина")
        self.assertNotIn(BASELINE, model.files)
        self.assertIn(FLAG, model.files)
        self.assertEqual(model.reboots, 0)

    def test_corrupt_snapshot_blocks_mode_changes(self):
        model = UltrahandInterpreterModel(initial_flag=False)
        model.files.add(BASELINE)
        model.files.add(ORIGINAL_ON)
        model.files.add(ORIGINAL_OFF)
        model.action("RoomCircuit")
        self.assertNotIn(FLAG, model.files)
        self.assertIn(INVALID, model.files)
        self.assertEqual(model.reboots, 0)

    def test_legacy_v02_enabled_snapshot_is_migrated(self):
        model = UltrahandInterpreterModel(initial_flag=False)
        model.files.add(STATE + "/baseline_captured.flag")
        model.files.add(STATE + "/boot2.flag.original")
        model.action("Nextendo")
        self.assertIn(ORIGINAL_ON, model.files)
        self.assertIn(BASELINE, model.files)
        self.assertNotIn(FLAG, model.files)
        model.action("Откатить все настройки плагина")
        self.assertIn(FLAG, model.files)

    def test_legacy_v02_disabled_snapshot_is_migrated(self):
        model = UltrahandInterpreterModel(initial_flag=True)
        model.files.add(STATE + "/baseline_captured.flag")
        model.files.add(STATE + "/boot2.flag.was_absent")
        model.action("RoomCircuit")
        self.assertIn(ORIGINAL_OFF, model.files)
        self.assertIn(BASELINE, model.files)
        self.assertIn(FLAG, model.files)
        model.action("Откатить все настройки плагина")
        self.assertNotIn(FLAG, model.files)


if __name__ == "__main__":
    unittest.main()
