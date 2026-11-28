import ast
from pathlib import Path
from z3 import Int, IntVal, If

ROOT = Path(__file__).resolve().parents[2]


def parse_expression(node, variables):
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return IntVal(node.value)

    if isinstance(node, ast.Name):
        return variables[node.id]

    if isinstance(node, ast.BinOp):
        left = parse_expression(node.left, variables)
        right = parse_expression(node.right, variables)

        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.FloorDiv):
            if not isinstance(node.right, ast.Constant):
                raise ValueError("Unsupported divisor")
            if node.right.value <= 0:
                raise ValueError("Divisor must be positive")
            return left / right

    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        left = parse_expression(node.left, variables)
        right = parse_expression(node.comparators[0], variables)

        operator = node.ops[0]

        if isinstance(operator, ast.Gt):
            return left > right
        if isinstance(operator, ast.GtE):
            return left >= right
        if isinstance(operator, ast.Lt):
            return left < right
        if isinstance(operator, ast.LtE):
            return left <= right
        if isinstance(operator, ast.Eq):
            return left == right
        if isinstance(operator, ast.NotEq):
            return left != right

    raise ValueError(f"Unsupported expression: {ast.dump(node)}")


def parse_python(path, balance):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    statements = tree.body

    if len(statements) != 3:
        raise ValueError("Unsupported program structure")

    input_node, condition_node, output_node = statements

    expected_input = ast.parse("balance = int(input())").body[0]
    expected_output = ast.parse("print(interest)").body[0]

    if ast.dump(input_node) != ast.dump(expected_input):
        raise ValueError("Unsupported input statement")

    if ast.dump(output_node) != ast.dump(expected_output):
        raise ValueError("Unsupported output statement")

    if not isinstance(condition_node, ast.If):
        raise ValueError("Expected IF statement")

    variables = {"balance": balance}
    condition = parse_expression(condition_node.test, variables)

    def parse_branch(branch):
        if len(branch) != 1:
            raise ValueError("Unsupported branch structure")

        assignment = branch[0]

        if not isinstance(assignment, ast.Assign):
            raise ValueError("Expected assignment")

        if len(assignment.targets) != 1:
            raise ValueError("Unsupported assignment")

        target = assignment.targets[0]

        if not isinstance(target, ast.Name) or target.id != "interest":
            raise ValueError("Unsupported assignment target")

        return parse_expression(assignment.value, variables)

    true_value = parse_branch(condition_node.body)
    false_value = parse_branch(condition_node.orelse)

    return If(condition, true_value, false_value)


if __name__ == "__main__":
    balance = Int("balance")

    try:
        expression = parse_python(
            ROOT / "shared/fixtures/assurance/interest.py",
            balance
        )

        print("=== Python Symbolic Parser ===")
        print("Source parsing: SUCCESS")
        print("Extracted Z3 expression:")
        print(expression)

    except (ValueError, SyntaxError, KeyError, OSError) as error:
        print("Status: UNVERIFIED")
        print("Reason:", error)
