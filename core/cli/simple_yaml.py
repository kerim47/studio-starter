"""Zero-dependency YAML subset reader and writer for studio config files."""

from __future__ import annotations

import re
from typing import Any


def _strip_comment(line: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx].rstrip()
    return line.rstrip()


def _split_colon(text: str) -> tuple[str, str] | None:
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(text):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == ":" and not in_single and not in_double:
            next_ch = text[idx + 1] if idx + 1 < len(text) else ""
            if next_ch == "" or next_ch.isspace():
                return text[:idx].strip(), text[idx + 1 :].strip()
    return None


def _split_inline_items(inner: str) -> list[str]:
    items: list[str] = []
    cur: list[str] = []
    in_single = False
    in_double = False
    escaped = False
    for ch in inner:
        if escaped:
            cur.append(ch)
            escaped = False
            continue
        if ch == "\\" and in_double:
            cur.append(ch)
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            cur.append(ch)
        elif ch == '"' and not in_single:
            in_double = not in_double
            cur.append(ch)
        elif ch == "," and not in_single and not in_double:
            token = "".join(cur).strip()
            if token:
                items.append(token)
            cur = []
        else:
            cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        items.append(tail)
    return items


def _parse_scalar(raw: str) -> Any:
    val = raw.strip()
    if val == "" or val in ("null", "Null", "NULL", "~"):
        return None
    if val in ("true", "True", "TRUE"):
        return True
    if val in ("false", "False", "FALSE"):
        return False
    if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
        inner = val[1:-1]
        return (
            inner.replace('\\"', '"')
            .replace("\\n", "\n")
            .replace("\\t", "\t")
            .replace("\\\\", "\\")
        )
    if len(val) >= 2 and val[0] == "'" and val[-1] == "'":
        return val[1:-1].replace("''", "'")
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(x) for x in _split_inline_items(inner)]
    if re.fullmatch(r"[+-]?\d+", val):
        try:
            return int(val)
        except ValueError:
            pass
    if re.fullmatch(r"[+-]?(?:\d+\.\d*|\.\d+)", val):
        try:
            return float(val)
        except ValueError:
            pass
    return val


def _prepare_lines(text: str) -> list[tuple[int, str, str]]:
    prepared: list[tuple[int, str, str]] = []
    for raw_line in text.splitlines():
        if raw_line.strip() in ("---", "..."):
            continue
        cleaned = _strip_comment(raw_line)
        if not cleaned.strip():
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        prepared.append((indent, cleaned.lstrip(" "), raw_line))
    return prepared


def _parse_block_scalar(
    raw_lines: list[str], start_raw_idx: int, min_indent: int
) -> tuple[str, int]:
    collected: list[str] = []
    block_indent: int | None = None
    idx = start_raw_idx
    while idx < len(raw_lines):
        line = raw_lines[idx]
        if not line.strip():
            collected.append("")
            idx += 1
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent < min_indent:
            break
        if block_indent is None:
            block_indent = indent
        collected.append(line[block_indent:] if len(line) >= block_indent else line.lstrip(" "))
        idx += 1
    while collected and collected[-1] == "":
        collected.pop()
    return "\n".join(collected), idx


def load_yaml(text: str) -> Any:
    """Parse a clean YAML subset string into Python dict/list/scalar objects."""
    raw_lines = text.splitlines()
    # Map non-empty, non-comment lines with original line index for block scalars.
    tokens: list[tuple[int, int, str]] = []
    for raw_idx, raw_line in enumerate(raw_lines):
        if raw_line.strip() in ("---", "..."):
            continue
        cleaned = _strip_comment(raw_line)
        if not cleaned.strip():
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        tokens.append((raw_idx, indent, cleaned.lstrip(" ")))

    if not tokens:
        return {}

    def parse_node(pos: int, expected_indent: int) -> tuple[Any, int]:
        _, indent, content = tokens[pos]
        if content.startswith("- ") or content == "-":
            return parse_list(pos, indent)
        return parse_dict(pos, indent)

    def advance_past_raw(pos: int, end_raw_idx: int) -> int:
        while pos < len(tokens) and tokens[pos][0] < end_raw_idx:
            pos += 1
        return pos

    def parse_list(pos: int, base_indent: int) -> tuple[list[Any], int]:
        result: list[Any] = []
        while pos < len(tokens):
            raw_idx, indent, content = tokens[pos]
            if indent < base_indent or not (content.startswith("- ") or content == "-"):
                break
            if indent > base_indent:
                break
            after_dash = content[1:].strip() if content != "-" else ""
            if after_dash == "|":
                block_text, end_raw = _parse_block_scalar(raw_lines, raw_idx + 1, indent + 1)
                result.append(block_text)
                pos = advance_past_raw(pos + 1, end_raw)
                continue
            if not after_dash:
                if pos + 1 < len(tokens) and tokens[pos + 1][1] > indent:
                    val, pos = parse_node(pos + 1, tokens[pos + 1][1])
                    result.append(val)
                else:
                    result.append(None)
                    pos += 1
                continue
            kv = _split_colon(after_dash)
            if kv is not None:
                key, val_raw = kv
                item_dict: dict[str, Any] = {}
                key = str(_parse_scalar(key)) if key.startswith(("'", '"')) else key
                if val_raw == "|":
                    block_text, end_raw = _parse_block_scalar(raw_lines, raw_idx + 1, indent + 2)
                    item_dict[key] = block_text
                    pos = advance_past_raw(pos + 1, end_raw)
                elif val_raw == "":
                    if pos + 1 < len(tokens) and tokens[pos + 1][1] > indent + 1:
                        nested, pos = parse_node(pos + 1, tokens[pos + 1][1])
                        item_dict[key] = nested
                    else:
                        item_dict[key] = {}
                        pos += 1
                else:
                    item_dict[key] = _parse_scalar(val_raw)
                    pos += 1
                if pos < len(tokens) and tokens[pos][1] > indent and not tokens[pos][2].startswith("-"):
                    rest, pos = parse_dict(pos, tokens[pos][1])
                    item_dict.update(rest)
                result.append(item_dict)
                continue
            result.append(_parse_scalar(after_dash))
            pos += 1
        return result, pos

    def parse_dict(pos: int, base_indent: int) -> tuple[dict[str, Any], int]:
        result: dict[str, Any] = {}
        while pos < len(tokens):
            raw_idx, indent, content = tokens[pos]
            if indent < base_indent:
                break
            if indent > base_indent:
                raise ValueError(f"Beklenmeyen girinti (satir {raw_idx + 1}): {content}")
            if content.startswith("- ") or content == "-":
                break
            kv = _split_colon(content)
            if kv is None:
                raise ValueError(f"Gecersiz YAML satiri (satir {raw_idx + 1}): {content}")
            key, val_raw = kv
            key = str(_parse_scalar(key)) if key.startswith(("'", '"')) else key
            if val_raw == "|":
                block_text, end_raw = _parse_block_scalar(raw_lines, raw_idx + 1, indent + 1)
                result[key] = block_text
                pos = advance_past_raw(pos + 1, end_raw)
            elif val_raw == "":
                if pos + 1 < len(tokens) and tokens[pos + 1][1] > indent:
                    nested, pos = parse_node(pos + 1, tokens[pos + 1][1])
                    result[key] = nested
                else:
                    result[key] = {}
                    pos += 1
            else:
                result[key] = _parse_scalar(val_raw)
                pos += 1
        return result, pos

    parsed, _ = parse_node(0, tokens[0][1])
    return parsed


