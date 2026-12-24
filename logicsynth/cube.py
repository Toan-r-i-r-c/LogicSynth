"""Cube (elementary conjunction / product term) representation.

A cube over n variables is stored as a pair of integers (care, value):
- Bit (n - 1 - i) corresponds to variable x_i (MSB is the first variable,
  matching the minterm indexing convention of the textbook).
- care bit = 1 means variable x_i appears as a literal; 0 means don't-care '-'.
- value bit = 1 means positive literal x_i; 0 means complemented literal x_i'.
- Invariant: (value & ~care) == 0.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator, Sequence


@dataclass(frozen=True, slots=True)
class Cube:
    """Immutable bitmask cube over n Boolean variables."""

    care: int
    value: int

    def __post_init__(self) -> None:
        if self.care < 0 or self.value < 0:
            raise ValueError("care và value của cube phải không âm")
        if self.value & ~self.care:
            object.__setattr__(self, "value", self.value & self.care)

    @staticmethod
    def from_minterm(n: int, m: int) -> "Cube":
        """Create a 0-dimensional cube (minterm) for index m."""
        return Cube((1 << n) - 1, m)

    @staticmethod
    def from_pattern(pattern: str) -> "Cube":
        """Parse a pattern string over {'0', '1', '-'} (e.g. '1-0')."""
        care = 0
        value = 0
        for ch in pattern.strip():
            care <<= 1
            value <<= 1
            if ch == "1":
                care |= 1
                value |= 1
            elif ch == "0":
                care |= 1
            elif ch in ("-", "x", "X"):
                continue
            else:
                raise ValueError(f"Ký tự không hợp lệ trong cube: {ch!r}")
        return Cube(care, value)

    def literals(self) -> int:
        """Number of literals |C| in this cube."""
        return self.care.bit_count()

    def ones(self) -> int:
        """Number of '1' bits in this cube (used for QM grouping)."""
        return self.value.bit_count()

    def covers_point(self, m: int) -> bool:
        """Return True if minterm m satisfies this cube."""
        return (m & self.care) == self.value

    def covers(self, other: "Cube") -> bool:
        """Return True if this cube contains (subsumes) other."""
        return (other.care & self.care) == self.care and (other.value & self.care) == self.value

    def can_merge(self, other: "Cube") -> bool:
        """Return True if two cubes differ in exactly one care bit."""
        if self.care != other.care:
            return False
        diff = self.value ^ other.value
        return diff != 0 and (diff & (diff - 1)) == 0

    def merge(self, other: "Cube") -> "Cube | None":
        """Merge two adjacent cubes according to xK + x'K = K."""
        if not self.can_merge(other):
            return None
        diff = self.value ^ other.value
        return Cube(self.care & ~diff, self.value & ~diff)

    def iter_minterms(self, n: int) -> Iterator[int]:
        """Yield all minterm indices covered by this cube."""
        free_mask = ((1 << n) - 1) ^ self.care
        free_bits = [1 << i for i in range(n) if (free_mask >> i) & 1]
        base = self.value
        count = 1 << len(free_bits)
        for combo in range(count):
            m = base
            for j, bit in enumerate(free_bits):
                if (combo >> j) & 1:
                    m |= bit
            yield m

    def cover_mask(self, n: int) -> int:
        """Return the 2^n-bit integer mask of all minterms covered by this cube.

        Uses fast doubling when n <= 16.
        """
        mask = 1 << self.value
        free_mask = ((1 << n) - 1) ^ self.care
        bit = 1
        while free_mask:
            if free_mask & 1:
                mask |= mask << bit
            free_mask >>= 1
            bit <<= 1
        return mask

    def to_pattern(self, n: int) -> str:
        """Format cube as a string over {'0', '1', '-'} of length n."""
        chars = []
        for i in range(n):
            bit = 1 << (n - 1 - i)
            if not (self.care & bit):
                chars.append("-")
            elif self.value & bit:
                chars.append("1")
            else:
                chars.append("0")
        return "".join(chars)

    def to_expr(self, var_names: Sequence[str], *, use_prime: bool = True, sep: str = "") -> str:
        """Format cube as an AND product term (SOP)."""
        n = len(var_names)
        parts = []
        for i in range(n):
            bit = 1 << (n - 1 - i)
            if not (self.care & bit):
                continue
            name = var_names[i]
            if self.value & bit:
                parts.append(name)
            else:
                parts.append(f"{name}'" if use_prime else f"!{name}")
        return sep.join(parts) if parts else "1"

    def to_pos_clause(self, var_names: Sequence[str], *, use_prime: bool = True) -> str:
        """Format cube (originally from f_bar) as a POS sum clause via De Morgan."""
        n = len(var_names)
        parts = []
        for i in range(n):
            bit = 1 << (n - 1 - i)
            if not (self.care & bit):
                continue
            name = var_names[i]
            if self.value & bit:
                parts.append(f"{name}'" if use_prime else f"!{name}")
            else:
                parts.append(name)
        if not parts:
            return "0"
        return "(" + " + ".join(parts) + ")"

    def to_verilog_term(self, var_names: Sequence[str], *, invert_for_pos: bool = False) -> str:
        """Format cube as a Verilog expression."""
        n = len(var_names)
        parts = []
        for i in range(n):
            bit = 1 << (n - 1 - i)
            if not (self.care & bit):
                continue
            name = var_names[i]
            val = bool(self.value & bit)
            if invert_for_pos:
                parts.append(f"~{name}" if val else name)
            else:
                parts.append(name if val else f"~{name}")
        if not parts:
            return "1'b0" if invert_for_pos else "1'b1"
        op = " | " if invert_for_pos else " & "
        return "(" + op.join(parts) + ")" if len(parts) > 1 else parts[0]

    def __str__(self) -> str:
        return f"Cube(care={self.care:#b}, value={self.value:#b})"
