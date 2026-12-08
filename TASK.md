# Home assignment: Why do we win or lose quotes?

## Background

MacGregor sells spare parts and service for cargo-handling equipment on ships (hatch covers, cranes, RoRo ramps, compressors and more). Every month our sales offices send thousands of quotes to ship owners and ship managers. Some are won, many are lost, and many are never answered at all.

## The request

There are two parts. Part 1 is the main work. Part 2 is a short note.

### Part 1: from the sales organisation

*This is how the request reached us:*

> When we talk about lost quotes, everyone has an opinion: our price, how fast we answer, the customer, the product. We have collected the most common ones in a list (`hypotheses.csv`), and we would like to know which of them are actually true.
>
> We have pulled the quote data out of our systems for you. It is what we have; we are not sure how complete or clean it is.
>
> What we need is something our sales managers can open and understand without an analyst next to them. An HTML page or a Claude artifact works for us. It should tell them which beliefs hold up, which don't, and why.
>
> We would like AI to be part of the solution where it makes sense. Managers will act on what it says, though, so they need to be able to trust it.

### Part 2: from Digital Development

> If the sales managers like what you build, we want it running every month for all eight sales offices, on live data instead of an export. Quotes, orders, prices and stock are in SAP. Opportunities and loss reasons are in Salesforce. Part data is in our PLM system. There is also a company data platform. Assume that nobody owns the definition of a won quote yet.
>
> Before we start on that, we would like your view on how to get from your solution to there.

How you go about either part is up to you: language, libraries, method and LLM.

## What to send us

- **The result:** the HTML page, or a link to the artifact.
- **The code:** a zip or a repository link, with a short README on how to run it and the choices you made.
- **A note for Part 2:** at most two pages, or one diagram with notes.
- **A 30-minute walkthrough with us**, where you show the result and we ask questions.

## The data

**This is dummy data, made up for this assignment. It is not MacGregor data: every company, person, ship and number in it is invented.**

It is nine raw CSV files in `csv/`, taken separately from four systems: SAP, Salesforce, our PLM system and a ship registry. `DATA_GUIDE.md` explains what each system holds and describes the files and columns.

## Practical

- **Time:** plan for about one to two days of work in total. Part 2 is a note, not a build: a few hours is enough. We value a clear, honest result over a big one. If you run out of time, say what you would have done.
- **Deadline:** Wednesday 9 December 2026
- **AI tools:** you may use any AI tools, including coding assistants. Tell us in the README which tools you used and for what.
- **Questions:** send them to Daniel Lundberg (daniel.lundberg2@macgregor.com). Asking about something unclear is fine and is not counted against you. Real projects start the same way.

## What we look at

- How you turn an open request into something useful.
- How you handle the data.
- How you use AI.
- How clear and trustworthy the result is for a sales manager.
- How you would run it in a large company with several systems.
- Clean code that we can run ourselves.
- Honesty about what the data can and cannot say.
