# PART 2

Part 1 established that there might be a good reason to give more discounts and to speed up quotes. This is a proposal on validating this.

## The monthly run

```mermaid
flowchart LR
    SAP & SF[Salesforce] & PLM & SHIP[Ship registry] --> P[Data platform<br/>mapping + cleaning]
    P --> C[Data checks]
    C --> FIT[Monthly refit<br/>settled quotes only]
    C --> NEW[This month's quotes]
    FIT & NEW --> OUT[Per office:<br/>Where we lost money<br/>quotes to chase]
```

Same code as Part 1, reading platform tables instead of CSVs.

- **Refit** each month on quotes older than 66 days, last 24 months rolling window
- **Score** new quotes daily. Each office gets a list of open quotes to follow up. Until the price test is done, the list only flags response time and follow-ups. Price is shown, not recommended.
- **Back-check** 66 days after quotes go out: predicted vs actual won share, per office
- **Recommendation report** monthly. Each office gets the EUR each belief cost it. An LLM writes each office's summary from evidence, and suggests actions from a fixed list: chase a slow quote, follow up an open one, review an account. For the first 3 months a person reads the report before sending

**Won** = the quote line has an SAP sales order. Sales owns the rule and can suggest a different rule for "won". This is tied to the report and the used model.

## Checks before publishing

If a check fails, the report isn't updated and an alert is raised. Smaller issues go out as a warning on the page. The data platform team runs the pipeline and the checks.

Blocking:
- A join rate drops more than 5 points from last month
- SAP wins agree with Salesforce on less than 95%
- One creation date has over 5 times the normal daily count

Warn:
- Row count differs from last month by over 20%
- An office has too few settled quotes
- Back-check is off by more than 5 points - flag for review

## Data integrity

Joins use a free-typed text. To avoid data mismatch, this could be fixed with an automated validation check on data entry

| Key | Today | Fix |
| --- | --- | --- |
| SAP customer id | 92% exact name match | Customer id on the quote |
| SAP quote number in Salesforce | 74% match as typed | Salesforce field that picks the quote |
| Current PLM number | 4.8% of lines on a superseded number | Map to the replacing part |

| Missing | Source |
| --- | --- |
| Stock at quote date | Daily snapshot job in the data platform |
| Who handled it | The SAP user who created the quote |
| Cost per part | SAP part master |

Lead time and request date (43% today) would need sales to start recording them.

## Steps

1. Platform access to SAP, Salesforce and PLM. Mapping tables with owners and data integrity
2. Run live for M01 (48% of lines). This validates that live reports don't diverge from the aggregated historical data and finds any issues with the produced reports
3. Expand to eight offices
4. Price test in one office

## Risks

- Small offices have few quotes a month: about 7 at M07 and 10 at M05, against 150 at M01 - use a rolling 12 months
- Salesforce is typed by hand. Used for loss reasons only.
- The model can drift with seasonality or customer behaviour. The back-check catches it.
- The EUR figures assume the drivers cause the losses. A price test in one office would check that for price and discount.
- Once speed is measured, reps may backdate request dates. The system should stamp the date when the request arrives.
- The SAP user is personal performance data. Reporting on individuals needs HR and works council agreement first.
