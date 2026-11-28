import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from patch_upptime_node_runtime import patch_workflow_text


class PatchWorkflowNodeRuntimeTests(unittest.TestCase):
    def test_migrates_eol_node_20_to_patched_node_22(self):
        source = '      - uses: actions/setup-node@v6\n        with:\n          node-version: "20"\n'
        patched, count = patch_workflow_text(source)
        self.assertEqual(count, 1)
        self.assertIn('node-version: "22.23.4"', patched)
        self.assertNotIn('node-version: "20"', patched)

    def test_pins_unqualified_node_22_to_security_floor(self):
        source = "          node-version: 22\n"
        patched, count = patch_workflow_text(source)
        self.assertEqual(count, 1)
        self.assertEqual(patched, '          node-version: "22.23.4"\n')

    def test_migrates_older_node_lines_and_major_only_pins(self):
        source = "node-version: 20.x\nnode-version: '18'\nnode-version: 26\n"
        patched, count = patch_workflow_text(source)
        self.assertEqual(count, 3)
        self.assertEqual(
            patched,
            'node-version: "22.23.4"\nnode-version: "22.23.4"\nnode-version: "26.12.1"\n',
        )

    def test_upgrades_vulnerable_patch_on_node_24(self):
        source = '          node-version: "24.22.0" # old patch\n'
        patched, count = patch_workflow_text(source)
        self.assertEqual(count, 1)
        self.assertEqual(patched, '          node-version: "24.22.1" # old patch\n')

    def test_keeps_patched_and_newer_supported_lines(self):
        source = (
            'node-version: "22.23.4"\n'
            'node-version: "24.22.2"\n'
            'node-version: "26.13.0"\n'
        )
        patched, count = patch_workflow_text(source)
        self.assertEqual(count, 0)
        self.assertEqual(patched, source)

    def test_preserves_non_runtime_yaml_lines(self):
        source = 'name: test\nnode-version: "20" # generated\non: [push]\n'
        patched, _ = patch_workflow_text(source)
        self.assertEqual(patched, 'name: test\nnode-version: "22.23.4" # generated\non: [push]\n')


if __name__ == "__main__":
    unittest.main()
