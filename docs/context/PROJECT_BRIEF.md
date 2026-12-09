**FDE PROGRAM / PRODUCT PROPOSAL**

**DueFlow**

Supplier Invoice Readiness & Exception Resolution

*From invoice submission to accepted, actionable receivables.*

|     |
|-----|

**PROJECT DECISION**

**Build a narrow, evidence-backed invoice-resolution prototype. Do not
build another receivables dashboard, reminder tool, legal-notice
generator or lending platform.**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>RECOMMENDED FIRST CUSTOMER</strong></p>
<p>Micro and small PO-based industrial suppliers (components,
fabrication, job-work, electrical and packaging) selling repeatedly to
large buyers. The supplier owns the workflow and pays if value is
proven; CAs/accounting firms are the first distribution and onboarding
channel.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>WHAT CAN BE DELIVERED BY FRIDAY</strong></p>
<p>With five 2-hour sessions (10 hours total), aim for a working
prototype of one invoice case: upload PO + invoice + delivery/receipt
evidence + buyer email; extract, compare, explain one blocker, cite
evidence and draft a human-approved response. This is a credible demo,
not production software.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

Prepared for: FDE Program Project Selection

Research cut-off: 6 December 2026 \| Sprint window: 7–11 December 2026

*Working name only. Brand/trademark availability has not been checked.*

# **1. Executive decision**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>VERDICT</strong></p>
<p>Worth building as an FDE project and worth validating as a business.
The underlying problem is real; the proposed gap is plausible but not
yet proven. Commercial willingness to pay and measurable improvement
must be validated with supplier workflows.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

The recommended product is a supplier-side workflow layer that
investigates why a PO-backed invoice is not accepted or progressing,
organises the evidence, and prepares the next action. It should sit
alongside Tally/Busy/Zoho and buyer portals, not replace them.

| **Question** | **Answer** |
|----|----|
| Is delayed payment a real problem? | Yes. Government reporting records 2,56,892 Samadhaan applications involving ₹55,244.31 crore through 31 December 2025. This proves a large dispute burden, not demand for DueFlow specifically. \[3\] |
| Is the market empty? | No. CredFlow/CredFloat, accounting suites, Tally, TReDS and the government ODR route already solve important parts of the workflow. \[4–9\] |
| What is the narrow gap? | Pre-acceptance exception investigation across supplier documents and buyer communications: identify what is blocking acceptance, show source evidence and recommend a safe next action. |
| Who should be the first user? | Accounts/AR manager or owner at a PO-based micro/small industrial supplier. The owner/finance head is the likely buyer. A CA/accountant is a channel and workflow champion. |
| Does it need AI? | Yes for document understanding and messy cross-document context. No for arithmetic, statutory dates, payment balances, legal eligibility decisions or automatic escalation. |
| What should be built by Friday? | A single end-to-end case-resolution prototype with synthetic fixtures and evaluation results. Not a multi-tenant SaaS or live ERP/GST/TReDS integration. |

**Core product thesis**

**Every invoice should have a known state, an evidence trail, a
responsible next action and a measurable path to resolution. DueFlow
earns its place only when it makes that process faster or more reliable
than the supplier’s current spreadsheet, phone calls, email and
accounting software.**

# **2. The problem to solve**

## **2.1 Problem statement**

Small and mid-sized suppliers often manage enterprise receivables across
multiple disconnected systems: their accounting ledger, PO and dispatch
records, delivery receipts, buyer portals, email threads, WhatsApp
conversations and bank statements. The ledger may show that an invoice
is unpaid, but it often does not explain whether the buyer received it,
whether goods receipt is recorded, which mismatch is blocking
acceptance, who must act, or what evidence will resolve the issue.

The product opportunity is not “remind buyers to pay”. It is “reduce
avoidable time and manual work between submitting an invoice and getting
it accepted as payable”. Payment after acceptance is a separate stage:
financing and payment-term problems cannot always be fixed by software.

## **2.2 Why this matters**

- Delayed payment is material at national scale. Ministry of MSME Annual
  Report 2025–26 records 2,56,892 Samadhaan applications amounting to
  ₹55,244.31 crore up to 31 December 2025. It reports 52,744
  applications awaiting MSEFC review and 53,911 cases disposed by
  MSEFCs. \[3\]

- The MSMED Act provides a payment and interest framework for eligible
  micro and small suppliers. Section 15 caps a written payment period at
  45 days from acceptance/deemed acceptance; Section 16 provides
  compound interest with monthly rests at three times the RBI Bank Rate.
  The acceptance rules can depend on written objections within 15 days.
  \[1\]

- The 2026 MSMED changes and CPSE TReDS mandate increase the relevance
  of digital invoice workflows for suppliers selling to Central Public
  Sector Enterprises. This does not mean every private buyer is covered
  or every invoice is automatically financed. \[10, 11\]

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>DO NOT OVERCLAIM</strong></p>
<p>₹55,244.31 crore is the amount involved in Samadhaan applications,
not a measure of annual addressable revenue, total recoverable cash, or
demand for DueFlow. A large public problem is not proof of a paying SaaS
market.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **2.3 Narrow the problem**

For the first version, focus on one measurable failure mode: an
otherwise valid PO-backed invoice is submitted, but the supplier must
manually investigate an unclear status or discrepancy before the buyer
accepts it. Examples include PO/invoice quantity or price mismatch,
missing delivery evidence, a missing buyer goods-receipt confirmation,
or a buyer email requesting correction.

# **3. How the current process works**

