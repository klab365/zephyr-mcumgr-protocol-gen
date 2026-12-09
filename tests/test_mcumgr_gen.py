import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "mcumgr_gen.py"
spec = importlib.util.spec_from_file_location("mcumgr_gen", SCRIPT)
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)


class GeneratorTests(unittest.TestCase):
    def test_example_manifest_generates_ids(self):
        manifest = SCRIPT.parents[1] / "examples/basic/protocol/protocol.yml"
        data, _ = gen.load_manifest(manifest)
        header = gen.generate(data)
        self.assertIn("#define MCUMGR_GROUP_DEVICE_INFO_ID 66U", header)
        self.assertIn("#define MCUMGR_DEVICE_INFO_CONFIGURE_OP 1U", header)
        self.assertEqual(
            gen.entry_types(data),
            ["device_info_request", "device_info_response", "configure_request", "configure_response"],
        )

    def test_unknown_cddl_rule_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "schema.cddl").write_text("known = uint\n", encoding="utf-8")
            (root / "manifest.yml").write_text(
                "schema: schema.cddl\ngroups:\n  g:\n    id: 1\n    commands:\n"
                "      c:\n        id: 0\n        op: read\n"
                "        request: missing\n        response: known\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "unknown CDDL rule"):
                gen.load_manifest(root / "manifest.yml")


if __name__ == "__main__":
    unittest.main()
