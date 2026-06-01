from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from lexer import tokenize, LexerError
from parser import Parser, ParseError
from semantic import SemanticAnalyzer
from tac import TACGenerator

app = FastAPI(title="Mini Compiler API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class CompileRequest(BaseModel):
    source: str


STRING_PREFIX = "__str__"

COMPARE_OPS = {
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
    "<":  lambda a, b: a <  b,
    "<=": lambda a, b: a <= b,
    ">":  lambda a, b: a >  b,
    ">=": lambda a, b: a >= b,
}


def execute_tac(instructions: list) -> list:
    """
    Phase 5: Execute TAC instructions.

    Extra ops vs previous version:
      compare   → result = (arg1 op arg2)  truthy int 1/0
      if_false  → jump to label if arg1 == 0
      goto      → unconditional jump to label
      label     → no-op, marks a jump target
    """
    # Build label → instruction-index map first
    label_map: dict[str, int] = {}
    for i, instr in enumerate(instructions):
        if instr["op"] == "label":
            label_map[instr["result"]] = i

    env: dict = {}
    output: list = []
    pc = 0  # program counter

    def resolve(name: str):
        if name is None:
            return None
        if isinstance(name, str) and name.startswith(STRING_PREFIX):
            return name[len(STRING_PREFIX):]
        try:
            return int(name)
        except (ValueError, TypeError):
            pass
        try:
            return float(name)
        except (ValueError, TypeError):
            pass
        if name in env:
            return env[name]
        raise RuntimeError(f"Undefined variable '{name}'")

    def fmt(val):
        if isinstance(val, float) and val == int(val):
            return str(int(val))
        return str(val)

    while pc < len(instructions):
        instr  = instructions[pc]
        result = instr["result"]
        op     = instr["op"]
        arg1   = instr["arg1"]
        arg2   = instr["arg2"]
        pc    += 1

        try:
            if op == "label":
                pass  # no-op

            elif op == "goto":
                if result not in label_map:
                    raise RuntimeError(f"Unknown label '{result}'")
                pc = label_map[result] + 1

            elif op == "if_false":
                val = resolve(arg1)
                if not val:
                    if result not in label_map:
                        raise RuntimeError(f"Unknown label '{result}'")
                    pc = label_map[result] + 1

            elif op == "compare":
                # arg2 encodes  "operator:right_operand"
                cmp_op, right_name = arg2.split(":", 1)
                left_val  = resolve(arg1)
                right_val = resolve(right_name)
                fn = COMPARE_OPS.get(cmp_op)
                if fn is None:
                    raise RuntimeError(f"Unknown compare op '{cmp_op}'")
                env[result] = 1 if fn(left_val, right_val) else 0

            elif op == "print":
                val = resolve(arg1)
                output.append({
                    "type":  "print",
                    "value": fmt(val),
                    "line":  pc,
                })

            elif op is None:
                env[result] = resolve(arg1)

            elif op == "+":
                left  = resolve(arg1)
                right = resolve(arg2)
                env[result] = (str(left) + str(right)
                               if isinstance(left, str) or isinstance(right, str)
                               else left + right)

            elif op == "-":
                env[result] = resolve(arg1) - resolve(arg2)

            elif op == "*":
                env[result] = resolve(arg1) * resolve(arg2)

            elif op == "/":
                divisor = resolve(arg2)
                if divisor == 0:
                    raise RuntimeError("Division by zero")
                env[result] = resolve(arg1) / divisor

            else:
                raise RuntimeError(f"Unknown TAC op '{op}'")

        except RuntimeError as e:
            output.append({"type": "error", "value": f"Runtime error: {e}", "line": pc})
            break

    return output


@app.post("/compile")
def compile_source(req: CompileRequest):
    result = {
        "success": False,
        "tokens": [],
        "ast": None,
        "symbol_table": [],
        "semantic_errors": [],
        "tac": [],
        "output": [],
        "error": None,
    }

    # Phase 1: Lexer
    try:
        tokens = tokenize(req.source)
        result["tokens"] = [
            {"type": t.type, "value": t.value, "line": t.line, "col": t.col}
            for t in tokens if t.type != "EOF"
        ]
    except LexerError as e:
        result["error"] = {"phase": "Lexer", "message": str(e), "line": e.line, "col": e.col}
        return result

    # Phase 2: Parser
    try:
        parser = Parser(tokens)
        ast = parser.parse()
        result["ast"] = ast.to_dict()
    except ParseError as e:
        result["error"] = {"phase": "Parser", "message": str(e), "line": e.line, "col": e.col}
        return result

    # Phase 3: Semantic
    analyzer = SemanticAnalyzer()
    symbol_table, semantic_errors = analyzer.analyze(ast)
    result["symbol_table"] = symbol_table.to_list()
    result["semantic_errors"] = semantic_errors

    # Phase 4: TAC
    if not semantic_errors:
        gen = TACGenerator()
        instructions = gen.generate(ast)
        tac_dicts = [i.to_dict() for i in instructions]
        result["tac"] = tac_dicts
        result["success"] = True

        # Phase 5: Execute
        result["output"] = execute_tac(tac_dicts)
    else:
        result["success"] = False

    return result


@app.get("/")
def root():
    return {"message": "Mini Compiler API is running"}