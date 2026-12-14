"""Turn a formula written by a model into a Z3 formula."""

import ast
import re

import z3

FUNCTIONS = {"And": z3.And, "Or": z3.Or, "Not": z3.Not, "Implies": z3.Implies}
SAFE_NODES = (ast.Expression, ast.Call, ast.Name, ast.Load, ast.Constant, ast.Compare,
              ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
              ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not)


class BadFormula(ValueError):
    pass


class UseZ3Words(ast.NodeTransformer):
    """Python's `and`, `or`, `not` do not work on Z3 values, so swap them."""

    def visit_BoolOp(self, node):
        self.generic_visit(node)
        name = "And" if isinstance(node.op, ast.And) else "Or"
        return ast.Call(ast.Name(name, ast.Load()), node.values, [])

    def visit_UnaryOp(self, node):
        self.generic_visit(node)
        return ast.Call(ast.Name("Not", ast.Load()), [node.operand], [])


SPELLINGS = {"∧": " and ", "∨": " or ", "¬": " not ", "→": " -> ", "↔": " <=> ",
             "<==>": " <=> ", " AND ": " and ", " OR ": " or ", "NOT ": "not "}


def tidy(text):
    """Fix common slips in how models write formulas."""
    for written, python in SPELLINGS.items():
        text = text.replace(written, python)
    text = " ".join(text.split())
    text = re.sub(r"(^|[(,]\s*)(and|or)\(", lambda m: m[1] + m[2].title() + "(", text)
    text = re.sub(r"(?<=[\w')])\s+(And|Or)\s+", lambda m: f" {m[1].lower()} ", text)
    text = re.sub(r"^(.*[\w')])\s+(?:Implies|implies|->|=>)\s+(.*)$", r"Implies(\1, \2)", text)
    # Brackets matter: without them `allowed == a or b` means (allowed == a) or b.
    return re.sub(r"^allowed\s*(<=>|:=|==|=)\s*(.+)$", r"allowed == (\2)", text)


def make_variables(domain):
    kinds = {bool: z3.Bool, int: z3.Int, str: z3.String}
    names = {name: kinds[type(var.values[0])](name) for name, var in domain.variables.items()}
    names["allowed"] = z3.Bool("allowed")
    return names


def parse(text, domain):
    values = [v for var in domain.variables.values() for v in var.values if isinstance(v, str)]
    # Models often write  cabin == business  without quotes.
    names = {**FUNCTIONS, **make_variables(domain), **{v: z3.StringVal(v) for v in values}}
    names.update(true=z3.BoolVal(True), false=z3.BoolVal(False))
    try:
        tree = ast.parse(tidy(text), mode="eval")
        for node in ast.walk(tree):
            if not isinstance(node, SAFE_NODES):
                raise BadFormula(f"only And, Or, Not, Implies and comparisons work: {text!r}")
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if node.value not in values:
                    raise BadFormula(f"unknown value: {node.value!r}")
        # eval is safe here only because of the check above.
        tree = ast.fix_missing_locations(UseZ3Words().visit(tree))
        formula = eval(compile(tree, "formula", "eval"), {"__builtins__": {}}, names)
    except (SyntaxError, NameError, TypeError, AttributeError, z3.Z3Exception) as error:
        raise BadFormula(f"cannot read {text!r}: {error}") from error
    if not z3.is_bool(formula):
        raise BadFormula(f"not a true/false formula: {text!r}")
    return formula