A typical goods-supply workflow (actual sequence and names differ by
buyer, sector and portal):

| **Step** | **Current activity** | **Where friction appears** |
|----|----|----|
| 1\. Order | Buyer issues PO/work order with line items, quantities, prices, delivery and payment terms. | PO may be revised, split or expire; supplier may retain a PDF/email copy. |
| 2\. Fulfilment | Supplier manufactures/prepares goods and dispatches them. | Dispatch evidence may live in ERP, transport portal, email or paper. |
| 3\. Tax invoice | Supplier creates GST invoice and, where applicable, e-invoice/e-way bill. | Invoice may reference wrong PO, item code, quantity, tax or ship-to details. |
| 4\. Submission | Invoice pack is uploaded to buyer portal or emailed to AP/procurement. | Supplier may not get reliable acknowledgement or a clear status. |
| 5\. Buyer matching | Buyer checks PO, invoice and goods receipt/quality/acceptance information. | Mismatch, missing GRN/POD, quality hold or internal approval can block acceptance. |
| 6\. Resolution | Supplier contacts buyer AP, procurement, stores or quality team; sends corrections/evidence. | Owner, reason and next action are fragmented across calls and messages. |
| 7\. Accepted / payable | Accepted invoice moves to payment schedule; if eligible and buyer participates, it may be considered for TReDS factoring. | Supplier may not understand the financing option, discount cost or status. |
| 8\. Paid or overdue | Supplier reconciles bank receipt; follows up or considers statutory recovery routes. | Partial payments, credit notes, deductions and disputes can make the balance unclear. |

The key data DueFlow usually cannot see without the supplier providing
it is the buyer’s internal GRN state, approval queue or portal event.
The product must label such status as “not verified” unless supported by
a portal export, buyer email, acknowledgement or other evidence.

# **4. Existing solutions and what they already do**

This is a public-capability review, not a full product audit. Features
may vary by plan, integration, customer configuration or recent
releases. Do not claim a competitor cannot do something until it has
been checked in a product demo.

| **Solution** | **Publicly documented strengths** | **Implication for DueFlow** |
|----|----|----|
| CredFlow / CredFloat | Tally/Busy-oriented receivables dashboard, ageing, DSO, party-wise outstanding, risk scoring, automated follow-ups, bank reconciliation and OCR. The vendor also markets AI-based late-payment risk scoring. \[5\] | Direct competitor for ledger visibility, collection reminders and “AI collections”. Do not compete on these. |
| TallyPrime | Accounting system of record; supports XML over HTTP integration for importing/exporting structured data. \[7\] | Use Tally as a source of truth. Do not rebuild accounting or assume cloud access; integration needs secure local/customer-approved setup. |
| Zoho Books / Zoho Invoice | Manual and automated reminders, due-date and expected-payment-date workflows; Zoho Books documents up to 30 scheduled reminders. \[6\] | Generic reminders and payment tracking are not a gap. |
| MSME ODR / Samadhaan | Government route for eligible MSE delayed-payment cases. ODR guidelines include guided pathway, negotiation, mediation, e-filing, document/case management, alerts, legal helpdesk and templates. \[3, 4\] | Do not build another claim portal or basic case tracker. Prepare clean supplier-side transaction evidence before a dispute is filed; link to official ODR. |
| TReDS platforms | RBI-authorised market infrastructure for uploading/accepting factoring units, financier bidding, discounting and settlement. Buyer acceptance is a key step. \[8\] | Do not lend, discount receivables or operate a TReDS platform. Help suppliers prepare and navigate an authorised platform. |
| Buyer portals / ERP / email | Buyer-specific submission, procurement, goods-receipt and AP workflows. | Fragmentation is part of the problem; access is buyer-controlled and varies by customer. |

## **4.1 What the evidence does and does not prove**

- Proven: several core features already exist - ledger ageing, invoice
  reminders, Tally sync, OCR, risk scoring, government dispute filing
  and invoice financing.

- Plausible gap: publicly described receivables tools emphasise
  ledger-based ageing and collection follow-up. The reviewed public
  pages do not foreground a cross-document, pre-acceptance investigation
  workflow that links PO + invoice + delivery/GRN evidence + buyer
  communication and produces an auditable resolution action.

- Not proven: that competitors lack this capability in enterprise plans
  or custom integrations; that suppliers experience this frequently
  enough; or that they will pay for another product. Validate this in
  interviews and competitor demos.

# **5. The gap and proposed differentiation**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>PRODUCT WEDGE</strong></p>
<p>Pre-acceptance invoice exception resolution for PO-based industrial
suppliers. DueFlow explains why a specific invoice is blocked, shows the
source evidence, and prepares the next safe action. It complements the
supplier’s ledger and the buyer’s portal.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Existing workflow / product stops at** | **DueFlow should add** |
|----|----|
| Ledger says unpaid / overdue | A case-level event timeline: submitted, acknowledged, receipt confirmed, exception, accepted, scheduled, paid. |
| Reminder says “please pay” | Contextual action: “buyer receipt shows 950 units; supplier POD supports 1,000; request receiving-team reconciliation”. |
| OCR extracts invoice fields | Cross-document comparison with source location/page and confidence for every important field. |
| An exception is flagged | A resolution packet: discrepancy, evidence, missing item, likely owner/department, recommended next step, draft communication. |
| TReDS offers financing after required acceptance steps | A readiness checklist and hand-off guidance to an authorised TReDS provider; no promise of financing. |
| ODR handles formal delayed-payment proceedings | A clean chronological evidence bundle for professional review and the official process, not a replacement for ODR. |

