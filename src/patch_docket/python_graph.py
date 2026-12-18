"""Python AST symbol graph; edges point from a consumer to its dependency.

A static reference is syntactic evidence only: it does not prove that the
target is invoked at runtime, nor that a code change breaks that caller.
"""
from __future__ import annotations

import ast
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import PurePosixPath


MODULE = "<module>"


@dataclass(frozen=True)
class Symbol:
    name: str
    kind: str
    line: int
    contract: str
    body: str
    positional: tuple[str, ...] = ()
    required: tuple[str, ...] = ()
    positional_only: tuple[str, ...] = ()
    keyword_only: tuple[str, ...] = ()
    keyword_required: tuple[str, ...] = ()
    varargs: bool = False
    kwargs: bool = False
    decorated: bool = False


@dataclass(frozen=True)
class Reference:
    owner: str
    expr: str
    line: int
    kind: str
    provided_positional: int = 0
    provided_keywords: tuple[str, ...] = ()
    unpacked: bool = False


@dataclass
class PythonFile:
    path: str
    module: str
    is_package: bool
    symbols: dict[str, Symbol] = field(default_factory=dict)
    scopes: dict[str, dict[str, str]] = field(default_factory=dict)
    references: list[Reference] = field(default_factory=list)
    imports: set[str] = field(default_factory=set)
    import_sites: list[tuple[str, int]] = field(default_factory=list)
    bound_names: dict[str, set[str]] = field(default_factory=dict)
    root_structure: str = ""
    error: str | None = None


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    kind: str
    line: int
    snapshot: str
    call_issue: str | None = None

    def as_dict(self) -> dict:
        return {
            "source": self.source, "target": self.target, "kind": self.kind,
            "line": self.line, "snapshot": self.snapshot,
            "call_issue": self.call_issue
        }


def module_names(path: str) -> list[str]:
    """Expose both canonical src-layout and literal relative-path names."""
    parts = list(PurePosixPath(path).parts)
    if not parts or not parts[-1].endswith(".py"):
        return []
    if parts[-1] == "__init__.py":
        parts = parts[:-1]
    else:
        parts[-1] = parts[-1][:-3]
    candidates = [".".join(parts)]
    if parts and parts[0] in {"src", "lib"} and len(parts) > 1:
        candidates.append(".".join(parts[1:]))
    return list(dict.fromkeys(name for name in candidates if name))


def dotted(path: str) -> str:
    names = module_names(path)
    return names[-1] if names else ""


def dump(node: ast.AST) -> str:
    return ast.dump(node, include_attributes=False)