def _needs_quotes(val: str) -> bool:
    if val == "":
        return True
    if val.lower() in ("true", "false", "null", "~"):
        return True
    if re.fullmatch(r"[+-]?\d+(?:\.\d*)?", val):
        return True
    if val[0] in ("@", "#", "&", "*", "!", "|", ">", "'", '"', "%", "-", "[", "{"):
        return True
    if ": " in val or val.endswith(":") or " #" in val or val != val.strip():
        return True
    return False


def _format_scalar(val: Any) -> str:
    if val is None:
        return "null"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return str(val)
    text = str(val)
    if _needs_quotes(text):
        escaped = text.replace("\\", "\\\\").replace('"', '\\"').replace("\t", "\\t")
        return f'"{escaped}"'
    return text


def _dump_lines(data: Any, indent: int) -> list[str]:
    prefix = " " * indent
    lines: list[str] = []
    if isinstance(data, dict):
        if not data:
            return [f"{prefix}{{}}"]
        for key, val in data.items():
            k_str = _format_scalar(key) if not re.fullmatch(r"[A-Za-z0-9_.-]+", str(key)) else str(key)
            if isinstance(val, dict):
                if not val:
                    lines.append(f"{prefix}{k_str}: {{}}")
                else:
                    lines.append(f"{prefix}{k_str}:")
                    lines.extend(_dump_lines(val, indent + 2))
            elif isinstance(val, list):
                if not val:
                    lines.append(f"{prefix}{k_str}: []")
                else:
                    lines.append(f"{prefix}{k_str}:")
                    lines.extend(_dump_lines(val, indent + 2))
            elif isinstance(val, str) and "\n" in val:
                lines.append(f"{prefix}{k_str}: |")
                for sub in val.splitlines():
                    lines.append(f"{prefix}  {sub}" if sub else "")
            else:
                lines.append(f"{prefix}{k_str}: {_format_scalar(val)}")
        return lines
    if isinstance(data, list):
        if not data:
            return [f"{prefix}[]"]
        for item in data:
            if isinstance(item, dict) and item:
                sub_lines = _dump_lines(item, indent + 2)
                first = sub_lines[0][indent + 2 :]
                lines.append(f"{prefix}- {first}")
                lines.extend(sub_lines[1:])
            elif isinstance(item, list):
                lines.append(f"{prefix}-")
                lines.extend(_dump_lines(item, indent + 2))
            elif isinstance(item, str) and "\n" in item:
                lines.append(f"{prefix}- |")
                for sub in item.splitlines():
                    lines.append(f"{prefix}  {sub}" if sub else "")
            else:
                lines.append(f"{prefix}- {_format_scalar(item)}")
        return lines
    return [f"{prefix}{_format_scalar(data)}"]


def dump_yaml(data: Any) -> str:
    """Serialize Python dict/list data into clean YAML."""
    return "\n".join(_dump_lines(data, 0)).rstrip() + "\n"


def parse_frontmatter(markdown_text: str) -> tuple[dict[str, Any], str]:
    """Extract YAML frontmatter from markdown if present."""
    lines = markdown_text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, markdown_text
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, markdown_text
    fm_text = "\n".join(lines[1:end_idx])
    body = "\n".join(lines[end_idx + 1 :])
    parsed = load_yaml(fm_text)
    return (parsed if isinstance(parsed, dict) else {}), body