## **5.1 Defensible product principle**

Each recommendation must answer: What is the blocker? Which record
proves it? What information is missing? Who can act? What should the
supplier do next? What would change the invoice state? The product
should never imply it has access to buyer-side ERP status when it does
not.

**The strongest differentiation is the workflow and evidence model, not
the LLM, dashboard, chatbot, reminder scheduler or interest
calculator.**

# **6. Who should be the first customer?**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>RECOMMENDED FOCUS</strong></p>
<p>PO-based micro and small industrial suppliers that repeatedly sell
components, fabricated parts, electrical items, packaging or
job-work/services to medium/large buyers. Start with one subsector and
one repeatable document pattern.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Actor** | **Role** | **Priority** | **Reason** |
|----|----|----|----|
| Supplier owner / Finance Head | Economic buyer; approves escalation, budget and customer relationships. | Primary buyer | Feels cash-flow impact and controls willingness to adopt/pay. |
| Accounts / AR executive | Daily user; prepares invoices, reconciles receipts, follows up. | Primary user | Experiences the manual work and can validate time saved. |
| CA / accountant / outsourced bookkeeper | Sees books across several clients; may onboard clients and operate a portfolio view. | Distribution + champion | Can introduce multiple suppliers and provide trusted handholding; may not see buyer-side GRN or portal data. |
| Buyer AP/procurement | Controls acceptance and internal workflow. | Not first customer | Enterprise integration and procurement sales are slower; buyer may not want another portal. |
| TReDS operator / financier | Financing partner. | Later partner | Potential hand-off path; regulatory permissions and integrations are outside MVP. |

## **6.1 Initial ideal customer profile (hypotheses to test)**

- Micro/small B2B enterprise with valid Udyam status and PO/work-order
  transactions.

- Repeat industrial manufacturing, fabrication, electrical, packaging or
  job-work supply to corporate buyers.

- Small accounts team using Tally/Busy, Excel, email, WhatsApp and buyer
  portals.

- Recurring invoice exceptions; test 10–20 PO-backed invoices/month as
  an interview filter, not a market fact.

## **6.2 Supplier vs CA: who to prioritise?**

The supplier is the customer of record: its owner/finance head controls
the relationship and budget; accounts/AR staff use the workflow daily.
Treat CAs/accountants as the first acquisition and onboarding channel
because they have trusted access to books, but do not assume they can
provide dispatch evidence, GRN confirmations or buyer-portal status.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>GO-TO-MARKET HYPOTHESIS</strong></p>
<p>Recruit 3–5 suppliers through 1–2 CAs. Prove value on supplier
invoice packs, then test a CA multi-client workspace.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **7. Proposed solution: how DueFlow fixes the gap**

| **Stage** | **User/system action** | **DueFlow behaviour** |
|----|----|----|
| 1\. Bring in the case | Supplier uploads PO, invoice, delivery challan/POD/GRN, e-way/e-invoice copy and buyer email or portal export. | Creates a case and stores original files; supports manual upload first. |
| 2\. Extract and structure | Documents are parsed into typed fields and line items. | OCR/document model + LLM extraction; returns field values, source page/quote, confidence and unresolved fields. |
| 3\. Validate | PO and invoice are compared line by line; arithmetic, dates, totals and GST fields are checked. | Deterministic rules catch quantity, unit price, PO reference, tax and total mismatches. Fuzzy semantic matching is suggested by AI then reviewed. |
| 4\. Diagnose | System examines documents and correspondence. | Creates an exception report: issue, evidence, unknowns, likely owner and recommended action. |
| 5\. Human decides | Accounts user reviews evidence and edits a draft. | No email/WhatsApp or record update without explicit approval. |
| 6\. Track response | User uploads/forwards buyer reply or updates status. | Classifies reply, updates timeline, re-runs checks and keeps an audit trail. |
| 7\. Accepted invoice | Supplier sees acceptance/payment status from evidence they provide or approved integration. | Shows due-date visibility and, where relevant, a TReDS readiness/hand-off checklist. |
| 8\. Late/disputed | Supplier chooses follow-up, CA/advocate review or official ODR route. | Post-MVP module can organise the relevant evidence and show statutory-rule references; no automated legal determination. |

## **7.1 Example**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>INVOICE CASE: INV-2048 | ₹4,80,000</strong></p>
<p>PO specifies 1,000 units; supplier delivery receipt shows 1,000;
buyer email/GRN export shows 950. DueFlow flags a 50-unit quantity
discrepancy, displays the three source records, says buyer-side receipt
status is only as reliable as the supplied evidence, and drafts a
request to the buyer receiving team to reconcile it.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

This example is illustrative. The system must not state that the buyer’s
system is wrong simply because supplier evidence conflicts; it must
surface the conflict and ask for a human decision.

