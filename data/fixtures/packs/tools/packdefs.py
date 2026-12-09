"""The 10 invented invoice packs of the catalogue (functional-spec.md, "Pack catalogue").

Everything here is invented: parties, numbers, dates and amounts. Identifiers use only the reserved
synthetic forms (GSTIN ``00SYNTH`` + 4 digits + letter + ``1Z`` + digit, emails on example.com/.org/.example).
The pack definition is the single source for the documents, the ground truth and the index, so the
documents and the expected results cannot drift apart. The numbers below are fixed here; the defect of
each scenario is the one the catalogue names.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Order defects a pack may name on purpose (names match fixture_checks.dates).
INVOICE_AFTER_VALIDITY = "invoice-after-validity"


@dataclass(frozen=True)
class Line:
    ref: str
    description: str
    unit: str
    quantity: str
    unit_price: str
    tax_rate: str = "18"


@dataclass(frozen=True)
class Source:
    document: str
    page: int = 1


@dataclass(frozen=True)
class Exc:
    rule: str
    outcome: str
    sources: tuple[Source, ...]
    line_ref: str | None = None


@dataclass(frozen=True)
class Doc:
    name: str
    role: str  # po, invoice, delivery, receipt, email, csv
    fmt: str  # text-pdf, scanned-pdf, image-png, csv, text


@dataclass(frozen=True)
class Pack:
    pack_id: str
    scenario: str
    language: str
    number: int
    supplier: str
    buyer: str
    docs: tuple[Doc, ...]
    po_lines: tuple[Line, ...]
    invoice_lines: tuple[Line, ...]
    delivered: tuple[tuple[str, str], ...]
    received: tuple[tuple[str, str], ...]
    exceptions: tuple[Exc, ...]
    abstentions: tuple[str, ...] = ()
    date_defects: frozenset[str] = frozenset()
    po_date: str = "2026-03-01"
    po_valid_till: str = "2026-06-30"
    invoice_date: str = "2026-04-12"
    delivery_date: str = "2026-04-10"
    receipt_date: str = "2026-04-11"
    payment_due: str = "2026-05-12"
    invoice_po_ref: str = ""  # the PO reference the invoice prints; empty means the same as the PO
    email_subject: str = ""
    email_body: tuple[str, ...] = ()
    delivery_remarks: tuple[str, ...] = ()
    receipt_remarks: tuple[str, ...] = field(default=())

    @property
    def supplier_gstin(self) -> str:
        return f"00SYNTH{self.number:02d}01A1Z{self.number % 10}"

    @property
    def buyer_gstin(self) -> str:
        return f"00SYNTH{self.number:02d}02B1Z{self.number % 10}"

    @property
    def po_ref(self) -> str:
        return "PO-2026-0517" if self.number == 5 else f"PO-2026-{100 + self.number:04d}"

    @property
    def printed_invoice_po_ref(self) -> str:
        return self.invoice_po_ref or self.po_ref

    @property
    def invoice_no(self) -> str:
        return f"INV-2026-{self.number:04d}"

    @property
    def challan_no(self) -> str:
        return f"DC-2026-{self.number:04d}"

    @property
    def grn_no(self) -> str:
        return f"GRN-2026-{self.number:04d}"

    def doc(self, role: str) -> Doc | None:
        return next((d for d in self.docs if d.role == role), None)


def _s(document: str) -> Source:
    return Source(document)


PO, INV, DC, GRN = "po.pdf", "invoice.pdf", "delivery-challan.pdf", "grn.pdf"
STANDARD_DOCS = (
    Doc(PO, "po", "text-pdf"),
    Doc(INV, "invoice", "text-pdf"),
    Doc(DC, "delivery", "text-pdf"),
    Doc(GRN, "receipt", "text-pdf"),
)

BOLT = Line("L1", "Hex bolt M8x40 zinc plated", "box", "100", "125.50")
WASHER = Line("L2", "Washer M8 zinc plated", "box", "500", "4.75")
CLIP = Line("L3", "Spring clip 12 mm", "pcs", "333", "0.35")


def _qty(lines: tuple[Line, ...]) -> tuple[tuple[str, str], ...]:
    return tuple((line.ref, line.quantity) for line in lines)


def _with_qty(line: Line, quantity: str) -> Line:
    return Line(line.ref, line.description, line.unit, quantity, line.unit_price, line.tax_rate)


def _with_price(line: Line, unit_price: str) -> Line:
    return Line(line.ref, line.description, line.unit, line.quantity, unit_price, line.tax_rate)


_PK01 = Pack(
    "pk01-clean-match-en",
    "clean-match",
    "english",
    1,
    "Acme Fasteners Sample",
    "Northwind Works Sample",
    STANDARD_DOCS,
    (BOLT, WASHER, CLIP),
    (BOLT, WASHER, CLIP),
    _qty((BOLT, WASHER, CLIP)),
    _qty((BOLT, WASHER, CLIP)),
    (),
)

_PK02_INV = (_with_qty(BOLT, "120"), WASHER)
_PK02_PO = (BOLT, WASHER)
_PK02 = Pack(
    "pk02-quantity-mismatch-en",
    "quantity-mismatch",
    "english",
    2,
    "Bolt Traders Sample",
    "Riverside Mills Sample",
    STANDARD_DOCS,
    _PK02_PO,
    _PK02_INV,
    _qty(_PK02_PO),
    _qty(_PK02_PO),
    (
        Exc("PO_INVOICE_QUANTITY", "fail", (_s(PO), _s(INV)), "L1"),
        Exc("PO_INVOICE_LINE_TOTAL", "fail", (_s(PO), _s(INV)), "L1"),
        Exc("PO_INVOICE_TOTAL", "fail", (_s(PO), _s(INV))),
        Exc("INVOICE_DELIVERY_QUANTITY", "fail", (_s(INV), _s(DC)), "L1"),
        Exc("INVOICE_RECEIPT_QUANTITY", "fail", (_s(INV), _s(GRN)), "L1"),
    ),
)

_GAUGE = Line("L1", "Pressure gauge 0-10 bar", "pcs", "40", "250.00")
_PK03 = Pack(
    "pk03-price-mismatch-en",
    "price-mismatch",
    "english",
    3,
    "Delta Instruments Sample",
    "Harbour Plant Sample",
    (
        Doc(PO, "po", "text-pdf"),
        Doc(INV, "invoice", "text-pdf"),
        Doc(DC, "delivery", "text-pdf"),
        Doc("grn.png", "receipt", "image-png"),
    ),
    (_GAUGE,),
    (_with_price(_GAUGE, "262.50"),),
    _qty((_GAUGE,)),
    _qty((_GAUGE,)),
    (
        Exc("PO_INVOICE_UNIT_PRICE", "fail", (_s(PO), _s(INV)), "L1"),
        Exc("PO_INVOICE_LINE_TOTAL", "fail", (_s(PO), _s(INV)), "L1"),
        Exc("PO_INVOICE_TOTAL", "fail", (_s(PO), _s(INV))),
    ),
    abstentions=("receipt.grnNumber",),
)

_PK04_LINES = (
    Line("L1", "Pipe fitting 20 mm", "pcs", "250", "18.00"),
    Line("L2", "Pipe clamp 20 mm", "pcs", "250", "6.50"),
)
_PK04 = Pack(
    "pk04-missing-document-en",
    "missing-document",
    "english",
    4,
    "Evergreen Plumbing Sample",
    "Lakeview Works Sample",
    (
        Doc(PO, "po", "text-pdf"),
        Doc(INV, "invoice", "text-pdf"),
        Doc(GRN, "receipt", "text-pdf"),
        Doc("buyer-email.txt", "email", "text"),
    ),
    _PK04_LINES,
    _PK04_LINES,
    (),
    _qty(_PK04_LINES),
    (Exc("INVOICE_DELIVERY_QUANTITY", "cannot-determine", (_s(INV), _s("buyer-email.txt"))),),
    email_subject="Proof of delivery for INV-2026-0004",
    email_body=(
        "Hello,",
        "We cannot find the delivery challan for invoice INV-2026-0004.",
        "Please send proof of delivery before we release payment.",
        "Regards, Lakeview Works Sample accounts",
    ),
)

_PK05 = Pack(
    "pk05-po-reference-or-expiry-en",
    "po-reference-or-expiry",
    "english",
    5,
    "Frontier Hardware Sample",
    "Summit Builders Sample",
    STANDARD_DOCS,
    (BOLT, WASHER),
    (BOLT, WASHER),
    _qty((BOLT, WASHER)),
    _qty((BOLT, WASHER)),
    (
        Exc("PO_INVOICE_REFERENCE", "fail", (_s(PO), _s(INV))),
        Exc("DATE_PO_VALIDITY", "fail", (_s(PO), _s(INV))),
    ),
    date_defects=frozenset({INVOICE_AFTER_VALIDITY}),
    po_valid_till="2026-03-31",
    invoice_po_ref="PO-2026-0571",
)

_HOSE = Line("L1", "Industrial hose 25 mm", "m", "200", "85.00")
_PK06 = Pack(
    "pk06-partial-delivery-en",
    "partial-delivery-split-or-partial-payment",
    "english",
    6,
    "Granite Supplies Sample",
    "Orchard Foods Sample",
    (
        Doc(PO, "po", "text-pdf"),
        Doc(INV, "invoice", "text-pdf"),
        Doc(DC, "delivery", "text-pdf"),
        Doc(GRN, "receipt", "text-pdf"),
        Doc("buyer-email.txt", "email", "text"),
    ),
    (_HOSE,),
    (_HOSE,),
    (("L1", "120"),),
    (("L1", "120"),),
    (
        Exc("REVIEW_PARTIAL_DELIVERY", "review", (_s(INV), _s(DC), _s(GRN))),
        Exc("REVIEW_PARTIAL_PAYMENT", "review", (_s("buyer-email.txt"),)),
    ),
    delivery_remarks=("Remaining 80 to follow",),
    receipt_remarks=("Remaining 80 to follow",),
    email_subject="Part payment for INV-2026-0006",
    email_body=(
        "Hello,",
        "We have paid half of invoice INV-2026-0006.",
        "The rest follows once the full delivery has arrived.",
        "Regards, Orchard Foods Sample accounts",
    ),
)

_PK07_PO = (
    Line("L1", "Hex bolt M8x40 zinc plated", "box", "10", "450.00"),
    Line("L2", "Washer M8", "pcs", "1000", "0.50"),
)
_PK07_INV = (
    Line("L1", "हेक्स बोल्ट M8x40 जस्ता प्लेटेड (Hex bolt M8x40 zinc plated)", "box", "10", "450.00"),
    Line("L2", "Washer M8, packet of 1000", "packet", "1", "500.00"),
)
_PK07 = Pack(
    "pk07-differing-descriptions-mixed",
    "differing-descriptions-or-units",
    "mixed",
    7,
    "Jupiter Fasteners Sample",
    "Maple Assemblies Sample",
    (
        Doc(PO, "po", "text-pdf"),
        Doc(INV, "invoice", "scanned-pdf"),
        Doc(DC, "delivery", "text-pdf"),
        Doc(GRN, "receipt", "text-pdf"),
    ),
    _PK07_PO,
    _PK07_INV,
    (("L1", "10"), ("L2", "1")),
    (("L1", "10"), ("L2", "1")),
    (Exc("PO_INVOICE_QUANTITY", "cannot-determine", (_s(PO), _s(INV)), "L2"),),
)

_CABLE = Line("L1", "Cable tie 200 mm", "pcs", "100", "12.40")
_PK08 = Pack(
    "pk08-conflicting-email-mixed",
    "conflicting-email",
    "mixed",
    8,
    "Kestrel Electricals Sample",
    "Pinewood Retail Sample",
    (
        Doc(PO, "po", "text-pdf"),
        Doc(INV, "invoice", "text-pdf"),
        Doc(DC, "delivery", "text-pdf"),
        Doc(GRN, "receipt", "text-pdf"),
        Doc("buyer-email.txt", "email", "text"),
    ),
    (_CABLE,),
    (_CABLE,),
    _qty((_CABLE,)),
    _qty((_CABLE,)),
    (Exc("INVOICE_RECEIPT_QUANTITY", "cannot-determine", (_s(GRN), _s("buyer-email.txt")), "L1"),),
    email_subject="Quantity received for INV-2026-0008",
    email_body=(
        "नमस्कार,",
        "हमें केवल 80 नग मिले।",
        "Hello, only 80 pieces arrived against invoice INV-2026-0008.",
        "Regards, Pinewood Retail Sample accounts",
    ),
)

_HI_LINES = (
    Line("L1", "हेक्स बोल्ट एम8 जस्ता प्लेटेड", "पेटी", "80", "150.00"),
    Line("L2", "वॉशर एम8 जस्ता प्लेटेड", "नग", "25", "40.00"),
)
_PK09 = Pack(
    "pk09-clean-match-hi",
    "clean-match",
    "hindi",
    9,
    "आदर्श फास्टनर्स सैंपल",
    "नवभारत वर्क्स सैंपल",
    STANDARD_DOCS,
    _HI_LINES,
    _HI_LINES,
    _qty(_HI_LINES),
    _qty(_HI_LINES),
    (),
)

_MIX = (
    Line("L1", "Hex bolt M8x40 / हेक्स बोल्ट एम8", "box", "20", "100.00"),
    Line("L2", "Washer M8 / वॉशर एम8", "pcs", "50", "10.00"),
    Line("L3", "Spring strip / कमानी पट्टी", "pcs", "30", "3.00"),
)
_PK10_INV = (_MIX[0], _with_qty(_MIX[1], "55"), _MIX[2])
_PK10 = Pack(
    "pk10-quantity-mismatch-mixed",
    "quantity-mismatch",
    "mixed",
    10,
    "Lotus Industrial Sample",
    "Redwood Foundry Sample",
    (
        Doc(PO, "po", "text-pdf"),
        Doc(INV, "invoice", "text-pdf"),
        Doc(DC, "delivery", "text-pdf"),
        Doc(GRN, "receipt", "text-pdf"),
        Doc("po-lines.csv", "csv", "csv"),
    ),
    _MIX,
    _PK10_INV,
    _qty(_MIX),
    _qty(_MIX),
    (
        Exc("PO_INVOICE_QUANTITY", "fail", (_s(PO), _s(INV)), "L2"),
        Exc("PO_INVOICE_LINE_TOTAL", "fail", (_s(PO), _s(INV)), "L2"),
        Exc("PO_INVOICE_TOTAL", "fail", (_s(PO), _s(INV))),
        Exc("INVOICE_DELIVERY_QUANTITY", "fail", (_s(INV), _s(DC)), "L2"),
        Exc("INVOICE_RECEIPT_QUANTITY", "fail", (_s(INV), _s(GRN)), "L2"),
    ),
)

PACKS: tuple[Pack, ...] = (_PK01, _PK02, _PK03, _PK04, _PK05, _PK06, _PK07, _PK08, _PK09, _PK10)
CATALOGUE_IDS: tuple[str, ...] = tuple(p.pack_id for p in PACKS)
