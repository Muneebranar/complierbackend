import re
from dataclasses import dataclass
from typing import List

# Token types
TT_KEYWORD   = "KEYWORD"
TT_IDENT     = "IDENT"
TT_NUMBER    = "NUMBER"
TT_STRING    = "STRING"
TT_OP        = "OP"
TT_COMPARE   = "COMPARE"
TT_ASSIGN    = "ASSIGN"
TT_SEMI      = "SEMI"
TT_LPAREN    = "LPAREN"
TT_RPAREN    = "RPAREN"
TT_LBRACE    = "LBRACE"
TT_RBRACE    = "RBRACE"
TT_COMMA     = "COMMA"
TT_EOF       = "EOF"

KEYWORDS = {"let", "print", "if", "else"}

TOKEN_SPEC = [
    ("STRING",   r'"([^"\\]|\\.)*"'),
    ("NUMBER",   r"\d+(\.\d+)?"),
    ("COMPARE",  r"==|!=|<=|>=|<|>"),       # must come BEFORE ASSIGN
    ("IDENT",    r"[a-zA-Z_][a-zA-Z0-9_]*"),
    ("ASSIGN",   r"="),
    ("OP",       r"[+\-*/]"),
    ("SEMI",     r";"),
    ("LPAREN",   r"\("),
    ("RPAREN",   r"\)"),
    ("LBRACE",   r"\{"),
    ("RBRACE",   r"\}"),
    ("COMMA",    r","),
    ("SKIP",     r"[ \t\n]+"),
    ("MISMATCH", r"."),
]

MASTER = re.compile("|".join(f"(?P<{name}>{pattern})" for name, pattern in TOKEN_SPEC))


@dataclass
class Token:
    type: str
    value: str
    line: int
    col: int

    def __repr__(self):
        return f"Token({self.type}, {self.value!r}, line={self.line}, col={self.col})"


class LexerError(Exception):
    def __init__(self, message, line, col):
        super().__init__(message)
        self.line = line
        self.col = col


def tokenize(source: str) -> List[Token]:
    tokens = []
    line = 1
    line_start = 0

    for mo in MASTER.finditer(source):
        kind = mo.lastgroup
        value = mo.group()
        col = mo.start() - line_start + 1

        if kind == "SKIP":
            newlines = value.count("\n")
            if newlines:
                line += newlines
                line_start = mo.end() - (len(value) - value.rfind("\n") - 1)
            continue

        if kind == "MISMATCH":
            raise LexerError(f"Unexpected character: {value!r}", line, col)

        if kind == "STRING":
            inner = value[1:-1]
            inner = inner.replace('\\"', '"')
            inner = inner.replace('\\n', '\n')
            inner = inner.replace('\\t', '\t')
            inner = inner.replace('\\\\', '\\')
            tokens.append(Token(kind, inner, line, col))
            continue

        if kind == "IDENT" and value in KEYWORDS:
            kind = "KEYWORD"

        tokens.append(Token(kind, value, line, col))

    tokens.append(Token(TT_EOF, "", line, 0))
    return tokens