# **8. Is AI genuinely needed?**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>ANSWER</strong></p>
<p>AI is justified for messy document understanding and communication
context, not for the financial rules. If the product only extracts
invoice numbers and sends reminders, AI is unnecessary and the product
is not differentiated.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Task** | **Use AI?** | **Why / guardrail** |
|----|----|----|
| Extract fields from scanned PDFs, images and mixed formats | Yes | OCR + structured extraction reduces re-keying; return source page/snippet and confidence. Human verifies uncertain critical fields. |
| Match supplier descriptions to PO item descriptions | Assistive AI | Useful when wording, abbreviations, units or item codes vary. Final quantity/price/tax calculations remain deterministic. |
| Interpret buyer email/WhatsApp text and classify response | Yes | Unstructured replies may contain corrections, objections, requests or partial acceptance. Convert to proposed events, require user confirmation. |
| Explain an exception with evidence | Yes | LLM synthesises extracted data and correspondence into a concise, traceable explanation. Every factual statement must link to source evidence. |
| Draft a buyer follow-up in an appropriate tone | Yes | Contextual drafting can reduce effort and help preserve the relationship. User approves and sends. |
| Invoice totals, GST arithmetic, balances, ageing, date calculations | No | Use deterministic, tested code. Never ask the model to calculate financial values. |
| MSMED eligibility, acceptance date, interest, legal notice, claim outcome | No autonomous AI | Versioned rule engine and lawyer-reviewed content; ambiguous or disputed facts go to a human professional. |
| Predict which buyer will pay late | Not in MVP | Requires meaningful labelled history and model validation. Competitors already market this; no need to imitate without data. |

## **8.1 Where RAG and MCP fit**

- RAG: not needed just to process four documents for one invoice. For
  the prototype, extract the pack into structured records and retrieve
  evidence directly. Add vector retrieval when a supplier has many
  months of email/document history and needs semantic search across
  cases. Keep legal source retrieval separate and version-controlled.

- MCP: use only if an agent must call defined business tools. A useful
  demonstration could expose read-only tools such as get_invoice_case,
  list_open_exceptions and search_case_evidence, plus draft_followup.
  Keep send_email, change_invoice and submit_claim outside the agent or
  behind explicit approval.

- Human-in-the-loop: mandatory for sending messages, changing case
  status, accepting extracted values that affect money, or preparing
  legal/financing actions.

- Evaluations: measure extraction, matching, exception classification,
  evidence grounding and usefulness of next actions. Do not judge AI
  quality only by whether the demo looks impressive.

# **9. Where the data will come from**

| **Source** | **What it provides** | **Use in project / limitation** |
|----|----|----|
| Synthetic invoice packs created for the project | Fake PO, GST invoice, delivery challan/POD, GRN, buyer email thread, credit note and payment receipt. | Primary Friday demo dataset. Create 8–12 coherent cases with labelled expected outcomes and deliberate edge cases. Clearly label as synthetic. |
| Supplier design partners | Anonymised copies of real invoices, POs, delivery proofs, buyer emails/portal exports and payment records. | Best source for realism and validation. Obtain explicit permission, define retention, mask GSTIN/PAN, contact details, bank references and sensitive buyer data. |
| CA/accounting firms | Common invoice formats, Tally/Busy exports, recurring exceptions and redacted client cases. | Strong recruitment and workflow insight channel; do not assume CA has all buyer-side evidence. |
| TallyPrime docs / demo data | Documented XML over HTTP import/export integration and structured accounting records. \[7\] | Use sample/exported ledgers and a local copy for later integration. Do not expose Tally’s local port to the public internet. |
| GSTN / IRP API sandbox | API specifications, schemas, sample requests/responses and test flows for e-invoice integration. \[9\] | Good for format and integration testing, not a source of live supplier invoices. Authenticated taxpayer access and appropriate onboarding/consent are required for real data. |
| Public legal / government material | MSMED Act, RBI Bank Rate history, TReDS directions/FAQs, ODR guidelines and Ministry reports. \[1–4, 8, 10–11\] | Use for legal and workflow rule references, not as a substitute for real invoice/PO/GRN datasets. |
| Public procurement documents | Some tender/contract templates and published procurement notices. | May help create realistic PO schemas, but rarely provide paired invoice + GRN + buyer emails. Not sufficient for end-to-end model evaluation. |

## **9.1 Friday test dataset**

Create 8–12 synthetic invoice packs, each with 3–5 files. Include at
least these cases:

- Clean match: PO, invoice and delivery evidence agree.

- Quantity mismatch: supplier evidence says 1,000; buyer receipt says
  950.

- Price mismatch: invoice unit price differs from PO.

- Missing document: buyer asks for POD/GRN or another attachment.

- PO reference mismatch or expired PO.

- Partial delivery / split invoice and partial payment.

- Different item descriptions or units that need semantic matching.

- Conflicting/ambiguous email that should be escalated rather than
  guessed.

For every pack, create a human-written ground-truth JSON file: key
fields, expected match result, known exception, evidence location, safe
next action and uncertainty. Have a CA/accounts professional review a
subset if possible. Do not use the same LLM to generate both test
answers and score its own output.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>DATA REALITY CHECK</strong></p>
<p>There is no assumption of a public, downloadable Indian dataset
containing paired PO + invoice + GRN + buyer email + payment outcome.
Expect to create synthetic fixtures first and obtain permissioned real
examples from design partners later.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **10. Proposed architecture and technology**

| **Layer** | **Prototype choice** | **Production direction** |
|----|----|----|
| UI | Streamlit or a very small React page for file upload, results and review. | React/Next.js multi-tenant workspace. |
| API / orchestration | Python + FastAPI; one case-processing endpoint. | FastAPI services with background workers and explicit state transitions. |
| Storage | Local disk for synthetic data; SQLite for fast prototype. | PostgreSQL + encrypted object storage; tenant isolation and retention controls. |
| Document processing | PDF text extraction + OCR where necessary; LLM structured extraction. | Managed OCR/document service, async queues, retry and observability. |
| Validation | Plain Python rule engine for exact checks and line matching. | Versioned rules, unit tests, exception catalog and audit trail. |
| AI layer | One LLM call for extraction/normalisation; one for evidence-backed explanation and draft. | Task-specific prompts/models, structured outputs, evaluation, model routing and fallbacks. |
| Workflow | Persist statuses and actions per case. | Durable workflow engine only when multi-step retries, reminders and integrations justify it. |
| Integrations | Manual upload and CSV first. | Tally local connector; email ingestion; approved GST/e-invoice integration; TReDS hand-off; buyer integrations selectively. |

