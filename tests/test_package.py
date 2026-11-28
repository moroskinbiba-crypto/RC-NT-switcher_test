from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "switch/.packages/RC-NT-Switcher/package.ini"
MODULE = "/atmosphere/contents/4200000000000010"
FLAG = MODULE + "/flags/boot2.flag"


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
        self.assertNotIn("[info]", self.text)

    def test_exactly_two_mode_actions(self):
        self.assertEqual(set(self.entries), {"Nextendo", "RoomCircuit"})

    def test_both_actions_require_hold_confirmation(self):
        for name in ("Nextendo", "RoomCircuit"):
            block = self.text.split(f"[{name}]", 1)[1]
            self.assertRegex(block.split("[", 1)[0], r"(?m)^;mode=hold$")

    def test_nextendo_only_removes_roomcircuit_boot_flag(self):
        commands = self.entries["Nextendo"]
        self.assertEqual(
            commands,
            [
                "try:",
                f"path_exists {FLAG}",
                f"delete {FLAG}",
                "notify 'RoomCircuit LDN autostart disabled. Rebooting...'",
                "reboot",
            ],
        )

    def test_roomcircuit_only_creates_flag_when_module_is_installed(self):
        commands = self.entries["RoomCircuit"]
        self.assertEqual(
            commands,
            [
                "try:",
                f"path_exists {MODULE}/flags",
                f"!path_exists {FLAG}",
                f"touch {FLAG}",
                "notify 'RoomCircuit LDN autostart enabled. Rebooting...'",
                "reboot",
            ],
        )

    def test_no_other_system_paths_are_mutated(self):
        mutations = re.findall(r"(?m)^(?:delete|touch|move|copy|mirror_delete|mirror_copy)\s+([^\s]+)", self.text)
        self.assertEqual(mutations, [FLAG, FLAG])
        self.assertNotRegex(
            self.text,
            r"(?m)^(?:delete|touch|move|copy|mirror_delete|mirror_copy)\s+/(?:atmosphere/hosts|atmosphere/config|exefs_patches|nro_patches|exosphere\.ini|config/RoomCircuit)",
        )

    def test_roomcircuit_flag_is_only_marker_used(self):
        self.assertEqual(self.text.count("4200000000000010"), 4)
        self.assertNotIn("4200000000000666", self.text)


if __name__ == "__main__":
    unittest.main()
