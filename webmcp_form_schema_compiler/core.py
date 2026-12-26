"""Core HTML parser, JSON Schema compiler, and risk classifier for WebMCP forms."""
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional, Tuple


TOOL_NAME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_.-]{1,63}$")
SENSITIVE_KEYWORDS = ("password", "secret", "token", "card", "cvv", "ssn", "transfer", "payment", "delete")

INPUT_TYPE_MAP: Dict[str, Tuple[str, Optional[str]]] = {
    "text": ("string", None),
    "search": ("string", None),
    "email": ("string", "email"),
    "url": ("string", "uri"),
    "date": ("string", "date"),
    "datetime-local": ("string", "date-time"),
    "tel": ("string", None),
    "password": ("string", "password"),
    "hidden": ("string", None),
    "number": ("number", None),
    "range": ("number", None),
    "checkbox": ("boolean", None),
    "radio": ("string", None),
}


class WebMcpCompileError(ValueError):
    """Raised when WebMCP HTML markup cannot be compiled into a valid tool specification."""


@dataclass(frozen=True)
class WebMcpToolParam:
    """Compiled parameter definition extracted from a WebMCP form control."""

    name: str
    json_type: str
    description: str
    required: bool = False
    format_hint: Optional[str] = None
    enum_values: Tuple[str, ...] = ()
    constraints: Dict[str, Any] = field(default_factory=dict)

    def to_schema_property(self) -> Dict[str, Any]:
        prop: Dict[str, Any] = {"type": self.json_type}
        if self.description:
            prop["description"] = self.description
        if self.format_hint:
            prop["format"] = self.format_hint
        if self.enum_values:
            prop["enum"] = list(self.enum_values)
        prop.update(self.constraints)
        return prop


@dataclass
class WebMcpToolSpec:
    """Compiled WebMCP tool specification and risk assessment."""

    name: str
    description: str
    method: str
    action: str
    autosubmit: bool
    risk_level: str
    parameters_schema: Dict[str, Any]
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "method": self.method,
            "action": self.action,
            "autosubmit": self.autosubmit,
            "risk_level": self.risk_level,
            "parameters_schema": self.parameters_schema,
            "warnings": self.warnings,
        }


def _parse_number(raw: Optional[str]) -> Optional[float]:
    if raw is None or raw == "":
        return None
    try:
        val = float(raw)
        return int(val) if val.is_integer() else val
    except ValueError:
        return None


def _parse_int(raw: Optional[str]) -> Optional[int]:
    if raw is None or raw == "":
        return None
    try:
        return int(raw)
    except ValueError:
        return None