## **10.1 Minimal data model**

Supplier, Buyer, InvoiceCase, PurchaseOrder, Invoice, DeliveryEvidence,
BuyerReceipt/GRN, Communication, CaseEvent, Exception, Recommendation,
Approval, Payment and SourceReference. Every extracted value should
preserve its source file, page/line or email message, extraction
confidence and reviewer correction.

## **10.2 Security and integration principles**

- Never store GST portal passwords, OTPs, DSC credentials or bank login
  credentials. Use authorised APIs and customer-controlled consent where
  integration is available.

- Start with user-uploaded exports. TallyPrime supports XML over HTTP,
  but the customer must explicitly enable and secure the local
  integration endpoint. A cloud service must not connect to an exposed
  public Tally port. \[7\]

- GSTN describes authenticated e-invoice API access and a sandbox. Treat
  real access as a later integration/onboarding task, not an automatic
  public API. \[9\]

- Encrypt files in transit and at rest; isolate tenants; use role-based
  access; log who viewed/downloaded/approved/sent; set retention and
  deletion controls; redact personal/bank identifiers from eval
  fixtures.

- Do not directly operate a TReDS platform, lend money, advance funds or
  claim to be a financier. The RBI framework authorises TReDS operators
  and regulated participants. Integrate or refer to an authorised
  platform instead. \[8\]

# **11. Legal and regulatory boundaries**

The legal module is not MVP scope. Still, the product design must be
compatible with the relevant rules from day one.

| **Area** | **Verified context / design implication** |
|----|----|
| MSMED Act payment terms | Section 15 provides that the written payment period cannot exceed 45 days from acceptance/deemed acceptance. Without written agreement, the appointed-day rule applies. \[1\] |
| Acceptance date | Under Section 2(b), a written objection by the buyer within 15 days can affect the date of acceptance; where no such objection is made, deemed acceptance refers to actual delivery/rendering. Never infer the legal date from a delivery receipt alone if objections or missing evidence may exist. \[1\] |
| Statutory interest | Section 16 says compound interest with monthly rests at three times the RBI Bank Rate. Rate history must be date-effective and versioned; do not hard-code a static “17.25%”. \[1\] |
| Eligibility | The Act’s “supplier” definition and Supreme Court decisions make registration timing legally material. Silpi Industries (2021) addressed registration at contract time. Because registration provisions were amended in 2026, counsel must validate the current interpretation and transitional application before encoding an eligibility decision. \[1, 2, 10\] |
| TReDS / CPSE | The 2026 amendments introduced Section 15A for CPSE invoice settlement through RBI-authorised TReDS platforms; Government announcements describe the CPSE routing requirement. The supplier must still follow the actual platform/buyer process. \[10, 11\] |
| ODR / MSEFC | The government ODR portal and guidelines already cover filing and dispute-management functions. DueFlow should prepare records and link users to the official route, not represent itself as the dispute-resolution authority. \[3, 4\] |
| Legal advice | Do not generate final legal advice, issue notices automatically, or represent a claim as guaranteed. Have an advocate review eligibility logic, legal templates and customer-facing claims. |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>CRITICAL LEGAL UPDATE AS OF 6 DEC 2026</strong></p>
<p>The MSMED Amendment Act, 2026 has staggered commencement. Its Section
15A / CPSE TReDS changes are relevant to the product. Other amendment
provisions have separate commencement dates; do not assume every
provision in the Amendment Act is already operative. Maintain a
lawyer-reviewed legal ruleset and commencement register.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **12. Main blockers and how to handle them**

| **Blocker** | **Why it can kill the product** | **Mitigation / test** |
|----|----|----|
| No access to buyer system | DueFlow cannot know whether a GRN or AP approval exists if the buyer does not expose it. | Use supplier-provided acknowledgement, email, portal export or screenshot; mark unverified statuses. Interview suppliers about what evidence they can get. |
| Competitor overlap | CredFlow already markets Tally/Busy receivables, OCR, auto-follow-up and AI risk scoring. | Do not compete on ledger/collections. Prove pre-acceptance mismatch investigation and time-to-resolution improvement. |
| Low willingness to pay | Supplier can use accountant, Excel, phone calls and free government portals. | Quantify hours saved and invoice value at risk; test paid pilots only after showing a real case. |
| Relationship sensitivity | Supplier may not want aggressive automated reminders to a valuable customer. | Default to neutral drafts, tone controls, pauses and owner approval; no automatic legal threats. |
| Messy / incomplete documents | Scans, abbreviations, handwritten notes and missing buyer evidence reduce extraction quality. | Show confidence and missing fields; ask user to correct; never invent facts. |
| Integration complexity | Tally is often local; GST APIs need onboarding; buyer portals are proprietary. | Upload/CSV first; one Tally local connector only after pilot; no universal buyer portal connector promise. |
| Legal exposure | Wrong eligibility, due date or interest calculation can mislead a supplier. | Keep legal calculations out of v1; versioned rules, counsel sign-off and human review. |
| Privacy / confidentiality | Invoices contain GSTIN, contacts, prices, bank and counterparty information. | Consent, minimisation, encryption, tenant isolation, redaction, retention controls and no use of customer data for model training without explicit permission. |
| Model cost / reliability | Too many LLM calls can make unit economics poor and results inconsistent. | Use OCR/LLM selectively; deterministic checks; cache extracted data; measure cost per invoice case and fallback to manual review. |

