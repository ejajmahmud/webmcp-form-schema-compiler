# WebMCP Form Schema Compiler ⚡

<p align="center">
  <img src="assets/architecture.svg" alt="WebMCP Form Schema Compiler Architecture" width="100%">
</p>

<p align="center">
  <a href="https://github.com/ejajmahmud/webmcp-form-schema-compiler/releases"><img src="https://img.shields.io/github/v/release/ejajmahmud/webmcp-form-schema-compiler?color=blue&label=version" alt="GitHub release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.9+-3776AB.svg?style=flat&logo=python&logoColor=white" alt="Python 3.9+"></a>
  <a href="https://github.com/ejajmahmud/webmcp-form-schema-compiler/actions"><img src="https://img.shields.io/badge/tests-passing-brightgreen.svg" alt="Tests"></a>
</p>

**WebMCP Form Schema Compiler** is a production-ready developer tool and connector: Compiles WebMCP-annotated HTML forms into validated JSON Schema tools and risk tiers.

---

## 🚀 Problem Statement

WebMCP exposes browser <form> controls to AI agents via declarative attributes like toolname, tooldescription, toolparamdescription, and toolautosubmit, yet handwritten HTML attributes frequently drift from valid JSON Schema types or silently permit autosubmit on destructive POST actions.

---

## ⚡ Architecture Flow

```mermaid
flowchart LR
    HTML["WebMCP HTML Form"] --> Parse["HTMLParser Form Scanner"]
    Parse --> Meta["toolname & tooldescription"]
    Parse --> Fields["Control & Constraint Extractor"]
    Fields --> Schema["JSON Schema Compiler"]
    Meta --> Risk["Autosubmit & Mutating Risk Tier"]
    Fields --> Risk
    Schema --> Tool["WebMcpToolSpec"]
    Risk --> Tool
```

---

## 📊 Performance Benchmarks

| Metric | Manual JSON Schema | Regex Tag Scraper | WebMCP Form Schema Compiler | Improvement |
|---|---|---|---|---|
| Nested Select/Option Parsing | Hand-coded | Breaks on multiline | Full `html.parser` state | **Zero markup drift** |
| Autosubmit Safety Audit | Undetected | Ignored | Method + field risk scoring | **Blocks unsafe writes** |
| Validation Constraints | Lost in HTML | Partial | `min`/`max`/`pattern`/`enum` | **Complete JSON Schema** |

---

## 🛠️ Installation & Quickstart

```bash
pip install webmcp_form_schema_compiler
```

### Python API

```python
from webmcp_form_schema_compiler import compile_webmcp_forms

html = '''
<form toolname="book_flight" tooldescription="Reserve a passenger flight" method="POST" action="/book">
  <input type="text" name="origin" required toolparamdescription="3-letter IATA departure airport" pattern="[A-Z]{3}">
  <input type="number" name="seats" min="1" max="6" required toolparamdescription="Number of seats">
  <select name="cabin" toolparamdescription="Cabin class">
    <option value="economy">Economy</option>
    <option value="business">Business</option>
  </select>
</form>
'''

tools = compile_webmcp_forms(html)
print(tools[0].name, tools[0].risk_level, tools[0].parameters_schema["required"])
```

### CLI Usage

```bash
webmcp-form-schema-compiler --help
```

---

## 📄 License

MIT License © 2026 Ejaj Mahmud
