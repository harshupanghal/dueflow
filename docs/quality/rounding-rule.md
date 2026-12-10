# Money rounding rule (FR8.3, NFR7)

Decided by the project owner on 2026-12-10.

- Amounts are exact decimals in rupees; no binary floating point.
- Line total = quantity x unit price, rounded half-up to 2 decimals.
- Line tax = line total x rate / 100, rounded half-up to 2 decimals.
- Taxable total and tax total are sums of the rounded line amounts; invoice total is their sum.
- No tolerance: any difference is flagged.
