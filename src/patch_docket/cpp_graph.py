"""Bounded C++ syntax-level change impact adapter.

Resolves only plain named free functions and quoted local #include headers.
Intentionally does NOT resolve macros, templates, overload sets, namespaces,
virtual methods, ADL or link-time symbols. This is conservative triage,
not a compiler or runtime defect oracle.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import PurePosixPath
import re

from patch_docket.python_graph import Edge, MODULE

EXTENSIONS = (".cpp", ".cc", ".cxx", ".hpp", ".hh", ".hxx", ".h")
IDENT = re.compile(r"^[A-Za-z_]\w*$")
INCLUDE = re.compile(r'^\s*#\s*include\s*"([^"\n]+)"')
WS = re.compile(r"\s+")


@dataclass(frozen=True)
class Function:
    name: str
    contract: str
    body: str
    line: int
    required: int


@dataclass(frozen=True)
class Call:
    owner: str
    name: str
    line: int
    provided: int


@dataclass
class CPPFile:
    path: str
    symbols: dict[str, Function] = field(default_factory=dict)
    calls: list[Call] = field(default_factory=list)
    includes: list[tuple[str, int]] = field(default_factory=list)
    root_structure: str = ""
    duplicate_names: set[str] = field(default_factory=set)
    error: str | None = None


def supported(path: str) -> bool:
    return path.endswith(EXTENSIONS)


def _text(node, raw: bytes) -> str:
    return raw[node.start_byte:node.end_byte].decode("utf8", "replace")


def _function_declarator(node):
    if node is None:
        return None
    if node.type == "function_declarator":
        return node
    for ch in node.named_children:
        found = _function_declarator(ch)
        if found is not None:
            return found
    return None


def _function_name(declarator, raw: bytes) -> str | None:
    name = declarator.child_by_field_name("declarator")
    if name is None:
        return None
    text = _text(name, raw).strip()
    return text if IDENT.fullmatch(text) else None


def _parameter_info(declarator, raw: bytes) -> tuple[str, int]:
    params = declarator.child_by_field_name("parameters")
    if params is None:
        return "", 0
    count = 0
    texts = []
    for item in params.named_children:
        value = _text(item, raw).strip()
        if not value or value == "void":
            continue
        texts.append(value)
        if not (item.type == "optional_parameter_declaration" or "=" in value):
            count += 1
    return WS.sub(" ", ",".join(texts)).strip(), count


def parse(path: str, code: str) -> CPPFile:
    out = CPPFile(path)
    try:
        from tree_sitter import Language, Parser
        import tree_sitter_cpp
        parser = Parser(Language(tree_sitter_cpp.language()))
    except ImportError as exc:
        out.error = "C++ Tree-sitter extra is missing: " + str(exc)
        return out
    raw = code.encode("utf8")
    tree = parser.parse(raw)
    if tree.root_node.has_error:
        out.error = "C++ syntax could not be parsed fully; macros or dialect may be unsupported"
        return out

    def visit(node, owner: str):
        typ = node.type
        if typ == "preproc_include":
            match = INCLUDE.match(_text(node, raw))
            if match:
                out.includes.append((match.group(1), node.start_point.row + 1))
            return
        if typ in ("function_definition", "declaration"):
            dec = _function_declarator(node.child_by_field_name("declarator") or node)
            if dec is not None:
                name = _function_name(dec, raw)
                if name:
                    signature, required = _parameter_info(dec, raw)
                    body = node.child_by_field_name("body")
                    sym = Function(name, signature,
                                   WS.sub(" ", _text(body, raw)).strip() if body else "",
                                   node.start_point.row + 1, required)
                    old = out.symbols.get(name)
                    if old is not None and old.contract != signature:
                        # Multiple C++ overloads cannot safely resolve by name.
                        out.duplicate_names.add(name)
                    elif old is None or body is not None:
                        out.symbols[name] = sym
                    if body is not None:
                        for child in body.named_children:
                            visit(child, name)
                    return
        if typ == "call_expression":
            fn = node.child_by_field_name("function")
            args = node.child_by_field_name("arguments")
            if fn is not None and args is not None:
                name = _text(fn, raw)
                if IDENT.fullmatch(name):
                    out.calls.append(Call(owner, name, node.start_point.row + 1,
                                          len(args.named_children)))
        for ch in node.named_children:
            visit(ch, owner)

    for node in tree.root_node.named_children:
        visit(node, MODULE)
    return out


def compare(a: CPPFile | None, b: CPPFile | None) -> list[dict]:
    before, after = a.symbols if a else {}, b.symbols if b else {}
    result = []
    for name in sorted(set(before) | set(after)):
        old, new = before.get(name), after.get(name)
        if old is None:
            kind, desc = "added", f"Added C++ free function {name}."
        elif new is None:
            kind, desc = "removed", f"Removed C++ free function {name}."
        elif old.contract != new.contract:
            kind, desc = "contract_changed", f"Changed C++ free function parameters of {name}."
        elif old.body != new.body:
            kind, desc = "implementation_changed", f"Changed C++ free function {name} body."
        else:
            continue
        result.append({"kind": kind, "symbol": name,
                       "line": (new or old).line, "description": desc})
    return result


def _header_for(importer: str, spec: str, files: set[str]) -> str | None:
    if spec.startswith("/") or ":" in spec:
        return None
    parts = list(PurePosixPath(importer).parent.parts)
    for part in spec.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if not parts:
                return None
            parts.pop()
        else:
            parts.append(part)
    candidate = "/".join(parts)
    if candidate in files:
        return candidate
    # Do not search arbitrary repository files, because that could make a
    # common header basename resolve to the wrong project or overload.
    return None


def build_graph(modules: dict[str, CPPFile], snapshot: str) -> list[Edge]:
    files = set(modules)
    edges = set()
    for path, mod in modules.items():
        if mod.error:
            continue
        included = set()
        for header, line in mod.includes:
            target = _header_for(path, header, files)
            if target and target != path:
                included.add(target)
                edges.add(Edge(path + "::" + MODULE, target + "::" + MODULE,
                               "module_import", line, snapshot))
        for ref in mod.calls:
            # If two included headers expose the same name, we abstain.
            candidates = set()
            if ref.name in mod.symbols and ref.name not in mod.duplicate_names:
                candidates.add(path)
            for header in included:
                source = modules[header]
                if (ref.name in source.symbols
                        and ref.name not in source.duplicate_names
                        and not source.error):
                    candidates.add(header)
            if len(candidates) != 1:
                continue
            target_path = next(iter(candidates))
            target = target_path + "::" + ref.name
            owner = path + "::" + ref.owner
            if target == owner:
                continue
            fn = modules[target_path].symbols[ref.name]
            issue = None
            if ref.provided < fn.required:
                issue = (f"Missing required argument(s): expected "
                         f"{fn.required} positional, got {ref.provided}")
            edges.add(Edge(owner, target, "calls", ref.line, snapshot, issue))
    return sorted(edges, key=lambda e: (e.source, e.target, e.kind, e.line))
