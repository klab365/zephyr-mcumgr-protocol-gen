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
        self.assertIn("#define MCUMGR_DEVICE_INFO_CONFIGURE_OP 2U", header)
        self.assertEqual(
            gen.entry_types(data),
            ["device_info_request", "device_info_response", "configure_request", "configure_response"],
        )

    def test_header_guards_are_derived_from_output_filename(self):
        manifest = SCRIPT.parents[1] / "examples/basic/protocol/protocol.yml"
        data, _ = gen.load_manifest(manifest)
        first_guard = gen.header_guard(Path("device_info_ids.h"))
        second_guard = gen.header_guard(Path("diagnostics_ids.h"))
        self.assertEqual(first_guard, "MCUMGR_DEVICE_INFO_IDS_H")
        first_header = gen.generate(data, first_guard)
        second_header = gen.generate(data, second_guard)
        self.assertIn(f"#ifndef {first_guard}", first_header)
        self.assertIn(f"#ifndef {second_guard}", second_header)
        self.assertNotEqual(first_guard, second_guard)

    def test_output_format_is_inferred_from_extension(self):
        self.assertEqual(gen.output_format(Path("protocol.h")), "ids")
        self.assertEqual(gen.output_format(Path("protocol.md")), "markdown")
        self.assertEqual(gen.output_format(Path("protocol.adoc")), "asciidoc")
        with self.assertRaisesRegex(ValueError, "unsupported output extension"):
            gen.output_format(Path("protocol.txt"))

    def test_documentation_exports(self):
        manifest = SCRIPT.parents[1] / "examples/basic/protocol/protocol.yml"
        data, cddl_rules = gen.load_manifest(manifest)
        markdown = gen.generate_docs(data, "markdown", cddl_rules)
        asciidoc = gen.generate_docs(data, "asciidoc", cddl_rules)
        self.assertIn("# MCUmgr Protocol Reference", markdown)
        self.assertIn("| `configure` | 1 | `write` (2)", markdown)
        self.assertIn('"uptime_seconds" => uint', markdown)
        self.assertIn('"enabled" => bool', asciidoc)
        self.assertIn("= MCUmgr Protocol Reference", asciidoc)
        self.assertIn("|===", asciidoc)
        self.assertIn("| `configure`", asciidoc)

    def test_unknown_manifest_fields_are_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "schema.cddl").write_text("request = {}\nresponse = {}\n", encoding="utf-8")
            (root / "manifest.yml").write_text(
                "schema: schema.cddl\ngroups:\n  g:\n    id: 1\n    surprise: true\n    commands:\n"
                "      c:\n        id: 0\n        op: read\n        request: request\n        response: response\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "group g: unknown field.*surprise"):
                gen.load_manifest(root / "manifest.yml")

    def test_duplicate_yaml_keys_are_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = root / "manifest.yml"
            manifest.write_text("schema: a.cddl\nschema: b.cddl\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate key 'schema'"):
                gen.load_manifest(manifest)

    def test_case_colliding_command_names_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "schema.cddl").write_text("request = {}\nresponse = {}\n", encoding="utf-8")
            (root / "manifest.yml").write_text(
                "schema: schema.cddl\ngroups:\n  g:\n    id: 1\n    commands:\n"
                "      read:\n        id: 0\n        op: read\n        request: request\n        response: response\n"
                "      READ:\n        id: 1\n        op: read\n        request: request\n        response: response\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "generate the same C macro prefix"):
                gen.load_manifest(root / "manifest.yml")

    def test_duplicate_cddl_rules_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "schema.cddl").write_text(
                "request = {}\nrequest = uint\nresponse = {}\n", encoding="utf-8"
            )
            (root / "manifest.yml").write_text(
                "schema: schema.cddl\ngroups:\n  g:\n    id: 1\n    commands:\n"
                "      c:\n        id: 0\n        op: read\n        request: request\n        response: response\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "duplicate CDDL rule 'request'"):
                gen.load_manifest(root / "manifest.yml")

    def test_unhashable_operation_has_validation_error(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "schema.cddl").write_text("request = {}\nresponse = {}\n", encoding="utf-8")
            (root / "manifest.yml").write_text(
                "schema: schema.cddl\ngroups:\n  g:\n    id: 1\n    commands:\n"
                "      c:\n        id: 0\n        op: [read]\n        request: request\n        response: response\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "commands.c.op must be one of read, write"):
                gen.load_manifest(root / "manifest.yml")

    def test_smp_request_opcode_values(self):
        self.assertEqual(gen.OPERATIONS, {"read": 0, "write": 2})

    def test_write_read_is_not_an_smp_request_opcode(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "schema.cddl").write_text("request = {}\nresponse = {}\n", encoding="utf-8")
            (root / "manifest.yml").write_text(
                "schema: schema.cddl\ngroups:\n  g:\n    id: 1\n    commands:\n"
                "      c:\n        id: 0\n        op: write_read\n"
                "        request: request\n        response: response\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "op must be one of read, write"):
                gen.load_manifest(root / "manifest.yml")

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