# **13. Build in phases: prototype → MVP → pilot → product**

| **Phase** | **Scope** | **Explicitly out of scope** | **Exit criteria** |
|----|----|----|----|
| Phase 0: Friday prototype (10 hours) | One uploadable invoice case; parse PO/invoice/delivery doc/email; deterministic comparison; evidence-backed exception; draft follow-up; run a small eval set. | Live Tally/GST/ERP/TReDS; WhatsApp; legal eligibility; auto-send; multi-tenancy; production security. | End-to-end demo on 8–12 synthetic packs; visible evidence citations; test results and known limitations. |
| Phase 1: Narrow MVP | Single supplier workspace; multiple cases; upload + CSV; structured extraction; PO/invoice/delivery matching; exception queue; approval-based drafts; activity log. | Financing, lending, claim submission, prediction, universal integrations. | 3–5 design partners use it with permissioned data; demonstrate reduced manual diagnosis time and acceptable accuracy. |
| Phase 2: Assisted pilot | Tally export/local connector; email forward/import; accountant multi-client view; payment reconciliation import; user corrections and workflow analytics. | Direct buyer-ERP integration without buyer consent; automatic legal threats. | Repeat weekly usage; at least 2 paying/paid-pilot customers; measurable workflow ROI. |
| Phase 3: Product expansion | Selected ERP/buyer integrations; multilingual workflows; TReDS hand-off with authorised partners; legal evidence bundle with advocate partner; robust audit and admin. | Operating a TReDS platform or lending without regulatory permissions. | Repeatable acquisition and retention; partner approvals; proven unit economics and integration reliability. |

## **13.1 Product boundary**

DueFlow is an operational intelligence and workflow tool. It is not a
new accounting ledger, payment rail, NBFC, lender, TReDS operator, law
firm, government portal or buyer procurement system.

# **14. Your 10-hour plan through Friday**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>REALISTIC OUTCOME</strong></p>
<p>Five sessions × two hours = 10 hours. Build a thin vertical slice and
a credible FDE demonstration. Do not attempt a production-ready product
or every integration.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Day (2 h)** | **Work** | **Concrete output** |
|----|----|----|
| Mon 7 Dec | Lock one workflow and target persona. Write one-page PRD, user story, event states and exact output schema. Try to complete 1–2 short supplier/accountant conversations if possible. | Problem statement, workflow diagram, acceptance criteria, interview notes / assumptions list. |
| Tue 8 Dec | Create 8–12 synthetic document packs and expected-answer JSON. Include clean, mismatch, missing-doc, partial payment and ambiguous cases. | Golden dataset, fixture generator or manually authored fixtures, test-case matrix. |
| Wed 9 Dec | Build file upload + text extraction/OCR + structured extraction endpoint. Persist the case and source references. | A user can upload one case and see extracted PO/invoice/delivery/email fields. |
| Thu 10 Dec | Implement deterministic matching and exception logic; use LLM to explain only the detected issue and draft a safe follow-up. Add approve/copy action, no auto-send. | End-to-end resolution workflow on at least 3 cases. |
| Fri 11 Dec | Run evals across all fixtures; fix obvious failures; capture demo; write README, architecture, limitations, next steps and mentor presentation. | Working demo, test report, sample case, architecture diagram and FDE project narrative. |

## **14.1 Definition of done for Friday**

- Upload four file types or equivalent text fixtures and create a case
  ID.

- Extract key identifiers, dates, quantities, prices and totals into
  structured JSON with source references.

- Compare at least PO vs invoice and invoice vs delivery/receipt
  evidence using deterministic code.

- Show one or more exceptions with evidence and uncertainty; do not
  pretend to know hidden buyer status.

- Generate one contextual follow-up draft; require explicit human
  approval before any external action.

- Run the golden test set and present errors honestly.

- Have a 3–5 minute demo flow and README explaining problem, customer,
  data, architecture, evaluations, limitations and next validation step.

# **15. AIDLC and FDE practices to demonstrate**

Use AI Development Lifecycle as a disciplined engineering loop, not as
“ask an AI coding agent to build the app”. The project should show
problem understanding, controlled context, testable requirements,
evaluation and human oversight.

| **AIDLC stage** | **What you do for DueFlow** | **Artefact to show mentor** |
|----|----|----|
| 1\. Discover / understand | Interview supplier/accounts users and accountant; observe current invoice chase; distinguish contractual delay from operational acceptance delay. | Problem brief, stakeholder map, current-state workflow, evidence vs assumptions. |
| 2\. Define / specify | Define one persona, one invoice workflow, input schema, state machine, acceptance criteria and non-goals. | PRD, user stories, data contract, state-transition diagram. |
| 3\. Context / design | Provide coding AI with domain glossary, sample docs, API schema, guardrails, architecture and repo conventions. | Context pack and architecture decision notes. |
| 4\. Build / integrate | Generate small units; review diffs; keep extraction, validation and LLM drafting separate; commit working increments. | Working vertical slice and commits. |
| 5\. Evaluate / test | Run golden fixtures, unit tests, schema tests, adversarial cases and human review. | Eval report: field accuracy, match outcomes, exception precision, evidence coverage, cost/latency. |
| 6\. Human review / safety | Approval gates for sending, uncertain financial fields and sensitive actions; logs and traceable source evidence. | Approval UI, audit trail and safety test cases. |
| 7\. Deploy / monitor / learn | Deploy demo; record failed cases, token cost, latency, user corrections and time saved; update prompts/rules through regression tests. | Demo URL/video, README, monitoring plan, next experiment. |

