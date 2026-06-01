"""
Recursive Descent Parser
Grammar:
    program    → statement* EOF
    statement  → decl | assign | print_stmt | if_stmt
    decl       → 'let' IDENT '=' expr ';'
    assign     → IDENT '=' expr ';'
    print_stmt → 'print' expr ';'
               | 'print' '(' arg_list ')' ';'
    if_stmt    → 'if' '(' condition ')' '{' statement* '}'
                 ( 'else' '{' statement* '}' )?
    condition  → expr COMPARE expr
    arg_list   → expr (',' expr)*
    expr       → term (( '+' | '-' ) term)*
    term       → factor (( '*' | '/' ) factor)*
    factor     → NUMBER | STRING | IDENT | '(' expr ')'
"""

from lexer import (
    Token,
    TT_KEYWORD, TT_IDENT, TT_NUMBER, TT_STRING,
    TT_OP, TT_COMPARE, TT_ASSIGN, TT_SEMI,
    TT_LPAREN, TT_RPAREN, TT_LBRACE, TT_RBRACE,
    TT_COMMA, TT_EOF,
)
from ast_nodes import (
    ProgramNode, DeclNode, AssignNode, PrintNode, IfNode, CompareNode,
    BinOpNode, NumberNode, StringNode, IdentNode,
)


class ParseError(Exception):
    def __init__(self, message, line, col):
        super().__init__(message)
        self.line = line
        self.col = col


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0

    @property
    def current(self) -> Token:
        return self.tokens[self.pos]

    def peek(self, offset=1) -> Token:
        idx = self.pos + offset
        return self.tokens[idx] if idx < len(self.tokens) else self.tokens[-1]

    def advance(self) -> Token:
        tok = self.current
        self.pos += 1
        return tok

    def expect(self, ttype: str, value: str = None) -> Token:
        tok = self.current
        if tok.type != ttype:
            raise ParseError(
                f"Expected {ttype!r} but got {tok.type!r} ({tok.value!r})",
                tok.line, tok.col,
            )
        if value is not None and tok.value != value:
            raise ParseError(
                f"Expected {value!r} but got {tok.value!r}",
                tok.line, tok.col,
            )
        return self.advance()

    # ── grammar rules ────────────────────────────────────────────────────────

    def parse(self) -> ProgramNode:
        program = ProgramNode()
        while self.current.type != TT_EOF:
            program.statements.append(self.statement())
        return program

    def statement(self):
        tok = self.current

        if tok.type == TT_KEYWORD and tok.value == "let":
            return self.decl()

        if tok.type == TT_KEYWORD and tok.value == "print":
            return self.print_stmt()

        if tok.type == TT_KEYWORD and tok.value == "if":
            return self.if_stmt()

        if tok.type == TT_IDENT and self.peek().type == TT_ASSIGN:
            return self.assign()

        raise ParseError(
            f"Unexpected token {tok.value!r} — expected 'let', 'print', 'if', or assignment",
            tok.line, tok.col,
        )

    def decl(self) -> DeclNode:
        line = self.current.line
        self.expect(TT_KEYWORD, "let")
        name_tok = self.expect(TT_IDENT)
        self.expect(TT_ASSIGN)
        expr = self.expr()
        self.expect(TT_SEMI)
        return DeclNode(name=name_tok.value, expr=expr, line=line)

    def assign(self) -> AssignNode:
        line = self.current.line
        name_tok = self.expect(TT_IDENT)
        self.expect(TT_ASSIGN)
        expr = self.expr()
        self.expect(TT_SEMI)
        return AssignNode(name=name_tok.value, expr=expr, line=line)

    def print_stmt(self) -> PrintNode:
        line = self.current.line
        self.expect(TT_KEYWORD, "print")

        if self.current.type == TT_LPAREN:
            self.advance()
            args = self._arg_list()
            self.expect(TT_RPAREN)
            self.expect(TT_SEMI)
            return PrintNode(args=args, line=line)

        expr = self.expr()
        self.expect(TT_SEMI)
        return PrintNode(args=[expr], line=line)

    def if_stmt(self) -> IfNode:
        line = self.current.line
        self.expect(TT_KEYWORD, "if")
        self.expect(TT_LPAREN)
        condition = self.condition()
        self.expect(TT_RPAREN)

        # then branch
        self.expect(TT_LBRACE)
        then_body = []
        while self.current.type != TT_RBRACE and self.current.type != TT_EOF:
            then_body.append(self.statement())
        self.expect(TT_RBRACE)

        # optional else branch
        else_body = []
        if self.current.type == TT_KEYWORD and self.current.value == "else":
            self.advance()
            self.expect(TT_LBRACE)
            while self.current.type != TT_RBRACE and self.current.type != TT_EOF:
                else_body.append(self.statement())
            self.expect(TT_RBRACE)

        return IfNode(condition=condition, then_body=then_body, else_body=else_body, line=line)

    def condition(self) -> CompareNode:
        """condition → expr COMPARE expr"""
        line = self.current.line
        left = self.expr()
        if self.current.type != TT_COMPARE:
            raise ParseError(
                f"Expected comparison operator but got {self.current.value!r}",
                self.current.line, self.current.col,
            )
        op_tok = self.advance()
        right = self.expr()
        return CompareNode(op=op_tok.value, left=left, right=right, line=line)

    def _arg_list(self) -> list:
        args = [self.expr()]
        while self.current.type == TT_COMMA:
            self.advance()
            args.append(self.expr())
        return args

    def expr(self):
        node = self.term()
        while self.current.type == TT_OP and self.current.value in ("+", "-"):
            op_tok = self.advance()
            right = self.term()
            node = BinOpNode(op=op_tok.value, left=node, right=right, line=op_tok.line)
        return node

    def term(self):
        node = self.factor()
        while self.current.type == TT_OP and self.current.value in ("*", "/"):
            op_tok = self.advance()
            right = self.factor()
            node = BinOpNode(op=op_tok.value, left=node, right=right, line=op_tok.line)
        return node

    def factor(self):
        tok = self.current

        if tok.type == TT_NUMBER:
            self.advance()
            return NumberNode(value=tok.value, line=tok.line)

        if tok.type == TT_STRING:
            self.advance()
            return StringNode(value=tok.value, line=tok.line)

        if tok.type == TT_IDENT:
            self.advance()
            return IdentNode(name=tok.value, line=tok.line)

        if tok.type == TT_LPAREN:
            self.advance()
            node = self.expr()
            self.expect(TT_RPAREN)
            return node

        raise ParseError(
            f"Unexpected token {tok.value!r} in expression",
            tok.line, tok.col,
        )