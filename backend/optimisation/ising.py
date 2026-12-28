"""QUBO to Ising: b = (1 - z) / 2 with z in {+1, -1}."""

from collections import defaultdict
from dataclasses import dataclass

from qiskit.quantum_info import SparsePauliOp

from optimisation.qubo import Quadratic


@dataclass
class Ising:
    """offset + sum(h[a] Z_a) + sum(J[a, c] Z_a Z_c)."""

    size: int
    h: dict[int, float]
    j: dict[tuple[int, int], float]
    offset: float

    @property
    def scale(self) -> float:
        return max([abs(v) for v in (*self.h.values(), *self.j.values())], default=1.0) or 1.0

    def operator(self) -> SparsePauliOp:
        """The Hamiltonian without its constant offset."""
        terms = [("Z", [a], v) for a, v in self.h.items()] + [("ZZ", [*k], v) for k, v in self.j.items()]
        return SparsePauliOp.from_sparse_list(terms or [("", [], 0.0)], num_qubits=self.size)


def to_ising(quadratic: Quadratic, size: int) -> Ising:
    h, j, offset = defaultdict(float), {}, quadratic.offset
    for a, v in quadratic.linear.items():
        offset += v / 2
        h[a] -= v / 2
    for (a, c), v in quadratic.quadratic.items():
        offset += v / 4
        h[a] -= v / 4
        h[c] -= v / 4
        j[a, c] = v / 4
    return Ising(size, {a: v for a, v in h.items() if abs(v) > 1e-9}, j, offset)
