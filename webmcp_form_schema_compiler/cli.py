"""CLI entrypoint for webmcp-form-schema-compiler."""
import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from .core import WebMcpCompileError, compile_webmcp_forms


DEMO_HTML = """
<form toolname="search_catalog" tooldescription="Search storefront products" method="GET" action="/search">
  <input type="search" name="q" required toolparamdescription="Search keywords" minlength="2">
  <input type="number" name="max_price" min="1" max="5000" toolparamdescription="Maximum USD price">
</form>
<form toolname="delete_account" tooldescription="Permanently delete user account" method="POST" action="/account/delete" toolautosubmit>
  <input type="password" name="confirm_password" required toolparamdescription="Account password">
</form>
"""


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="webmcp-form-schema-compiler",
        description="Compile WebMCP-annotated HTML forms into JSON Schema tools and risk classifications.",
    )
    parser.add_argument("--demo", action="store_true", help="Compile built-in WebMCP demo HTML forms")
    parser.add_argument("--input", type=str, help="Path to HTML file containing WebMCP-annotated forms")
    parser.add_argument("--strict", action="store_true", help="Require tooldescription and toolparamdescription on all elements")
    args = parser.parse_args(argv)

    if args.demo:
        specs = compile_webmcp_forms(DEMO_HTML)
        print(json.dumps({"demo": True, "tools": [s.to_dict() for s in specs]}, indent=2))
        return 0

    if not args.input:
        parser.error("Provide --input <form.html> or --demo")

    try:
        html_src = Path(args.input).read_text(encoding="utf-8")
        specs = compile_webmcp_forms(html_src, require_descriptions=args.strict)
    except (OSError, WebMcpCompileError) as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 1

    print(json.dumps({"tools": [s.to_dict() for s in specs]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
