"""What the page says about each hypothesis, in the original order.

Verdicts and sentences are written by hand from data/evidence.json. report.py refuses to build
if a number in the text or check can't be found in that hypothesis's evidence.

chart: which evidence table to draw as columns. "values" are the columns per group (more than
one needs a "legend", the last is the main series), "x" names the groups, "y" the measure,
"units" sets the format per column (share, count, eur100), "labels" renames groups, "drop" removes them, "pivot" splits "M01-A" into group M01, series A,
"highlight" mutes every other group.
"""

TRUE, FALSE, POSSIBLE = "True", "False", "Possible"
VERDICTS = [TRUE, FALSE, POSSIBLE]

SUMMARY = "Analysis supports faster quotes. Chasing more discounts could also increase revenue, though more data and tests are necessary."

ESTIMATE = "Won share, model estimate"
LINES_ORDERED = "Share of part lines ordered"

FINDINGS = [
    {
        "id": "H1",
        "short": "Prices too high",
        "verdict": TRUE,
        "text": [
            "Won share falls from 44% to 25% as our price goes from 10% below our median for the part to 10% above."
        ],
        "check": "Same in every office, part family and account class.",
        "chart": {
            "source": "all else equal (quote level)",
            "values": ["all else equal"],
            "y": ESTIMATE,
            "x": "Our price vs our median price for the part",
            "labels": {
                "≥10% below median": "≤ −10%",
                "3-10% below": "−10 to −3%",
                "within 3%": "±3%",
                "3-10% above": "+3 to +10%",
                "≥10% above": "> +10%",
            },
        },
    },
    {
        "id": "H2",
        "short": "Not enough discount",
        "verdict": TRUE,
        "text": [
            "List price is the standard price for a part. A discount means pricing below list.",
            "We have no part costs, so we can't say if discounts are profitable.",
        ],
        "check": "Lines with a list price only: 25% of all lines. They are ordered as often as the rest (31% vs 30%) and come from the same offices and product lines. Holds in both product lines.",
        "chart": {
            "source": "table",
            "values": ["rate", "revenue per list euro"],
            "legend": ["Lines ordered", "Average revenue per part listed at €100"],
            "units": ["share", "eur100"],
            "y": "Per part line quoted",
            "x": "Discount from list price",
            "labels": {
                "above list": "Above list",
                "0-5% below list": "0–5%",
                "5-10% below": "5–10%",
                "10-15% below": "10–15%",
                "≥15% below": "> 15%",
            },
        },
    },
    {
        "id": "H3",
        "short": "Quotes too late",
        "verdict": TRUE,
        "text": ["Won share falls from 36% at 0–1 days to 18% at 11+ days."],
        "check": "Few quotes are slow: 13% take 6–10 days, 3% take 11+. Request date logged on 43% of quotes.",
        "chart": {
            "source": "all else equal",
            "values": ["all else equal"],
            "y": ESTIMATE,
            "x": "Days from customer request to quote",
            "drop": ["not logged"],
            "labels": {"0-1 days": "0–1"},
        },
    },
    {
        "id": "H4",
        "short": "Customers favour others",
        "verdict": POSSIBLE,
        "text": [
            "We have no data on other suppliers.",
            "Some truth to it: with price, lines and response time equal, 26 of 220 customers are won under 20% (p < 0.001).",
        ],
        "chart": {
            "source": "table",
            "values": ["customers"],
            "unit": "count",
            "y": "Customers with 20+ quotes",
            "x": "Customer's won share, model estimate",
        },
    },
    {
        "id": "H5",
        "short": "Some parts easier for others",
        "verdict": POSSIBLE,
        "text": [
            "Compressor parts are ordered on 24% of lines, other part families on 32–33%.",
            "We have no data on other suppliers, so we can't say why.",
        ],
        "chart": {
            "source": "table",
            "values": ["rate"],
            "y": LINES_ORDERED,
            "x": "Part family",
            "highlight": ["Compressor parts"],
        },
    },
    {
        "id": "H6",
        "short": "Many lines",
        "verdict": TRUE,
        "text": ["Won share falls from 39% with 1 line to 25% with 11+ lines."],
        "check": "Holds in the model, with quote value included.",
        "chart": {
            "source": "all else equal",
            "values": ["all else equal"],
            "y": ESTIMATE,
            "x": "Part lines in the quote",
        },
    },
    {
        "id": "H7",
        "short": "Whole ship not covered",
        "verdict": POSSIBLE,
        "text": [
            "Not testable.",
            "The data records what we quoted, not what the customer asked for that we don't supply.",
        ],
    },
    {
        "id": "H8",
        "short": "Big quotes",
        "verdict": FALSE,
        "text": [
            "Actual: the top 20% by value wins 28%, the bottom 20% wins 39%.",
            "Model estimate: every group wins 33–34%. Line count, not value, explains the drop.",
        ],
        "chart": {
            "source": "all else equal",
            "values": ["raw", "all else equal"],
            "legend": ["Actual", "Model estimate"],
            "y": "Won share",
            "x": "Quote value, 5 equal groups",
            "labels": {
                "lowest 20%": "Lowest 20%",
                "20-40%": "20–40%",
                "40-60%": "40–60%",
                "60-80%": "60–80%",
                "top 20%": "Top 20%",
            },
        },
    },
    {
        "id": "H9",
        "short": "Customers who know us",
        "verdict": TRUE,
        "text": ["Won share rises from 30% with no earlier orders to 37–38% with 21+."],
        "check": "By account class: key accounts 43%, unclassified 30%.",
        "chart": {
            "source": "all else equal: history",
            "values": ["all else equal"],
            "y": ESTIMATE,
            "x": "Customer's orders before the quote",
            "drop": ["unknown"],
            "labels": {"no orders": "0"},
        },
    },
    {
        "id": "H10",
        "short": "Who handles it",
        "verdict": POSSIBLE,
        "text": [
            "The two teams in each office win the same (p = 0.28).",
            "Knowing how the teams split the work would help answer it.",
        ],
        "check": "No salesperson field, so the sales team is the closest measure. Key account managers can't be separated from their fixed set of customers.",
        "chart": {
            "source": "all else equal: team",
            "values": ["all else equal"],
            "pivot": True,
            "legend": ["Team A", "Team B"],
            "y": ESTIMATE,
            "x": "Office",
        },
    },
    {
        "id": "H11",
        "short": "Product lines",
        "verdict": TRUE,
        "text": ["Compressors 26%, cargo handling 36%."],
        "check": "Same gap in every office.",
        "chart": {
            "source": "table",
            "values": ["rate"],
            "y": "Won share",
            "x": "Product line",
        },
    },
    {
        "id": "H12",
        "short": "Several things at once",
        "verdict": TRUE,
        "text": [
            "Top 20% by value alone: 38%, same as none (37%). Add 7+ lines: 27%. Add response over 5 days: 20%.",
            "No extra penalty: the single effects add up to 19%.",
        ],
        "check": "Order follows the belief's example: a large, complex quote that is also late. Quotes with a logged request date only.",
        "chart": {
            "source": "one factor at a time",
            "values": ["observed"],
            "y": "Won share",
            "x": "Factors added one at a time",
            "labels": {
                "none": "None",
                "large": "Top 20% value",
                "large + many lines": "+ 7+ lines",
                "large + many lines + late": "+ over 5 days",
            },
        },
    },
    {
        "id": "H13",
        "short": "Packaging",
        "verdict": FALSE,
        "text": ["Express, standard and package offers each win 36%."],
        "check": "Compressor quotes have their own label in SAP and are left out (H11).",
        "chart": {
            "source": "table",
            "values": ["rate"],
            "y": "Won share",
            "x": "How the offer is packaged",
            "drop": ["Compressors"],
            "labels": {
                "Express spares": "Express",
                "Service package": "Package",
                "Spare parts": "Standard",
            },
        },
    },
    {
        "id": "H14",
        "short": "Bought-in parts",
        "verdict": POSSIBLE,
        "text": [
            "We only have stock on 15 Nov 2026, after all the quotes, so we can't tell whether a part was in stock when it was quoted. The data also doesn't say which parts are bought in.",
            "Saving a stock snapshot every month would answer it.",
        ],
    },
    {
        "id": "H15",
        "short": "Long lead times",
        "verdict": POSSIBLE,
        "text": [
            "These are reasons reps pick by hand. No system records lead times, so we can't check them.",
            "Recording the promised delivery date on each quote would answer it.",
        ],
        "chart": {
            "source": "table",
            "values": ["share of rejected lines"],
            "y": "Share of rejected lines",
            "x": "Reason the rep entered in SAP",
            "highlight": ["Lead time"],
            "labels": {
                "R01 Price": "Price",
                "R02 Lead time": "Lead time",
                "R03 Competitor chosen": "Competitor",
                "R04 Offer expired": "Offer expired",
                "R05 Not needed": "Not needed",
            },
        },
    },
    {
        "id": "H16",
        "short": "Not real deals",
        "verdict": POSSIBLE,
        "text": [
            "These are reasons reps pick by hand. No system records whether a request was a real deal, so we can't check them.",
        ],
        "check": "No reason: no opportunity, or the loss reason is blank or Not specified.",
        "chart": {
            "source": "table",
            "values": ["share"],
            "y": "Share of lost quotes",
            "x": "Salesforce reason",
            "highlight": ["Budget enquiry", "Withdrawn or dormant"],
            "labels": {"Budget enquiry only": "Budget enquiry"},
        },
    },
]