def _chain(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        left = _chain(node.value)
        return f"{left}.{node.attr}" if left else None
    return None


def _relative(base: str, is_package: bool, node: ast.ImportFrom) -> str:
    if node.level == 0:
        return node.module or ""
    package = base.split(".") if is_package else base.split(".")[:-1]
    if node.level > len(package) + 1:
        return ""  # Invalid or unresolved upward relative import.
    kept = package[:len(package) - node.level + 1]
    if node.module:
        kept.append(node.module)
    return ".".join(kept)


def _contract(node: ast.AST) -> str:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        args = dump(node.args)
        returns = dump(node.returns) if node.returns else ""
        decorators = "|".join(dump(v) for v in node.decorator_list)
        return f"args={args}|returns={returns}|decorators={decorators}|kind={type(node).__name__}"
    if isinstance(node, ast.ClassDef):
        return ("bases=" + "|".join(dump(v) for v in node.bases) +
                "|keywords=" + "|".join(dump(v) for v in node.keywords) +
                "|decorators=" + "|".join(dump(v) for v in node.decorator_list))
    return type(node).__name__


def parse(path: str, source: str) -> PythonFile:
    result = PythonFile(path=path, module=dotted(path), is_package=path.endswith("__init__.py"))
    try:
        tree = ast.parse(source, filename=path)
    except (SyntaxError, ValueError, TypeError) as exc:
        result.error = f"{type(exc).__name__}: {exc}"
        return result

    # Exclude declarations/imports from module-level AST comparison. Formatting
    # and comments do not change an AST, and function-body changes are reported
    # on their own symbols.
    root = [stmt for stmt in tree.body if not isinstance(
        stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom)
    )]
    result.root_structure = dump(ast.Module(body=root, type_ignores=[]))

    class Visitor(ast.NodeVisitor):
        def __init__(self):
            self.context: list[str] = []

        @property
        def owner(self) -> str:
            return ".".join(self.context) if self.context else MODULE

        def register(self, node: ast.AST, kind: str):
            name = self.owner + "." + node.name if self.context else node.name
            if isinstance(node, ast.ClassDef):
                body = [part for part in node.body if not isinstance(
                    part, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
                )]
            else:
                # Nested function declarations are independently compared.
                body = [part for part in node.body if not isinstance(
                    part, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
                )]
            signature = {}
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                args = node.args
                pos = [*args.posonlyargs, *args.args]
                required = pos[:len(pos) - len(args.defaults)]
                signature = {
                    "positional": tuple(p.arg for p in pos),
                    "required": tuple(p.arg for p in required),
                    "positional_only": tuple(p.arg for p in args.posonlyargs),
                    "keyword_only": tuple(p.arg for p in args.kwonlyargs),
                    "keyword_required": tuple(
                        p.arg for p, d in zip(args.kwonlyargs, args.kw_defaults)
                        if d is None
                    ),
                    "varargs": args.vararg is not None,
                    "kwargs": args.kwarg is not None,
                    "decorated": bool(node.decorator_list),
                }
            result.symbols[name] = Symbol(
                name, kind, node.lineno, _contract(node),
                dump(ast.Module(body=body, type_ignores=[])), **signature
            )
            result.scopes.setdefault(name, {})
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                positional = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
                if node.args.vararg:
                    positional.append(node.args.vararg)
                if node.args.kwarg:
                    positional.append(node.args.kwarg)
                result.bound_names.setdefault(name, set()).update(arg.arg for arg in positional)
            self.context.append(node.name)
            for statement in node.body:
                self.visit(statement)
            self.context.pop()

        def visit_ClassDef(self, node: ast.ClassDef):
            self.register(node, "class")

        def visit_FunctionDef(self, node: ast.FunctionDef):
            self.register(node, "function")

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
            self.register(node, "async_function")

        def visit_Import(self, node: ast.Import):
            for item in node.names:
                result.imports.add(item.name)
                result.import_sites.append((item.name, node.lineno))
                bound = item.asname or item.name.split(".")[0]
                target = item.name if item.asname else item.name.split(".")[0]
                result.scopes.setdefault(self.owner, {})[bound] = target

        def visit_ImportFrom(self, node: ast.ImportFrom):
            base = _relative(result.module, result.is_package, node)
            if base:
                result.imports.add(base)
                result.import_sites.append((base, node.lineno))
            for item in node.names:
                if item.name == "*":
                    # Cannot reliably bind wildcard imports.
                    continue
                target = ".".join(filter(None, (base, item.name)))
                result.imports.add(target)
                result.import_sites.append((target, node.lineno))
                result.scopes.setdefault(self.owner, {})[item.asname or item.name] = target

        def visit_Name(self, node: ast.Name):
            if isinstance(node.ctx, (ast.Store, ast.Del)):
                # An assignment or deletion makes import alias resolution
                # uncertain; avoid presenting a lexical shadow as a proven
                # reference to the imported declaration.
                result.bound_names.setdefault(self.owner, set()).add(node.id)

        def visit_Call(self, node: ast.Call):
            expr = _chain(node.func)
            if expr:
                result.references.append(Reference(
                    self.owner, expr, node.lineno, "calls",
                    provided_positional=len(node.args),
                    provided_keywords=tuple(kw.arg for kw in node.keywords if kw.arg),
                    unpacked=(any(isinstance(arg, ast.Starred) for arg in node.args)
                              or any(kw.arg is None for kw in node.keywords)),
                ))
            self.generic_visit(node)

    Visitor().visit(tree)
    return result


def compare(before: PythonFile | None, after: PythonFile | None) -> list[dict]:
    if before and before.error or after and after.error:
        return []
    left = before.symbols if before else {}
    right = after.symbols if after else {}
    differences = []
    for name in sorted(set(left) | set(right)):
        a, b = left.get(name), right.get(name)
        if a is None:
            change = "added"
            desc = f"Added {b.kind} {name}."
        elif b is None:
            change = "removed"
            desc = f"Removed {a.kind} {name}; existing callers may need updating."
        elif a.contract != b.contract or a.kind != b.kind:
            change = "contract_changed"
            desc = f"Changed the declaration or call contract of {name}."
        elif a.body != b.body:
            change = "implementation_changed"
            desc = f"Changed the implementation of {name}."
        else:
            continue
        differences.append({"kind": change, "symbol": name,
                            "line": (b or a).line, "description": desc})
    if before and after and before.root_structure != after.root_structure:
        differences.append({"kind": "module_code_changed", "symbol": MODULE,
                            "line": 1, "description": "Changed module-level executable statements."})
    if before and after and before.imports != after.imports:
        differences.append({"kind": "imports_changed", "symbol": MODULE,
                            "line": 1, "description": "Changed imported modules or imported names."})
    return differences


