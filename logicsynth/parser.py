"""LL(1) recursive-descent parser for Boolean expressions (Section 4.1).

EBNF grammar (precedence: NOT > AND/NAND > OR/XOR/NOR > IMPLIES > IFF):
    E -> I { <-> I }
    I -> D [ -> I ]
    D -> C { ( + | | | ∨ | ^ | ⊕ | nor | ↓ ) C }
    C -> U { [ * | & | · | ∧ | nand | ↑ ] U }
    U -> ( ! | ~ | ¬ ) U | P { ' }
    P -> id | 0 | 1 | ( E )

Supports implicit juxtaposition (e.g. xy'z) and single-letter mode where
each letter (with optional trailing digits) is a separate variable.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .boolfunc import BoolFunc, MAX_VARS, MultiBoolFunc, var_mask


class ParseError(ValueError):
    """Syntax error carrying the 1-based character position in the input."""

    def __init__(self, message: str, pos: int | None = None) -> None:
        self.raw_message = message
        self.pos = pos
        full = f"{message} (vị trí {pos})" if pos is not None else message
        super().__init__(full)


# AST nodes
@dataclass(frozen=True, slots=True)
class ConstNode:
    value: bool


@dataclass(frozen=True, slots=True)
class VarNode:
    name: str


@dataclass(frozen=True, slots=True)
class NotNode:
    child: "ASTNode"


@dataclass(frozen=True, slots=True)
class BinNode:
    op: str  # 'and', 'or', 'xor', 'nand', 'nor', 'imp', 'iff'
    left: "ASTNode"
    right: "ASTNode"


ASTNode = ConstNode | VarNode | NotNode | BinNode


@dataclass(frozen=True, slots=True)
class Token:
    kind: str  # 'ID', 'CONST', 'OP', 'LPAREN', 'RPAREN', 'PRIME', 'NOT', 'EOF'
    value: str
    pos: int  # 1-based position


_KEYWORD_OPS = {
    "and": "and",
    "or": "or",
    "xor": "xor",
    "nand": "nand",
    "nor": "nor",
    "not": "not",
    "iff": "iff",
    "imp": "imp",
    "implies": "imp",
    "xnor": "iff",
}


def tokenize(text: str, *, single_letter: bool = False) -> list[Token]:
    """Convert an expression string into a stream of tokens."""
    tokens: list[Token] = []
    i = 0
    length = len(text)
    while i < length:
        ch = text[i]
        pos = i + 1
        if ch.isspace():
            i += 1
            continue
        if ch == "(":
            tokens.append(Token("LPAREN", ch, pos))
            i += 1
            continue
        if ch == ")":
            tokens.append(Token("RPAREN", ch, pos))
            i += 1
            continue
        if ch in ("'", "′", "’"):
            tokens.append(Token("PRIME", "'", pos))
            i += 1
            continue
        if ch in ("!", "~", "¬"):
            tokens.append(Token("NOT", "!", pos))
            i += 1
            continue
        if ch in ("*", "&", "·", "∧", "."):
            tokens.append(Token("OP", "and", pos))
            i += 1
            continue
        if ch in ("+", "|", "∨"):
            tokens.append(Token("OP", "or", pos))
            i += 1
            continue
        if ch in ("^", "⊕"):
            tokens.append(Token("OP", "xor", pos))
            i += 1
            continue
        if ch == "↑":
            tokens.append(Token("OP", "nand", pos))
            i += 1
            continue
        if ch == "↓":
            tokens.append(Token("OP", "nor", pos))
            i += 1
            continue
        if ch == "→":
            tokens.append(Token("OP", "imp", pos))
            i += 1
            continue
        if ch == "↔":
            tokens.append(Token("OP", "iff", pos))
            i += 1
            continue
        if ch == "-" and i + 1 < length and text[i + 1] == ">":
            tokens.append(Token("OP", "imp", pos))
            i += 2
            continue
        if ch == "<" and i + 2 < length and text[i + 1 : i + 3] == "->":
            tokens.append(Token("OP", "iff", pos))
            i += 3
            continue
        if ch == "0":
            tokens.append(Token("CONST", "0", pos))
            i += 1
            continue
        if ch == "1":
            tokens.append(Token("CONST", "1", pos))
            i += 1
            continue
        if ch.isalpha() or ch == "_":
            if single_letter:
                j = i + 1
                while j < length and text[j].isdigit():
                    j += 1
                # Also recognize multi-letter operator keywords if standalone
                kw_end = i + 1
                while kw_end < length and (text[kw_end].isalpha() or text[kw_end] == "_"):
                    kw_end += 1
                word = text[i:kw_end].lower()
                if word in _KEYWORD_OPS and (kw_end - i > 1):
                    op_val = _KEYWORD_OPS[word]
                    if op_val == "not":
                        tokens.append(Token("NOT", "!", pos))
                    else:
                        tokens.append(Token("OP", op_val, pos))
                    i = kw_end
                    continue
                tokens.append(Token("ID", text[i:j], pos))
                i = j
            else:
                j = i + 1
                while j < length and (text[j].isalnum() or text[j] == "_"):
                    j += 1
                raw = text[i:j]
                low = raw.lower()
                if low in _KEYWORD_OPS:
                    op_val = _KEYWORD_OPS[low]
                    if op_val == "not":
                        tokens.append(Token("NOT", "!", pos))
                    else:
                        tokens.append(Token("OP", op_val, pos))
                else:
                    tokens.append(Token("ID", raw, pos))
                i = j
            continue
        raise ParseError(f"ký tự không hợp lệ {ch!r}", pos)
    tokens.append(Token("EOF", "", length + 1))
    return tokens


class _Parser:
    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.idx = 0

    def peek(self) -> Token:
        return self.tokens[self.idx]

    def consume(self) -> Token:
        tok = self.tokens[self.idx]
        self.idx += 1
        return tok

    def parse(self) -> ASTNode:
        if self.peek().kind == "EOF":
            raise ParseError("biểu thức rỗng", 1)
        node = self.parse_iff()
        tok = self.peek()
        if tok.kind != "EOF":
            raise ParseError(f"ký hiệu thừa {tok.value or tok.kind!r}", tok.pos)
        return node

    def parse_iff(self) -> ASTNode:
        node = self.parse_imp()
        while self.peek().kind == "OP" and self.peek().value == "iff":
            self.consume()
            right = self.parse_imp()
            node = BinNode("iff", node, right)
        return node

    def parse_imp(self) -> ASTNode:
        node = self.parse_disj()
        if self.peek().kind == "OP" and self.peek().value == "imp":
            self.consume()
            right = self.parse_imp()
            return BinNode("imp", node, right)
        return node

    def parse_disj(self) -> ASTNode:
        node = self.parse_conj()
        while self.peek().kind == "OP" and self.peek().value in ("or", "xor", "nor"):
            op = self.consume().value
            right = self.parse_conj()
            node = BinNode(op, node, right)
        return node

    def parse_conj(self) -> ASTNode:
        node = self.parse_unary()
        while True:
            tok = self.peek()
            if tok.kind == "OP" and tok.value in ("and", "nand"):
                op = self.consume().value
                right = self.parse_unary()
                node = BinNode(op, node, right)
            elif tok.kind in ("ID", "CONST", "LPAREN", "NOT"):
                # Implicit juxtaposition AND (e.g. xy'z, a(b+c), x!y)
                right = self.parse_unary()
                node = BinNode("and", node, right)
            else:
                break
        return node

    def parse_unary(self) -> ASTNode:
        if self.peek().kind == "NOT":
            self.consume()
            return NotNode(self.parse_unary())
        node = self.parse_primary()
        while self.peek().kind == "PRIME":
            self.consume()
            node = NotNode(node)
        return node

    def parse_primary(self) -> ASTNode:
        tok = self.peek()
        if tok.kind == "ID":
            self.consume()
            return VarNode(tok.value)
        if tok.kind == "CONST":
            self.consume()
            return ConstNode(tok.value == "1")
        if tok.kind == "LPAREN":
            self.consume()
            inner = self.parse_iff()
            closing = self.peek()
            if closing.kind != "RPAREN":
                found = f"{closing.value!r}" if closing.kind != "EOF" else "hết biểu thức"
                raise ParseError(f"cần ')' nhưng gặp {found}", closing.pos)
            self.consume()
            return inner
        found = f"{tok.value!r}" if tok.kind != "EOF" else "hết biểu thức"
        raise ParseError(f"cần biến, hằng hoặc '(' nhưng gặp {found}", tok.pos)


def parse_expression(text: str, *, single_letter: bool = False) -> ASTNode:
    """Parse a single Boolean expression into an AST."""
    tokens = tokenize(text, single_letter=single_letter)
    return _Parser(tokens).parse()


def collect_vars(node: ASTNode) -> list[str]:
    """Return variables in deterministic sorted order."""
    found: set[str] = set()

    def walk(cur: ASTNode) -> None:
        if isinstance(cur, VarNode):
            found.add(cur.name)
        elif isinstance(cur, NotNode):
            walk(cur.child)
        elif isinstance(cur, BinNode):
            walk(cur.left)
            walk(cur.right)

    walk(node)
    return sorted(found)


def format_ast(node: ASTNode, *, fully_parenthesized: bool = True) -> str:
    """Format an AST back into a string (used for round-trip property tests)."""
    if isinstance(node, ConstNode):
        return "1" if node.value else "0"
    if isinstance(node, VarNode):
        return node.name
    if isinstance(node, NotNode):
        return f"(!{format_ast(node.child, fully_parenthesized=fully_parenthesized)})"
    sym_map = {
        "and": "&",
        "or": "|",
        "xor": "^",
        "nand": "↑",
        "nor": "↓",
        "imp": "->",
        "iff": "<->",
    }
    left = format_ast(node.left, fully_parenthesized=fully_parenthesized)
    right = format_ast(node.right, fully_parenthesized=fully_parenthesized)
    expr = f"{left} {sym_map[node.op]} {right}"
    return f"({expr})" if fully_parenthesized else expr


def eval_ast_bits(node: ASTNode, var_names: Sequence[str]) -> int:
    """Evaluate AST across all 2^n assignments simultaneously using bit masks."""
    n = len(var_names)
    full = (1 << (1 << n)) - 1
    masks = {name: var_mask(n, i) for i, name in enumerate(var_names)}

    def ev(cur: ASTNode) -> int:
        if isinstance(cur, ConstNode):
            return full if cur.value else 0
        if isinstance(cur, VarNode):
            if cur.name not in masks:
                raise ValueError(f"Biến chưa khai báo: {cur.name!r}")
            return masks[cur.name]
        if isinstance(cur, NotNode):
            return full ^ ev(cur.child)
        lv = ev(cur.left)
        rv = ev(cur.right)
        if cur.op == "and":
            return lv & rv
        if cur.op == "or":
            return lv | rv
        if cur.op == "xor":
            return lv ^ rv
        if cur.op == "nand":
            return full ^ (lv & rv)
        if cur.op == "nor":
            return full ^ (lv | rv)
        if cur.op == "imp":
            return (full ^ lv) | rv
        if cur.op == "iff":
            return full ^ (lv ^ rv)
        raise ValueError(f"Phép toán không hỗ trợ: {cur.op!r}")

    return ev(node)


def parse_multi_expression(
    text: str,
    *,
    var_names: Sequence[str] | None = None,
    single_letter: bool = False,
) -> MultiBoolFunc:
    """Parse one or more 'name = expr' lines (separated by newlines or ';').

    If '=' is omitted on a single line, the output name defaults to 'f'.
    """
    raw_lines = []
    for line in text.replace(";", "\n").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and not s.startswith("//"):
            raw_lines.append(s)
    if not raw_lines:
        raise ParseError("biểu thức rỗng", 1)

    parsed: list[tuple[str, ASTNode]] = []
    seen_vars: list[str] = []
    seen_var_set: set[str] = set()
    used_names: set[str] = set()

    for idx, line in enumerate(raw_lines):
        if "=" in line:
            lhs, rhs = line.split("=", 1)
            out_name = lhs.strip()
            if not out_name or not (out_name[0].isalpha() or out_name[0] == "_"):
                raise ParseError(f"tên đầu ra không hợp lệ {out_name!r}", 1)
            if not all(c.isalnum() or c == "_" for c in out_name):
                raise ParseError(f"tên đầu ra chứa ký tự không hợp lệ {out_name!r}", 1)
            rhs = rhs.strip()
            if not rhs:
                raise ParseError(f"thiếu biểu thức sau '=' cho đầu ra {out_name!r}", len(lhs) + 1)
            ast = parse_expression(rhs, single_letter=single_letter)
        else:
            out_name = "f" if len(raw_lines) == 1 else f"f{idx + 1}"
            ast = parse_expression(line, single_letter=single_letter)

        if out_name in used_names:
            raise ParseError(f"trùng tên đầu ra {out_name!r}", 1)
        used_names.add(out_name)
        parsed.append((out_name, ast))
        for v in collect_vars(ast):
            if v not in seen_var_set:
                seen_var_set.add(v)
                seen_vars.append(v)

    if var_names:
        final_vars = tuple(v.strip() for v in var_names if v.strip())
        missing = [v for v in seen_vars if v not in final_vars]
        if missing:
            raise ParseError(
                f"biến {', '.join(missing)} không có trong danh sách biến khai báo", 1
            )
    else:
        final_vars = tuple(sorted(seen_vars)) if seen_vars else ("x",)

    n = len(final_vars)
    if n > MAX_VARS:
        raise ValueError(f"Số biến {n} vượt quá giới hạn tối đa {MAX_VARS}")

    outputs = tuple(
        BoolFunc(
            n=n,
            on_mask=eval_ast_bits(ast, final_vars),
            dc_mask=0,
            var_names=final_vars,
            name=name,
        )
        for name, ast in parsed
    )
    return MultiBoolFunc(n=n, var_names=final_vars, outputs=outputs)