## **15.1 Suggested repo structure**

> /app  
> /api \# FastAPI routes  
> /domain \# invoice case models and state transitions  
> /extraction \# OCR + structured document extraction  
> /validation \# deterministic PO/invoice/receipt checks  
> /resolution \# evidence-grounded explanation + draft  
> /integrations \# later: Tally/email/GST adapters  
> /evals \# golden cases, expected outputs, scoring  
> /prompts \# versioned prompt templates  
> /data  
> /fixtures \# synthetic document packs only  
> /tests \# unit + integration tests  
> README.md

# **16. How to measure whether it works**

| **Metric** | **What it measures** | **How to measure in prototype/pilot** |
|----|----|----|
| Critical-field extraction accuracy | Can the system read important financial/document fields? | Exact match on invoice number, PO number, dates, GSTIN, line-item quantity, unit price and total against labels. |
| Exception precision / recall | Does it flag real mismatches without noisy false alarms? | Compare identified exceptions with manually labelled expected outcomes. |
| Evidence coverage | Can users verify why the system reached its conclusion? | Every exception assertion must link to a source document/page/line/email; count unsupported claims. |
| Time to diagnose an exception | Does it reduce manual investigation work? | Time a human takes using current method vs DueFlow on same case. |
| Draft acceptance / edit rate | Are recommended next steps useful and appropriately toned? | Track accepted, heavily edited and rejected drafts; collect reason. |
| Submission-to-acceptance time | Does the workflow improve business outcomes? | Track dates for permissioned real cases over time; do not claim causation from a tiny sample. |
| Cost per processed case | Can the workflow be commercially viable? | Log OCR/LLM/tool costs and human review minutes per case. |

Suggested demo quality gates (internal targets, not external industry
standards): 95% exact accuracy on clean critical fields; at least 90%
precision on the curated exception test set; 100% source references for
factual exception claims; zero automatic outbound messages; and explicit
abstention for incomplete or contradictory evidence.

## **16.1 Customer discovery questions**

1.  Walk me through the last invoice that got stuck before acceptance.
    Can you show me the anonymised PO, invoice, delivery evidence and
    buyer response?

2.  How many PO-backed invoices do you submit in a normal month, and to
    how many enterprise buyers?

3.  How do you currently know that the buyer received the invoice and
    recorded the goods receipt?

4.  What are the top three reasons invoices are rejected, held or sent
    back?

5.  Who finds the problem and how long does it take to resolve one case?

6.  Which systems do you use today: Tally, Busy, Excel, email, WhatsApp,
    buyer portal, ERP?

7.  What information can you export or forward without asking the buyer?

8.  How often is the delay caused by long agreed payment terms versus an
    operational blocker?

9.  What does an unresolved invoice cost you in time, borrowing or lost
    capacity?

10. What have you already tried or paid for? Why did it not solve the
    problem?

11. Would you permit a small pilot on anonymised documents? Who would
    approve it?

12. Who would pay if the workflow saved time: owner, accounts team, CA
    or another party? What evidence would justify payment?

# **17. Go / no-go criteria and final recommendation**

| **Continue if…** | **Stop or pivot if…** |
|----|----|
| At least 5 suppliers describe recurring pre-acceptance blockers in a similar workflow. | Most delays are simply long agreed payment terms or buyer cash shortage, with no operational exception to resolve. |
| At least 3 suppliers provide permissioned, anonymised examples and let you test the workflow. | Suppliers refuse to share any evidence and cannot describe a repeatable case. |
| The prototype identifies a real blocker and saves measurable diagnosis/preparation time. | It mostly repeats fields already visible in Tally/Busy/CredFlow or produces generic reminders. |
| At least 2 suppliers or a CA-led pilot show willingness to pay after seeing results. | Everyone likes the demo but nobody owns the budget or agrees to a paid next step. |
| A buyer-side status can be evidenced or safely marked unknown. | The product depends on scraping buyer portals or pretending to have status access it does not have. |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>FINAL RECOMMENDATION</strong></p>
<p>Proceed with the Friday prototype under the working name DueFlow.
Position it as “invoice exception resolution for PO-based industrial
suppliers”. Treat CA firms as an acquisition/onboarding channel, not the
sole customer. Keep legal recovery and financing as integrations or
later workflow modules. Validate with real supplier cases before
investing in a full platform.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **18. Sources and research notes**

Research checked on 6 December 2026. This is a product/business research
brief, not legal, financial or regulatory advice. Online product pages
reflect publicly marketed capabilities and may not show every enterprise
feature.

**\[1\] Micro, Small and Medium Enterprises Development Act, 2006.**
India Code, Government of India \| Current consolidated source used for
Sections 2(b), 15, 16 and 18

