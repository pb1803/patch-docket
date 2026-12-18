"""Conservative JavaScript/TypeScript syntax-tree code impact adapter.

Tree-sitter parses JS/JSX/TS/TSX without executing repository code. Only
statically resolvable relative ESM imports and plain local/imported calls are
linked. Runtime/dynamic imports, packages, type checking, overload dispatch
and module-alias tsconfig resolution are explicitly out of scope.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import PurePosixPath
import re

from patch_docket.python_graph import Edge, MODULE

EXTENSIONS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")
DECLS = {"function_declaration", "generator_function_declaration",
         "class_declaration", "method_definition"}
FUNCTION_VALUES = {"arrow_function", "function", "function_expression",
                   "generator_function"}
WHITESPACE = re.compile(r"\s+")
IMPORT_RE = re.compile(
    r"""^\s*import\s+(?P<spec>[\s\S]*?)\s+from\s+['"](?P<path>[^'"]+)['"]""",
    re.M,
)
BARE_IMPORT_RE = re.compile(r"""^\s*import\s+['"](?P<path>[^'"]+)['"]""", re.M)


@dataclass(frozen=True)
class JSSymbol:
    name: str
    line: int
    kind: str
    contract: str
    body: str
    required: int = 0
    has_rest: bool = False


@dataclass(frozen=True)
class JSReference:
    owner: str
    expr: str
    line: int
    arguments: int
    spread: bool = False


@dataclass
class JSFile:
    path: str
    symbols: dict[str, JSSymbol] = field(default_factory=dict)
    references: list[JSReference] = field(default_factory=list)
    imports: list[tuple[str, int]] = field(default_factory=list)
    aliases: dict[str, tuple[str, str]] = field(default_factory=dict)
    bound_names: dict[str, set[str]] = field(default_factory=dict)
    root_structure: str = ""
    error: str | None = None


def supported(path: str) -> bool:
    return path.endswith(EXTENSIONS)


def _node_text(node, raw: bytes) -> str:
    return raw[node.start_byte:node.end_byte].decode("utf8", "replace")


def _compact(value: str) -> str:
    return WHITESPACE.sub(" ", value).strip()


def _grammar(path: str):
    from tree_sitter import Language, Parser
    if path.endswith((".ts", ".tsx")):
        import tree_sitter_typescript
        capsule = (tree_sitter_typescript.language_tsx()
                   if path.endswith(".tsx")
                   else tree_sitter_typescript.language_typescript())
    else:
        import tree_sitter_javascript
        capsule = tree_sitter_javascript.language()
    return Parser(Language(capsule))


def _relative_module(importer: str, specifier: str, files: set[str]) -> str | None:
    if not specifier.startswith("."):
        return None
    components = list(PurePosixPath(importer).parent.parts)
    for part in specifier.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if not components:
                return None
            components.pop()
        else:
            components.append(part)
    base = "/".join(components)
    candidate = [base] if base.endswith(EXTENSIONS) else [base + x for x in EXTENSIONS]
    candidate += [base + "/index" + x for x in EXTENSIONS]
    matches = set(candidate).intersection(files)
    return next(iter(matches)) if len(matches) == 1 else None


def _imports(js: JSFile, source: str, tree) -> None:
    """Read import spellings from AST-validated import statements only.

    The regex is limited to *actual* import AST nodes (not arbitrary source
    text, comments, or strings). Alias and namespace patterns are deliberately
    conservative, not a complete module resolver.
    """
    raw = source.encode("utf8")
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if node.type == "import_statement":
            value = _node_text(node, raw)
            match = IMPORT_RE.match(value)
            bare = BARE_IMPORT_RE.match(value)
            specifier = (match or bare).group("path") if match or bare else None
            if specifier:
                js.imports.append((specifier, node.start_point.row + 1))
                if match:
                    bindings = match.group("spec").strip()
                    named = re.search(r"\{([\s\S]*?)\}", bindings)
                    if named:
                        for part in named.group(1).split(","):
                            part = re.sub(r"^\s*type\s+", "", part.strip())
                            if not part:
                                continue
                            names = re.split(r"\s+as\s+", part)
                            if len(names) <= 2 and all(re.fullmatch(r"[\w$]+", n) for n in names):
                                js.aliases[names[-1]] = (specifier, names[0])
                    namespace = re.search(r"\*\s+as\s+([\w$]+)", bindings)
                    if namespace:
                        js.aliases[namespace.group(1)] = (specifier, "*")
                    default = bindings.split(",", 1)[0].strip()
                    if re.fullmatch(r"[\w$]+", default) and default != "type":
                        js.aliases[default] = (specifier, "default")
            continue
        stack.extend(reversed(node.named_children))


def _parameters(node, raw: bytes) -> tuple[str, int, bool]:
    params = node.child_by_field_name("parameters")
    if params is None:
        single = node.child_by_field_name("parameter")
        if single is not None:
            return _compact(_node_text(single, raw)), 1, False
        return "", 0, False
    required, rest = 0, False
    pieces = []
    for child in params.named_children:
        text = _node_text(child, raw).strip()
        if not text:
            continue
        pieces.append(text)
        if child.type in ("rest_pattern", "rest_parameter") or text.startswith("..."):
            rest = True
            continue
        if child.type in ("optional_parameter", "assignment_pattern") or (
            re.search(r"^[\w$]+\s*\?", text) or
            re.search(r"\s*=\s*", text)
        ):
            continue
        required += 1
    return _compact(", ".join(pieces)), required, rest


def parse(path: str, source: str) -> JSFile:
    result = JSFile(path=path)
    try:
        parser = _grammar(path)
    except ImportError as exc:
        result.error = "Tree-sitter JS/TS extras are not installed: " + str(exc)
        return result
    raw = source.encode("utf8")
    tree = parser.parse(raw)
    if tree.root_node.has_error:
        result.error = "JavaScript/TypeScript syntax could not be parsed completely"
        return result
    _imports(result, source, tree)
    structural_nodes = []
    for item in tree.root_node.named_children:
        if item.type in {"comment", "import_statement", "function_declaration",
                         "generator_function_declaration", "class_declaration"}:
            continue
        if item.type == "export_statement" and any(
            child.type in DECLS for child in item.named_children
        ):
            continue
        structural_nodes.append(_compact(_node_text(item, raw)))
    result.root_structure = "|".join(structural_nodes)

    def register(name: str, node, owner: str, kind: str):
        full = owner + "." + name if owner != MODULE else name
        signature, required, rest = _parameters(node, raw)
        body = node.child_by_field_name("body")
        params = node.child_by_field_name("parameters")
        if params is not None:
            names = {_node_text(ch, raw).split(":", 1)[0].split("=", 1)[0]
                     .strip().removeprefix("...").removesuffix("?").strip()
                     for ch in params.named_children}
            result.bound_names.setdefault(full, set()).update(
                n for n in names if re.fullmatch(r"[\w$]+", n)
            )
        result.symbols[full] = JSSymbol(
            name=full, line=node.start_point.row + 1, kind=kind,
            contract=_compact(kind + "(" + signature + ")"),
            body=_compact(_node_text(body or node, raw)),
            required=required, has_rest=rest,
        )
        return full

    def walk(node, owner: str):
        ty = node.type
        if ty in DECLS:
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                name = _node_text(name_node, raw)
                owner = register(name, node, owner,
                                 "class" if ty == "class_declaration" else "function")
        elif ty == "variable_declarator":
            value = node.child_by_field_name("value")
            name = node.child_by_field_name("name")
            if name is not None:
                binding = _node_text(name, raw)
                if value is not None and value.type in FUNCTION_VALUES:
                    owner = register(binding, value, owner, "function")
                elif re.fullmatch(r"[\w$]+", binding):
                    result.bound_names.setdefault(owner, set()).add(binding)
        elif ty == "call_expression":
            callee = node.child_by_field_name("function")
            args = node.child_by_field_name("arguments")
            if callee is not None and args is not None:
                expr = _node_text(callee, raw)
                if re.fullmatch(r"[\w$]+(?:\.[\w$]+)*", expr):
                    params = args.named_children
                    result.references.append(JSReference(
                        owner=owner, expr=expr, line=node.start_point.row + 1,
                        arguments=len(params),
                        spread=any(p.type == "spread_element" for p in params),
                    ))
        for child in node.named_children:
            walk(child, owner)

    walk(tree.root_node, MODULE)
    return result


def compare(before: JSFile | None, after: JSFile | None) -> list[dict]:
    left, right = before.symbols if before else {}, after.symbols if after else {}
    findings = []
    for key in sorted(set(left) | set(right)):
        a, b = left.get(key), right.get(key)
        if a is None:
            kind, description = "added", f"Added JS/TS declaration {key}."
        elif b is None:
            kind, description = "removed", f"Removed JS/TS declaration {key}."
        elif a.contract != b.contract or a.kind != b.kind:
            kind, description = "contract_changed", f"Changed JS/TS signature of {key}."
        elif a.body != b.body:
            kind, description = "implementation_changed", f"Changed JS/TS body of {key}."
        else:
            continue
        findings.append({"kind": kind, "symbol": key,
                         "line": (b or a).line, "description": description})
    if before and after and before.root_structure != after.root_structure:
        findings.append({
            "kind": "module_code_changed", "symbol": MODULE, "line": 1,
            "description": "Changed top-level JS/TS configuration or statements.",
        })
    return findings


def build_graph(files: dict[str, JSFile], snapshot: str) -> list[Edge]:
    existing = set(files)
    edges = set()
    for path, module in files.items():
        if module.error:
            continue
        for specifier, line in module.imports:
            target_file = _relative_module(path, specifier, existing)
            if target_file and target_file != path:
                edges.add(Edge(path + "::" + MODULE, target_file + "::" + MODULE,
                               "module_import", line, snapshot))
        for call in module.references:
            name = call.expr
            target = None
            if name in module.symbols:
                target = path + "::" + name
            elif "." in name and name in module.symbols:
                target = path + "::" + name
            else:
                root, dot, rest = name.partition(".")
                alias = module.aliases.get(root)
                if (alias and root not in module.bound_names.get(call.owner, set())
                        and root not in module.bound_names.get(MODULE, set())):
                    import_spec, imported = alias
                    target_path = _relative_module(path, import_spec, existing)
                    if target_path:
                        symbol = (rest if imported == "*" else
                                  imported + ("." + rest if dot else ""))
                        if symbol in files[target_path].symbols:
                            target = target_path + "::" + symbol
            if target is None:
                continue
            owner = path + "::" + call.owner
            if owner == target:
                continue
            target_path, symbol = target.split("::", 1)
            definition = files[target_path].symbols[symbol]
            issue = None
            if not call.spread and call.arguments < definition.required:
                issue = (f"Missing required argument(s): expected "
                         f"{definition.required} positional, got {call.arguments}")
            edges.add(Edge(owner, target, "calls", call.line, snapshot, issue))
    return sorted(edges, key=lambda e: (e.source, e.target, e.line, e.kind))
