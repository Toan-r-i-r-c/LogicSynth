"""Incomplete and multi-output Boolean function representation using bitmasks.

For n variables (1 <= n <= 16), a truth table is stored as a Python int of 2^n bits:
bit m equals 1 iff input assignment m is in the set.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

MAX_VARS = 16


def default_var_names(n: int) -> tuple[str, ...]:
    """Return friendly textbook variable names for n variables."""
    if n <= 4:
        return ("w", "x", "y", "z")[4 - n :]
    if n <= 6:
        return tuple("abcdef"[:n])
    return tuple(f"x{i + 1}" for i in range(n))


def var_mask(n: int, idx: int) -> int:
    """Return the 2^n-bit truth table mask for variable idx (0 is MSB).

    Built in O(n) big-integer operations by doubling the pattern 0^(2^p) 1^(2^p).
    """
    if not (0 <= idx < n):
        raise ValueError(f"Chỉ số biến {idx} ngoài phạm vi [0, {n - 1}]")
    half_period = 1 << (n - 1 - idx)
    block = ((1 << half_period) - 1) << half_period
    width = half_period << 1
    total = 1 << n
    mask = block
    cur = width
    while cur < total:
        mask |= mask << cur
        cur <<= 1
    return mask


def mask_from_indices(n: int, indices: Iterable[int]) -> int:
    """Build a 2^n-bit mask from minterm indices."""
    limit = 1 << n
    mask = 0
    for m in indices:
        if not isinstance(m, int) or m < 0 or m >= limit:
            raise ValueError(f"Minterm {m} ngoài phạm vi [0, {limit - 1}] với n={n}")
        mask |= 1 << m
    return mask


def indices_from_mask(mask: int) -> list[int]:
    """Extract sorted list of set bit indices from a mask."""
    out: list[int] = []
    while mask:
        lsb = mask & -mask
        out.append(lsb.bit_length() - 1)
        mask ^= lsb
    return out


def parse_index_list(text: str, n: int) -> list[int]:
    """Parse a comma/space-separated list of indices and ranges (e.g. '0,1,4-7,13-15')."""
    text = text.strip()
    if not text:
        return []
    limit = 1 << n
    seen: set[int] = set()
    # Replace Vietnamese/Unicode dashes and separators
    normalized = text.replace("–", "-").replace("—", "-").replace(";", ",").replace(" ", ",")
    for raw in normalized.split(","):
        tok = raw.strip()
        if not tok:
            continue
        if "-" in tok:
            parts = tok.split("-")
            if len(parts) != 2 or not parts[0].strip().isdigit() or not parts[1].strip().isdigit():
                raise ValueError(f"Khoảng chỉ số không hợp lệ: {tok!r}")
            lo, hi = int(parts[0].strip()), int(parts[1].strip())
            if lo > hi:
                raise ValueError(f"Khoảng chỉ số đảo ngược: {tok!r}")
            if lo < 0 or hi >= limit:
                raise ValueError(f"Chỉ số trong khoảng {tok!r} ngoài phạm vi [0, {limit - 1}] (n={n})")
            for v in range(lo, hi + 1):
                seen.add(v)
        else:
            if not tok.isdigit():
                raise ValueError(f"Chỉ số không phải số nguyên không âm: {tok!r}")
            v = int(tok)
            if v < 0 or v >= limit:
                raise ValueError(f"Chỉ số {v} ngoài phạm vi [0, {limit - 1}] (n={n})")
            seen.add(v)
    return sorted(seen)


@dataclass(frozen=True)
class BoolFunc:
    """Incompletely specified single-output Boolean function (ON, DC)."""

    n: int
    on_mask: int
    dc_mask: int = 0
    var_names: tuple[str, ...] = ()
    name: str = "f"

    def __post_init__(self) -> None:
        if not (1 <= self.n <= MAX_VARS):
            raise ValueError(f"Số biến n phải nằm trong [1, {MAX_VARS}], nhận được {self.n}")
        full = (1 << (1 << self.n)) - 1
        if self.on_mask < 0 or self.dc_mask < 0:
            raise ValueError("Mặt nạ on/dc phải không âm")
        if self.on_mask & ~full or self.dc_mask & ~full:
            raise ValueError(f"Mặt nạ vượt quá 2^{self.n} bit")
        if self.on_mask & self.dc_mask:
            raise ValueError("Tập ON và DC phải rời nhau (có minterm nằm trong cả hai)")
        if not self.var_names:
            object.__setattr__(self, "var_names", default_var_names(self.n))
        elif len(self.var_names) != self.n:
            raise ValueError(f"Cần đúng {self.n} tên biến, nhận được {len(self.var_names)}")

    @property
    def full_mask(self) -> int:
        return (1 << (1 << self.n)) - 1

    @property
    def off_mask(self) -> int:
        return self.full_mask & ~(self.on_mask | self.dc_mask)

    @property
    def care_mask(self) -> int:
        return self.on_mask | self.dc_mask

    @property
    def on_count(self) -> int:
        return self.on_mask.bit_count()

    @property
    def dc_count(self) -> int:
        return self.dc_mask.bit_count()

    @property
    def off_count(self) -> int:
        return self.off_mask.bit_count()

    def on_indices(self) -> list[int]:
        return indices_from_mask(self.on_mask)

    def dc_indices(self) -> list[int]:
        return indices_from_mask(self.dc_mask)

    def off_indices(self) -> list[int]:
        return indices_from_mask(self.off_mask)

    def complement(self) -> "BoolFunc":
        """Return f_bar = (OFF, DC), used to derive minimum POS via De Morgan."""
        return BoolFunc(
            n=self.n,
            on_mask=self.off_mask,
            dc_mask=self.dc_mask,
            var_names=self.var_names,
            name=f"{self.name}'",
        )

    def truth_string(self) -> str:
        """Return truth table string of length 2^n over {'0', '1', '-'}."""
        out = []
        for m in range(1 << self.n):
            bit = 1 << m
            if self.on_mask & bit:
                out.append("1")
            elif self.dc_mask & bit:
                out.append("-")
            else:
                out.append("0")
        return "".join(out)

    @staticmethod
    def from_minterms(
        n: int,
        minterms: Iterable[int],
        dont_cares: Iterable[int] = (),
        var_names: Sequence[str] | None = None,
        name: str = "f",
    ) -> "BoolFunc":
        on = mask_from_indices(n, minterms)
        dc = mask_from_indices(n, dont_cares)
        return BoolFunc(n=n, on_mask=on, dc_mask=dc, var_names=tuple(var_names or ()), name=name)

    @staticmethod
    def from_maxterms(
        n: int,
        maxterms: Iterable[int],
        dont_cares: Iterable[int] = (),
        var_names: Sequence[str] | None = None,
        name: str = "f",
    ) -> "BoolFunc":
        full = (1 << (1 << n)) - 1
        off = mask_from_indices(n, maxterms)
        dc = mask_from_indices(n, dont_cares)
        if off & dc:
            raise ValueError("Tập maxterm (OFF) và don't-care (DC) phải rời nhau")
        on = full & ~(off | dc)
        return BoolFunc(n=n, on_mask=on, dc_mask=dc, var_names=tuple(var_names or ()), name=name)

    @staticmethod
    def from_truth_string(
        truth: str,
        var_names: Sequence[str] | None = None,
        name: str = "f",
    ) -> "BoolFunc":
        cleaned = "".join(ch for ch in truth.strip() if ch not in (" ", "_", ",", "\n", "\r", "\t"))
        length = len(cleaned)
        if length < 2 or (length & (length - 1)) != 0:
            raise ValueError(
                f"Độ dài bảng chân lý phải là lũy thừa của 2 (>= 2), nhận được {length}"
            )
        n = length.bit_length() - 1
        if n > MAX_VARS:
            raise ValueError(f"Số biến n={n} vượt quá giới hạn tối đa {MAX_VARS}")
        on = 0
        dc = 0
        for m, ch in enumerate(cleaned):
            if ch == "1":
                on |= 1 << m
            elif ch == "0":
                continue
            elif ch in ("-", "x", "X", "d", "D"):
                dc |= 1 << m
            else:
                raise ValueError(
                    f"Ký tự bảng chân lý không hợp lệ tại vị trí {m}: {ch!r} (chỉ chấp nhận 0, 1, -, X)"
                )
        return BoolFunc(n=n, on_mask=on, dc_mask=dc, var_names=tuple(var_names or ()), name=name)

    def matches(self, eval_mask: int) -> bool:
        """Return True iff eval_mask agrees with ON and OFF (ignoring DC)."""
        return ((eval_mask ^ self.on_mask) & ~self.dc_mask & self.full_mask) == 0


@dataclass(frozen=True)
class MultiBoolFunc:
    """Multi-output Boolean function sharing the same input variables."""

    n: int
    var_names: tuple[str, ...]
    outputs: tuple[BoolFunc, ...]

    def __post_init__(self) -> None:
        if not self.outputs:
            raise ValueError("Cần ít nhất một đầu ra")
        for f in self.outputs:
            if f.n != self.n:
                raise ValueError("Mọi đầu ra phải có cùng số biến")
            if f.var_names != self.var_names:
                raise ValueError("Mọi đầu ra phải dùng chung danh sách biến")

    @property
    def m(self) -> int:
        return len(self.outputs)

    @property
    def output_names(self) -> tuple[str, ...]:
        return tuple(f.name for f in self.outputs)
