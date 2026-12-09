# Raw data findings

Reproduce with `uv run eda/profile_tables.py` and `uv run eda/data_quality.py`.

Numbers are on the raw files. The report drops recent quotes, charge lines and the 2025-09-12 bulk dates, so a few shares differ there: request date on 43% of quotes, list price on 25% of part lines.

## Shape

| Table | Rows | Grain / notes |
|---|---|---|
| sap_quote_lines | 74,329 | 15,000 quotes, 2023-01-01 → 2026-10-31. 5 lines per quote on average (median 4, max 37) |
| salesforce_opportunities | 15,488 | 11 stages, 10 loss reasons |
| crm_accounts | 285 | 27% not linked to SAP |
| customers | 240 | 129 ship owners, 83 managers, 15 distributors, 13 yards |
| account_classification | 151 | 24 key, 41 growth, 68 regular, 18 other. 11 KAMs |
| plm_parts | 4,326 | 326 superseded, all with a valid successor |
| stock | 25,361 | one snapshot only: 2026-11-15 |
| vessels | 1,376 | all quote IMOs resolve |
| plants | 8 | M01 Europe North makes 48% of lines. M07 is the compressor centre |

Quotes by service package: spare parts 38%, compressors 23%, express spares 20%, service package 19%. `service_package = Compressors` matches PLM `product_line = Compressors` exactly.

## Joins

| Join | Coverage | Fix |
|---|---|---|
| quote `customer_name` → customers | 92.3% exact, 96.9% after lowercase/trim | rest are suffix variants (`AS` vs `A/S`, `LIMITED.`): normalised name, then the ship's manager. 1 quote left unmatched |
| SF `sap_quote_reference` → quote | 73.5% raw, 79.9% after extracting the 8-digit number | refs like `Q-21117974`, `SAP 21100504`, `21114733 rev 2` |
| quotes with ≥1 opportunity | 81.5% (12,228) | 144 quotes have two opportunities (duplicates, often Lost/Won pairs) |
| crm_accounts → customers | 72.6% linked | 4 SAP ids on two CRM accounts each |
| material → PLM | 100% | 4.8% of part lines quoted on a superseded number |
| (material, plant) → stock | 77.3% | missing row presumably = never stocked |
| imo → vessels | 100% of filled | 3% of lines blank IMO, mostly one blank line inside a quote that has an IMO |

## Data quality issues

1. **60 exact duplicate quote lines.** Drop.
2. **`net_value_eur` missing on 17.9% of lines.** Where present it equals price × quantity on every row, so recompute.
3. **Bulk date on 663 quotes (4.4%): `creation_date = 2025-09-12`.** Causes every timing anomaly: valid_to before creation (641 quotes), orders before the quote (251 quotes), response times over a year (175). Looks like a migration overwrite. Treat creation date as unknown for these.
4. **`customer_request_date` logged on 45% of quotes only.** Median response 3 days (p95 15) once bad dates are out. Same rate across plants, so no office bias.
5. **List price on 23% of lines, and net is above list on 55% of them** (median "discount" −1.4%). List price is fixed per part and sits at about the median net price, so discount from list measures the same thing as price vs median (H1).
6. **No lead-time field.** Only stated reasons (`R02 Lead time`, SF `Lead time`).
7. **Stock is a 2026-11-15 snapshot.** It says nothing about availability when a 2023 quote went out.
8. **No salesperson field.** `sales_group` has 2 teams per plant and is per line (two groups inside 71% of quotes). Only proxies for "who": team, KAM (classified accounts only).
9. **Loss reasons are thin.** Of 8,176 SF losses, 34% are `Not specified` and 12% empty. SAP line rejection codes are more complete.
10. 50 opportunities close before they are created. 11 created in 2022.
11. PLM descriptions: 752 have trailing whitespace.

## Outcome: what counts as won

SAP is consistent at line level. A line has either a sales order or a rejection code or neither, never both:

| Line status | Lines | Share |
|---|---|---|
| ordered | 22,191 | 29.9% |
| rejected (R01 price 9,867 · R02 lead time 6,797 · R04 expired 5,912 · R03 competitor 2,962 · R05 not needed 777) | 26,315 | 35.4% |
| no order, no code (1,633 still open, all from 2026) | 25,823 | 34.7% |

Order value is 95–100% of the quoted value, so some negotiation happens after the quote. Order number is always `3` + quote number.

Per quote: 3,705 fully ordered, 1,630 partly ordered, 9,665 not ordered → **35.6% of quotes win something**.

SF stage vs SAP, for quotes with one opportunity:

- Won / Order received / Billed (4,386) → SAP order on 97.4%. 112 SF wins have no SAP order.
- Lost (6,302) → no SAP order on 99.1%. 56 have an order.
- 20% of opportunities have no SAP reference (incl. Lead/Qualifying that never became quotes).

**Decision:** outcome from SAP (order present = won, at line and quote level). SF stage and loss reason only as context. SF amount matches SAP value (median ratio 1.00), so it adds nothing.

## What this means for the hypotheses (first read)

- Measurable directly from SAP: H6 lines, H8 value, H11/H13 package, H4/H9 customer history, H5 part family (PLM), H12 interactions.
- Measurable with caveats: H1 (price vs our median for the part), H2 (list price on 25% of part lines), H3 (45% of quotes have a request date), H10 (team/KAM, not person).
- Weak: H7 (we have what we quoted, not what the customer asked for), H14 (stock snapshot is from after the quotes), H15 (stated reasons only).
- H16: 35% of lines end with no order and no code, plus SF `Budget enquiry only`, `No quote requested`, `Duplicate`, `Withdrawn`, `Dormant`.
