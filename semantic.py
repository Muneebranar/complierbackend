"""
Semantic Analyzer
  - Builds symbol table (variable → type)
  - Checks: no undeclared variable use, no duplicate declarations
"""

from ast_nodes import (
    ProgramNode, DeclNode, AssignNode, PrintNode, IfNode, CompareNode,
    BinOpNode, NumberNode, StringNode, IdentNode, ASTNode,
)


class SemanticError(Exception):
    def __init__(self, message, line):
        super().__init__(message)
        self.line = line


class SymbolTable:
    def __init__(self):
        self._table: dict[str, dict] = {}

    def declare(self, name: str, var_type: str, line: int):
        if name in self._table:
            raise SemanticError(f"Variable '{name}' already declared", line)
        self._table[name] = {"type": var_type, "declared_at": line}

    def assign(self, name: str, line: int):
        if name not in self._table:
            raise SemanticError(f"Variable '{name}' used before declaration", line)

    def lookup(self, name: str, line: int) -> dict:
        if name not in self._table:
            raise SemanticError(f"Undeclared variable '{name}'", line)
        return self._table[name]

    def to_list(self) -> list:
        return [
            {"name": k, "type": v["type"], "declared_at": v["declared_at"]}
            for k, v in self._table.items()
        ]


class SemanticAnalyzer:
    def __init__(self):
        self.symbol_table = SymbolTable()
        self.errors: list[dict] = []

    def analyze(self, program: ProgramNode):
        for stmt in program.statements:
            self._visit(stmt)
        return self.symbol_table, self.errors

    def _visit(self, node: ASTNode):
        method = f"_visit_{type(node).__name__}"
        visitor = getattr(self, method, self._visit_default)
        return visitor(node)

    def _visit_default(self, node):
        raise NotImplementedError(f"No visitor for {type(node).__name__}")

    def _visit_DeclNode(self, node: DeclNode):
        try:
            expr_type = self._visit(node.expr)
            self.symbol_table.declare(node.name, expr_type, node.line)
        except SemanticError as e:
            self.errors.append({"message": str(e), "line": e.line})

    def _visit_AssignNode(self, node: AssignNode):
        try:
            self.symbol_table.assign(node.name, node.line)
            self._visit(node.expr)
        except SemanticError as e:
            self.errors.append({"message": str(e), "line": e.line})

    def _visit_PrintNode(self, node: PrintNode):
        for arg in node.args:
            try:
                self._visit(arg)
            except SemanticError as e:
                self.errors.append({"message": str(e), "line": e.line})

    def _visit_IfNode(self, node: IfNode):
        # Check condition
        try:
            self._visit(node.condition)
        except SemanticError as e:
            self.errors.append({"message": str(e), "line": e.line})

        # Check both branches — variables declared inside if/else are visible
        # globally (no block scoping in this language)
        for stmt in node.then_body:
            self._visit(stmt)
        for stmt in node.else_body:
            self._visit(stmt)

    def _visit_CompareNode(self, node: CompareNode):
        left_type  = self._visit(node.left)
        right_type = self._visit(node.right)
        return "bool"

    def _visit_BinOpNode(self, node: BinOpNode) -> str:
        left_type  = self._visit(node.left)
        right_type = self._visit(node.right)
        if left_type == "str" or right_type == "str":
            return "str"
        if left_type == "float" or right_type == "float":
            return "float"
        return "int"

    def _visit_NumberNode(self, node: NumberNode) -> str:
        return "float" if "." in str(node.value) else "int"

    def _visit_StringNode(self, node: StringNode) -> str:
        return "str"

    def _visit_IdentNode(self, node: IdentNode) -> str:
        entry = self.symbol_table.lookup(node.name, node.line)
        return entry["type"]