> [<u>https://www.indiacode.nic.in/bitstream/123456789/19412/1/msme_act_2006.pdf</u>](https://www.indiacode.nic.in/bitstream/123456789/19412/1/msme_act_2006.pdf)
>
> *Read the acceptance/deemed acceptance definition and delayed-payment
> provisions; confirm amendments and commencement status with counsel.*

**\[2\] M/s Silpi Industries v. Kerala State Road Transport Corporation,
Civil Appeal Nos. 1570–1578 of 2021.** Supreme Court of India \| 29 June
2021

> [<u>https://api.sci.gov.in/supremecourt/2017/36008/36008_2017_35_1501_28105_Judgement_29-Jun-2021.pdf</u>](https://api.sci.gov.in/supremecourt/2017/36008/36008_2017_35_1501_28105_Judgement_29-Jun-2021.pdf)
>
> *Registration-timing issue; pre-dates the 2026 amendment. Do not
> encode as an unqualified current legal rule without review.*

**\[3\] Annual Report 2025–26, section 1.7.1: MSME Samadhaan.** Ministry
of MSME, Government of India \| 2025–26; figures through 31 December
2025

> [<u>https://www.msme.gov.in/static/uploads/2026/05/1bfda06b460e72543530b40817573495.pdf</u>](https://www.msme.gov.in/static/uploads/2026/05/1bfda06b460e72543530b40817573495.pdf)
>
> *Official application, claim amount, mutual settlement and disposal
> figures.*

**\[4\] Guidelines on MSE Scheme on Online Dispute Resolution for
Delayed Payments.** Ministry of MSME / RAMP \| 2025 scheme guidelines

> [<u>https://ramp.msme.gov.in/ramp/pdf-documents/scheme-guidelines/odr-guidelines.pdf</u>](https://ramp.msme.gov.in/ramp/pdf-documents/scheme-guidelines/odr-guidelines.pdf)
>
> *Documents ODR guided pathway, negotiation, mediation, e-filing,
> document/case management, alerts and legal helpdesk.*

**\[5\] CredFlow / CredFloat – Accounts Receivable.** CredFlow /
CredFloat \| Accessed 6 December 2026

> [<u>https://credfloat.in/accounts-receivable</u>](https://credfloat.in/accounts-receivable)
>
> *Vendor-described Tally sync, ageing, DSO, risk scoring, automated
> follow-up and AI risk signals. Vendor claims are not independent audit
> results.*

**\[6\] Invoice Reminders.** Zoho Books India Help \| Accessed 6
December 2026

> [<u>https://www.zoho.com/in/books/kb/payments/invoice-reminders.html</u>](https://www.zoho.com/in/books/kb/payments/invoice-reminders.html)
>
> *Official documentation for manual and automated reminders; up to 30
> automated reminders described.*

**\[7\] Integration using XML.** TallyHelp / Tally Solutions \| Updated
25 August 2025

> [<u>https://help.tallysolutions.com/xml-integration/</u>](https://help.tallysolutions.com/xml-integration/)
>
> *Official XML over HTTP interface and import/export integration
> documentation.*

**\[8\] RBI (Trade Receivables Discounting System) Directions, 2026 and
FAQ.** Reserve Bank of India \| Directions dated 23 June 2026

> [<u>https://www.rbi.org.in/scripts/BS_ViewMasDirections.aspx?id=13526</u>](https://www.rbi.org.in/scripts/BS_ViewMasDirections.aspx?id=13526)
>
> *TReDS participants, accepted factoring units, bidding, discounting,
> settlement and buyer obligation after acceptance.*

**\[9\] E-invoicing and API specifications.** GSTN / Goods and Services
Tax Network \| Accessed 6 December 2026

> [<u>https://www.gstn.org.in/e-invoicing</u>](https://www.gstn.org.in/e-invoicing)
>
> *API integration and sandbox references; real taxpayer access is
> authenticated, not public bulk invoice data.*

**\[10\] MSMED (Amendment) Bill / Act 2026 – official Ministry
summary.** Press Information Bureau, Ministry of MSME \| 7 August 2026

> [<u>https://www.pib.gov.in/PressReleasePage.aspx?PRID=2296358&lang=1&reg=3</u>](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2296358&lang=1&reg=3)
>
> *Summary of 2026 amendment including CPSE TReDS routing, faster
> dispute resolution and recovery provisions. Commencement is staggered;
> verify exact provisions/date.*

**\[11\] Government mandates TReDS for settlement of MSME invoices by
CPSEs.** Press Information Bureau, Ministry of MSME \| 10 July 2026

> [<u>https://www.pib.gov.in/PressReleasePage.aspx?PRID=2283195&lang=1&reg=48</u>](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2283195&lang=1&reg=48)
>
> *Government announcement of 30 June 2026 notification requiring
> operating CPSEs to route MSME invoice settlement through
> RBI-authorised TReDS platforms.*

**\[12\] Current rates – Bank Rate.** Reserve Bank of India \| Rate
page; snapshot as of 4 December 2026 in search result

> [<u>https://www.rbi.org.in/home.aspx</u>](https://www.rbi.org.in/home.aspx)
>
> *Section 16 interest uses three times the RBI Bank Rate with monthly
> rests; store dated rate history, never a fixed annual percentage.*

# **Appendix: mentor-ready 30-second pitch**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>PITCH</strong></p>
<p>Small industrial suppliers can see an unpaid invoice in their ledger,
but they often cannot quickly tell why a buyer has not accepted it.
DueFlow takes the PO, invoice, delivery evidence and buyer
communication, identifies discrepancies with source evidence, and
prepares the next action for human approval. It works alongside Tally
and buyer systems; it does not replace accounting, provide credit, or
make legal decisions. We are validating whether this pre-acceptance
workflow saves enough time to justify paying for it.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

**The Friday demo should show one real-looking exception being found and
resolved, followed by a short evaluation report. That is stronger than a
broad AI dashboard with many unfinished features.**
