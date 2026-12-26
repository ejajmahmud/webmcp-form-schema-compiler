"""Unit tests for webmcp-form-schema-compiler."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from webmcp_form_schema_compiler import WebMcpCompileError, compile_webmcp_forms
from webmcp_form_schema_compiler.cli import main as cli_main


class TestWebMcpFormSchemaCompiler(unittest.TestCase):
    def test_compiles_inputs_select_and_constraints(self) -> None:
        html = """
        <form toolname="create_ticket" tooldescription="Create support ticket" method="POST" action="/tickets">
          <input type="email" name="reporter" required toolparamdescription="Reporter email">
          <input type="number" name="severity" min="1" max="5" toolparamdescription="Severity 1-5">
          <select name="queue" required toolparamdescription="Target queue">
            <option value="infra">Infrastructure</option>
            <option value="billing">Billing</option>
          </select>
          <textarea name="details" maxlength="500" toolparamdescription="Ticket details"></textarea>
        </form>
        """
        specs = compile_webmcp_forms(html)
        self.assertEqual(len(specs), 1)
        spec = specs[0]
        self.assertEqual(spec.name, "create_ticket")
        self.assertEqual(spec.risk_level, "medium")
        props = spec.parameters_schema["properties"]
        self.assertEqual(props["reporter"]["format"], "email")
        self.assertEqual(props["severity"]["type"], "number")
        self.assertEqual(props["severity"]["minimum"], 1)
        self.assertEqual(props["queue"]["enum"], ["infra", "billing"])
        self.assertEqual(props["details"]["maxLength"], 500)
        self.assertEqual(spec.parameters_schema["required"], ["reporter", "queue"])

    def test_classifies_autosubmit_sensitive_post_as_critical(self) -> None:
        html = """
        <form toolname="wire_transfer" tooldescription="Send wire transfer" method="POST" action="/transfer" toolautosubmit>
          <input type="number" name="amount" required toolparamdescription="Transfer amount">
        </form>
        """
        specs = compile_webmcp_forms(html)
        self.assertEqual(specs[0].risk_level, "critical")
        self.assertTrue(specs[0].autosubmit)
        self.assertTrue(len(specs[0].warnings) >= 1)

    def test_get_search_form_is_low_risk(self) -> None:
        html = '<form toolname="find_docs" tooldescription="Search docs" method="GET"><input type="text" name="q" toolparamdescription="Query"></form>'
        specs = compile_webmcp_forms(html)
        self.assertEqual(specs[0].risk_level, "low")

    def test_strict_mode_requires_descriptions(self) -> None:
        html = '<form toolname="ping"><input type="text" name="host"></form>'
        with self.assertRaises(WebMcpCompileError):
            compile_webmcp_forms(html, require_descriptions=True)

    def test_duplicate_or_missing_toolname_raises_error(self) -> None:
        with self.assertRaises(WebMcpCompileError):
            compile_webmcp_forms("<form><input name='a'></form>")
        with self.assertRaises(WebMcpCompileError):
            compile_webmcp_forms('<form toolname="dup"></form><form toolname="dup"></form>')

    def test_cli_demo_and_input_html(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli_main(["--demo"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(len(data["tools"]), 2)
        self.assertEqual(data["tools"][1]["risk_level"], "critical")

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "form.html"
            p.write_text('<form toolname="hello" tooldescription="Say hi"><input type="checkbox" name="loud" toolparamdescription="Loud"></form>', encoding="utf-8")
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = cli_main(["--input", str(p)])
            self.assertEqual(rc2, 0)
            out = json.loads(buf2.getvalue())
            self.assertEqual(out["tools"][0]["parameters_schema"]["properties"]["loud"]["type"], "boolean")


if __name__ == "__main__":
    unittest.main()
