# Data guide

> **This is dummy data, made up for this assignment. It is not MacGregor data: every company, person, ship and number in it is invented.**

The data is nine raw CSV files in `csv/` (UTF-8, comma-separated, with a header row), one per table. The dummy extracts are dated **15 Nov 2026** and cover quotes created from January 2023 to October 2026.

## Our systems

Like most large companies, we don't keep this data in one place. Each system has its own job, its own IDs and its own owners. The files were taken from each system separately, the way you would get them from four different teams.

| System | What it is for | Files |
|---|---|---|
| **SAP** (ERP) | The commercial record: customers, quotes, orders, prices and stock. Whatever is invoiced comes from here. | `sap_quote_lines`, `customers`, `stock`, `plants`, `account_classification` |
| **Salesforce** (CRM) | What the sales team does: accounts, opportunities, how far a deal has come and why it was lost. Salespeople keep it up to date by hand. | `salesforce_opportunities`, `crm_accounts` |
| **PLM** | The engineering record of our parts: part numbers, families and which part replaces which. | `plm_parts` |
| **Ship registry** | Outside data about the ships: type, size, age and who manages them. | `vessels` |

## How the files connect

```
SAP                                    Salesforce
sap_quote_lines ──sap_quote_reference──> salesforce_opportunities ──sf_account_id──> crm_accounts
     │  ──customer_name──> customers <──────────── sap_customer_id ──────────────────┘
     │                         └──sap_customer_id──> account_classification
     │  ──material_number + plant──> stock
     │  ──plant──> plants
     │                                 PLM
     │  ──material_number──> plm_parts (part_number, superseded_by)
     │                                 Ship registry
     └──imo_number──> vessels
```

## sap_quote_lines.csv: SAP quote lines, one row per line (74,329 rows)

A quote (`quotation_number`) has one or more lines. A quote-level field, such as the customer or plant, repeats on every line of the quote. The quote's status in Salesforce is not in this file: see `salesforce_opportunities`.

| Column | Meaning |
|---|---|
| `quotation_number` | SAP quote number |
| `line_item` | Line number within the quote (10, 20, 30, …) |
| `creation_date` | Date the quote was created in SAP |
| `valid_to` | Last day the offer is valid |
| `customer_name` | Customer the quote was sent to, as written on the quote |
| `imo_number` | The ship the parts are for (IMO number) |
| `material_number`, `material_description` | The part, by its number at the time of the quote. `FREIGHT`, `HANDLING` and `DOC` are charges, not parts |
| `quantity` | Quantity quoted |
| `net_price_eur` | Our net price per unit, in EUR |
| `net_value_eur` | Net value of the line (price × quantity), in EUR |
| `list_price_eur` | The part's list price per unit, where one exists |
| `open_flag` | `Open` or `Closed` |
| `rejection_reason` | Rejection code on the line, e.g. `R01 Price` |
| `plant` | The sales office that made the quote |
| `sales_group` | The team within the sales office |
| `service_package` | Product line: spare parts, express spare parts, service package or compressors |
| `customer_request_date` | When the customer asked for the quote, where it was logged |
| `sales_order_number`, `sales_order_date`, `sales_order_value_eur` | Filled when the line became an order |

## customers.csv: SAP customer master (240 rows)

| Column | Meaning |
|---|---|
| `sap_customer_id` | SAP customer number |
| `customer_name` | Name in SAP |
| `country` | Country |
| `account_group` | Ship owner, ship manager, shipyard or distributor |

## account_classification.csv: key-account classification (151 rows)

Only classified accounts are listed. A customer that is not here is unclassified.

| Column | Meaning |
|---|---|
| `sap_customer_id` | SAP customer number |
| `account_name` | Account name |
| `customer_classification` | `1 - Key account`, `2 - Growth account`, `3 - Regular account` or `4 - Other account` |
| `top_parent_account` | The group the customer belongs to |
| `key_account_manager` | The account manager for the group |

## salesforce_opportunities.csv: Salesforce opportunities (15,488 rows)

An opportunity is the sales team's record of a possible deal. Most SAP quotes have one.

| Column | Meaning |
|---|---|
| `opportunity_id` | Salesforce opportunity ID |
| `opportunity_name` | Name the salesperson gave it |
| `sf_account_id` | The Salesforce account (see `crm_accounts`) |
| `stage` | Where the deal stands, e.g. `Quoted`, `Follow-up`, `Won`, `Lost` |
| `loss_reason` | Loss reason, picked by the salesperson |
| `created_date`, `close_date` | When the opportunity was created and closed |
| `amount_eur` | Expected value, entered by the salesperson |
| `sap_quote_reference` | The SAP quote number, typed in by the salesperson |

## crm_accounts.csv: Salesforce accounts (285 rows)

| Column | Meaning |
|---|---|
| `sf_account_id` | Salesforce account ID |
| `account_name` | Name in Salesforce |
| `billing_country` | Country |
| `sap_customer_id` | The SAP customer number, where the account has been linked to SAP |

## plm_parts.csv: PLM part master (4,326 rows)

| Column | Meaning |
|---|---|
| `part_number` | Part number (the same number as `material_number` in SAP) |
| `description` | Part description |
| `part_family` | Hydraulics, electrical, seals & gaskets, structural, wear parts or compressor parts |
| `product_line` | Cargo handling or compressors |
| `lifecycle_status` | `Released` (in use) or `Superseded` (replaced by another part) |
| `superseded_by` | The part number that replaced it |
| `status_date` | Date of the last status change |

## vessels.csv: ship registry (1,376 rows)

| Column | Meaning |
|---|---|
| `imo_number` | IMO number |
| `vessel_name` | Ship name |
| `ship_type`, `ship_type_detail` | Ship type, at two levels of detail |
| `build_year` | Year the ship was built |
| `deadweight_t` | Deadweight in tonnes |
| `ship_manager` | Company that manages the ship |

## stock.csv: SAP unrestricted stock per part and sales office (25,361 rows)

| Column | Meaning |
|---|---|
| `material_number` | The part |
| `plant` | The sales office's warehouse |
| `unrestricted_qty` | Quantity in stock |
| `snapshot_date` | The date of the stock figure |

## plants.csv: sales offices (8 rows)

`plant`: the code. `plant_name`: the office.

## hypotheses.csv

The 16 beliefs, written the way the sales organisation wrote them.