def call_argument_issue(symbol: Symbol, ref: Reference, bound_method: bool = False) -> str | None:
    """Conservative AST argument count/binding check, no runtime execution.

    If a decorator or argument unpacking exists, Python may rewrite binding;
    in that case we deliberately return no diagnostic.
    """
    if symbol.kind not in ("function", "async_function") or symbol.decorated or ref.unpacked:
        return None
    positional = list(symbol.positional)
    required = list(symbol.required)
    posonly = set(symbol.positional_only)
    if bound_method and positional and positional[0] in ("self", "cls"):
        bound_name = positional.pop(0)
        if bound_name in required:
            required.remove(bound_name)
        posonly.discard(bound_name)
    kw = list(ref.provided_keywords)
    if len(set(kw)) != len(kw):
        return "Same keyword supplied more than once"
    if not symbol.varargs and ref.provided_positional > len(positional):
        return f"Too many positional arguments: {ref.provided_positional}, maximum {len(positional)}"
    occupied = set(positional[:ref.provided_positional])
    duplicate = occupied.intersection(kw)
    if duplicate:
        return "Argument passed twice: " + ", ".join(sorted(duplicate))
    allowed = set(positional) | set(symbol.keyword_only)
    invalid = set(kw) - allowed
    if invalid and not symbol.kwargs:
        return "Unrecognized keyword argument(s): " + ", ".join(sorted(invalid))
    invalid_posonly = set(kw).intersection(posonly)
    if invalid_posonly and not symbol.kwargs:
        return "Positional-only argument passed by name: " + ", ".join(sorted(invalid_posonly))
    missing = [name for name in [*required, *symbol.keyword_required]
               if name not in occupied and name not in kw]
    if missing:
        return "Missing required argument(s): " + ", ".join(missing)
    return None


def build_graph(modules: dict[str, PythonFile], snapshot: str) -> list[Edge]:
    """Resolve aliases, local calls and imports using in-repository AST nodes."""
    candidates: dict[str, set[str]] = defaultdict(set)
    for path in modules:
        for mod in module_names(path):
            candidates[mod].add(path)
    # An ambiguous dotted import is intentionally not resolved to a project file.
    lookup = {name: next(iter(paths)) for name, paths in candidates.items() if len(paths) == 1}

    def resolve(qualified: str, seen: set[str] | None = None) -> str | None:
        """Resolve local symbols and explicitly re-exported imported names.

        Chase an import alias only when it is directly recorded in a local
        module scope. Cycles and ambiguous modules remain unresolved.
        """
        seen = seen if seen is not None else set()
        if qualified in seen:
            return None
        seen.add(qualified)
        pieces = qualified.split(".")
        # Inspect dotted-name prefixes rather than all modules in the repo.
        # The previous approach was O(files * calls) in larger projects.
        for end in range(len(pieces), 0, -1):
            prefix = ".".join(pieces[:end])
            module_path = lookup.get(prefix)
            if module_path is None:
                continue
            if end == len(pieces):
                return module_path + "::" + MODULE
            rest = ".".join(pieces[end:])
            module = modules[module_path]
            if rest in module.symbols:
                return module_path + "::" + rest
            if "." not in rest:
                alias = module.scopes.get(MODULE, {}).get(rest)
                if alias and alias != qualified:
                    resolved = resolve(alias, seen)
                    if resolved:
                        return resolved
        return None

    edges: set[Edge] = set()
    for path, source in modules.items():
        if source.error:
            continue
        module_node = path + "::" + MODULE
        for imported, import_line in source.import_sites:
            target = resolve(imported)
            if target and target != module_node:
                target_file = target.split("::")[0]
                # Import relationship does not confirm a call or downstream failure.
                edges.add(Edge(module_node, target_file + "::" + MODULE,
                               "module_import", import_line, snapshot))
        for ref in source.references:
            owner = path + "::" + ref.owner
            expr = ref.expr
            first, dot, suffix = expr.partition(".")
            aliases = {}
            # Local function scopes can import their own symbols; outer imports
            # are inherited as long as nothing closer changes the name.
            aliases.update(source.scopes.get(MODULE, {}))
            fragments = ref.owner.split(".") if ref.owner != MODULE else []
            for n in range(1, len(fragments) + 1):
                aliases.update(source.scopes.get(".".join(fragments[:n]), {}))
            target = None
            shadowed = any(first in source.bound_names.get(
                ".".join(fragments[:n]), set()
            ) for n in range(1, len(fragments) + 1))
            if first in aliases and not shadowed:
                target = resolve(aliases[first] + (("." + suffix) if dot else ""))
            elif first in ("self", "cls") and dot and "." in ref.owner:
                parent_class = ref.owner.rpartition(".")[0]
                if suffix in (name.rsplit(".", 1)[-1] for name in source.symbols):
                    method = parent_class + "." + suffix
                    if method in source.symbols:
                        target = path + "::" + method
            elif not shadowed:
                # Search from the immediate lexical scope outward, including
                # nested functions. Do not mistake a shadowing parameter or
                # assignment for a reference to a local declaration.
                levels = ref.owner.split(".") if ref.owner != MODULE else []
                for depth in range(len(levels), 0, -1):
                    candidate = ".".join(levels[:depth]) + "." + expr
                    if candidate in source.symbols:
                        target = path + "::" + candidate
                        break
                if target is None and expr in source.symbols:
                    target = path + "::" + expr
            if target and target != owner:
                issue = None
                target_path, target_symbol = target.split("::", 1)
                definition = modules.get(target_path)
                if definition and target_symbol in definition.symbols:
                    issue = call_argument_issue(
                        definition.symbols[target_symbol], ref,
                        bound_method=(first in ("self", "cls") and bool(dot)),
                    )
                edges.add(Edge(owner, target, ref.kind, ref.line, snapshot, issue))
    return sorted(edges, key=lambda e: (e.source, e.target, e.kind, e.line))
