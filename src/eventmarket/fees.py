"""Transaction costs for binary contracts.

Several event-contract exchanges publish a quadratic fee, ``rate * quantity * price * (1 - price)``, rounded to the
cent. The rate here is always an argument; the examples use an illustrative value.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal

CENT = Decimal("0.01")


@dataclass(frozen=True)
class QuadraticFee:
    rate: Decimal = Decimal("0.07")

    def exact(self, quantity: int, price: Decimal) -> Decimal:
        return Decimal(self.rate) * quantity * price * (1 - price)

    def charge(self, quantity: int, price: Decimal) -> Decimal:
        """The fee for one fill, rounded half-to-even to the cent."""
        return self.exact(quantity, price).quantize(CENT, rounding=ROUND_HALF_EVEN)
