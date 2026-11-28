from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "switch/.packages/RC-NT-Switcher/package.ini"
MODULE = "/atmosphere/contents/4200000000000010"
FLAG = MODULE + "/flags/boot2.flag"
STATE = "./state"
BASELINE = STATE + "/baseline_captured.flag"
BACKUP = STATE + "/boot2.flag.original"
ABSENT = STATE + "/boot2.flag.was_absent"

EXPECTED_SECTIONS = {
    "Nextendo",
    "RoomCircuit",
    "Включить все",
    "Выключить все",
    "Откатить все настройки плагина",
}


def sections(text):
    result = {}
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1]
            result[current] = []
        elif current and line and not line.startswith(";"):
            result[current].append(line)
    return result


class PackageContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = PACKAGE.read_text(encoding="utf-8")
        cls.entries = sections(cls.text)

    def test_metadata_uses_ultrahand_header_directives(self):
        for key in ("title", "version", "creator", "about"):
            self.assertRegex(self.text, rf"(?m)^;{key}=")
        self.assertIn(";version=0.2.0", self.text)
        self.assertNotIn("[info]", self.text)

    def test_all_five_actions_are_present(self):
        self.assertEqual(set(self.entries), EXPECTED_SECTIONS)

    def test_all_actions_require_hold_confirmation(self):
        for name in EXPECTED_SECTIONS:
            block = self.text.split(f"[{name}]", 1)[1]
            self.assertRegex(block.split("[", 1)[0], r"(?m)^;mode=hold$")

    def test_each_mode_action_captures_original_flag_state_once(self):
        for name in ("Nextendo", "RoomCircuit", "Включить все", "Выключить все"):
            commands = self.entries[name]
            joined = "\n".join(commands)
            self.assertIn(f"path_exists {MODULE}/flags", joined)
            self.assertIn(f"!path_exists {BASELINE}", joined)
            self.assertIn(f"copy {FLAG} {BACKUP}", joined)
            self.assertIn(f"touch {BASELINE}", joined)
            self.assertIn(f"!path_exists {FLAG}", joined)
            self.assertIn(f"touch {ABSENT}", joined)
        self.assertNotIn(f"touch {BASELINE}", self.entries["Откатить все настройки плагина"])

    def test_individual_and_bulk_enable_are_idempotent(self):
        for name in ("RoomCircuit", "Включить все"):
            commands = self.entries[name]
            self.assertIn(f"touch {FLAG}", commands)
            self.assertIn(f"path_exists {FLAG}", commands)
            self.assertIn("notify 'RoomCircuit is already enabled. No changes made.'", commands)
            self.assertIn("reboot", commands)

    def test_individual_and_bulk_disable_are_idempotent(self):
        for name in ("Nextendo", "Выключить все"):
            commands = self.entries[name]
            self.assertIn(f"delete {FLAG}", commands)
            self.assertIn(f"!path_exists {FLAG}", commands)
            self.assertIn("notify 'RoomCircuit is already disabled. No changes made.'", commands)
            self.assertIn("reboot", commands)

    def test_rollback_restores_both_possible_original_states(self):
        commands = self.entries["Откатить все настройки плагина"]
        self.assertIn(f"path_exists {BASELINE}", commands)
        self.assertIn(f"path_exists {BACKUP}", commands)
        self.assertIn(f"copy {BACKUP} {FLAG}", commands)
        self.assertIn(f"path_exists {ABSENT}", commands)
        self.assertIn(f"delete {FLAG}", commands)
        self.assertIn(f"!path_exists {FLAG}", commands)
        self.assertIn("No rollback snapshot yet.", " ".join(commands))

    def test_only_roomcircuit_boot_flag_and_private_snapshot_are_mutated(self):
        allowed_copy_pairs = {(FLAG, BACKUP), (BACKUP, FLAG)}
        allowed_package_paths = {STATE, BASELINE, BACKUP, ABSENT}
        for name, commands in self.entries.items():
            for command in commands:
                parts = command.split()
                if not parts:
                    continue
                op = parts[0]
                if op in {"touch", "delete", "mkdir"}:
                    path = parts[1]
                    if path.startswith("/"):
                        self.assertEqual(path, FLAG, (name, command))
                    else:
                        self.assertIn(path, allowed_package_paths, (name, command))
                elif op == "copy":
                    self.assertIn(tuple(parts[1:3]), allowed_copy_pairs, (name, command))
        self.assertNotRegex(
            self.text,
            r"(?m)^(?:delete|touch|move|copy|mirror_delete|mirror_copy)\s+/(?:atmosphere/hosts|atmosphere/config|exefs_patches|nro_patches|exosphere\.ini|config/RoomCircuit)",
        )
        self.assertNotIn("4200000000000666", self.text)


if __name__ == "__main__":
    unittest.main()