class WebMcpFormParser(HTMLParser):
    """Streaming HTMLParser extracting WebMCP-annotated <form> definitions."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.forms: List[Dict[str, Any]] = []
        self._current_form: Optional[Dict[str, Any]] = None
        self._current_select: Optional[Dict[str, Any]] = None
        self._current_option: Optional[Dict[str, Any]] = None
        self._current_textarea: Optional[Dict[str, Any]] = None

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        attr_map: Dict[str, Optional[str]] = {k.lower(): v for k, v in attrs}

        if t == "form" and "toolname" in attr_map:
            self._current_form = {
                "toolname": (attr_map.get("toolname") or "").strip(),
                "tooldescription": (attr_map.get("tooldescription") or "").strip(),
                "toolautosubmit": "toolautosubmit" in attr_map and (attr_map.get("toolautosubmit") or "").lower() != "false",
                "method": (attr_map.get("method") or "GET").strip().upper(),
                "action": (attr_map.get("action") or "").strip(),
                "controls": [],
            }
            return

        if self._current_form is None:
            return

        if t == "input":
            input_type = (attr_map.get("type") or "text").strip().lower()
            if input_type in ("submit", "reset", "button", "image"):
                return
            name = (attr_map.get("name") or "").strip()
            if not name:
                return
            self._current_form["controls"].append({
                "tag": "input",
                "type": input_type,
                "name": name,
                "description": (attr_map.get("toolparamdescription") or attr_map.get("placeholder") or "").strip(),
                "required": "required" in attr_map,
                "attrs": attr_map,
            })
        elif t == "select":
            name = (attr_map.get("name") or "").strip()
            if name:
                self._current_select = {
                    "tag": "select",
                    "type": "select",
                    "name": name,
                    "description": (attr_map.get("toolparamdescription") or "").strip(),
                    "required": "required" in attr_map,
                    "attrs": attr_map,
                    "options": [],
                }
        elif t == "option" and self._current_select is not None:
            self._current_option = {
                "value": attr_map.get("value"),
                "label_parts": [],
            }
        elif t == "textarea":
            name = (attr_map.get("name") or "").strip()
            if name:
                self._current_textarea = {
                    "tag": "textarea",
                    "type": "textarea",
                    "name": name,
                    "description": (attr_map.get("toolparamdescription") or attr_map.get("placeholder") or "").strip(),
                    "required": "required" in attr_map,
                    "attrs": attr_map,
                }

    def handle_data(self, data: str) -> None:
        if self._current_option is not None:
            self._current_option["label_parts"].append(data)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "option" and self._current_option is not None and self._current_select is not None:
            label = "".join(self._current_option["label_parts"]).strip()
            val = self._current_option["value"]
            chosen = val if val is not None else label
            if chosen != "":
                self._current_select["options"].append(chosen)
            self._current_option = None
        elif t == "select" and self._current_select is not None and self._current_form is not None:
            self._current_form["controls"].append(self._current_select)
            self._current_select = None
        elif t == "textarea" and self._current_textarea is not None and self._current_form is not None:
            self._current_form["controls"].append(self._current_textarea)
            self._current_textarea = None
        elif t == "form" and self._current_form is not None:
            self.forms.append(self._current_form)
            self._current_form = None


def _classify_risk(method: str, autosubmit: bool, action: str, params: List[WebMcpToolParam]) -> Tuple[str, List[str]]:
    warnings: List[str] = []
    mutating = method in ("POST", "PUT", "PATCH", "DELETE")
    sensitive_hits = [
        p.name for p in params
        if any(kw in p.name.lower() or kw in p.description.lower() for kw in SENSITIVE_KEYWORDS)
    ]
    if any(kw in action.lower() for kw in ("delete", "remove", "pay", "checkout", "transfer")):
        sensitive_hits.append("action_path")

    if mutating and autosubmit and sensitive_hits:
        warnings.append("toolautosubmit enabled on mutating form with sensitive parameters.")
        return "critical", warnings
    if mutating and autosubmit:
        warnings.append("toolautosubmit enabled on state-changing HTTP method; require user confirmation.")
        return "high", warnings
    if mutating or sensitive_hits:
        if autosubmit:
            warnings.append("toolautosubmit should be omitted when handling sensitive fields.")
        return "medium", warnings
    return "low", warnings


def compile_webmcp_forms(html_source: str, require_descriptions: bool = False) -> List[WebMcpToolSpec]:
    """Parse HTML and compile every WebMCP-annotated <form> into a JSON Schema tool spec."""
    if not isinstance(html_source, str) or not html_source.strip():
        raise WebMcpCompileError("HTML source must be a non-empty string.")

    parser = WebMcpFormParser()
    parser.feed(html_source)
    parser.close()

    if not parser.forms:
        raise WebMcpCompileError("No <form toolname='...'> elements found in HTML.")

    compiled: List[WebMcpToolSpec] = []
    seen_names: set = set()

    for form in parser.forms:
        name = form["toolname"]
        if not TOOL_NAME_RE.match(name):
            raise WebMcpCompileError(f"Invalid WebMCP toolname '{name}'.")
        if name in seen_names:
            raise WebMcpCompileError(f"Duplicate WebMCP toolname '{name}'.")
        seen_names.add(name)

        desc = form["tooldescription"]
        if require_descriptions and not desc:
            raise WebMcpCompileError(f"Form '{name}' is missing required 'tooldescription'.")

        params: List[WebMcpToolParam] = []
        properties: Dict[str, Any] = {}
        required_fields: List[str] = []

        for ctrl in form["controls"]:
            ctrl_name = ctrl["name"]
            ctrl_desc = ctrl["description"]
            if require_descriptions and not ctrl_desc:
                raise WebMcpCompileError(f"Control '{ctrl_name}' in '{name}' missing 'toolparamdescription'.")

            attrs = ctrl["attrs"]
            constraints: Dict[str, Any] = {}

            if ctrl["tag"] == "select":
                json_type, fmt = "string", None
                enum_vals = tuple(ctrl["options"])
            else:
                json_type, fmt = INPUT_TYPE_MAP.get(ctrl["type"], ("string", None))
                enum_vals = ()

            if json_type == "number":
                min_v = _parse_number(attrs.get("min"))
                max_v = _parse_number(attrs.get("max"))
                if min_v is not None:
                    constraints["minimum"] = min_v
                if max_v is not None:
                    constraints["maximum"] = max_v
            elif json_type == "string":
                min_len = _parse_int(attrs.get("minlength"))
                max_len = _parse_int(attrs.get("maxlength"))
                if min_len is not None:
                    constraints["minLength"] = min_len
                if max_len is not None:
                    constraints["maxLength"] = max_len
                if attrs.get("pattern"):
                    constraints["pattern"] = attrs["pattern"]

            param = WebMcpToolParam(
                name=ctrl_name,
                json_type=json_type,
                description=ctrl_desc,
                required=bool(ctrl["required"]),
                format_hint=fmt,
                enum_values=enum_vals,
                constraints=constraints,
            )
            params.append(param)
            properties[ctrl_name] = param.to_schema_property()
            if param.required and ctrl_name not in required_fields:
                required_fields.append(ctrl_name)

        risk_level, warnings = _classify_risk(form["method"], form["toolautosubmit"], form["action"], params)
        if not desc:
            warnings.append("Missing tooldescription attribute on <form>.")

        schema = {
            "type": "object",
            "properties": properties,
            "required": required_fields,
            "additionalProperties": False,
        }
        compiled.append(
            WebMcpToolSpec(
                name=name,
                description=desc,
                method=form["method"],
                action=form["action"],
                autosubmit=form["toolautosubmit"],
                risk_level=risk_level,
                parameters_schema=schema,
                warnings=warnings,
            )
        )

    return compiled
