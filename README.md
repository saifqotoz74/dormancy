# Dormancy

**Unclaimed property compliance for the finance team that finds out too late.**

Every company holds money that belongs to someone else: uncashed payroll checks, unapplied customer credits, refunds nobody claimed, deposits never returned. Each state sets its own dormancy period, its own filing deadline and its own notice requirement. Get one wrong and the state reports it as a late filing with interest and penalties attached — often years after the controller who owned the process left.

Dormancy ages every held item against the statute of the owner's state, computes the dormancy date, the next filing deadline and the statutory notice window, drafts the owner notice, and exports the filing file per state. Rules are cited to the statute they came from. States it cannot cite are flagged, never guessed.

![Exposure](docs/screenshots/overview.png)

## The evidence this is built on

**Documented, recurring pain from the people who do the work:**
- r/Accounting, September 2026: "Have any of you been assessed late charges for unreported unclaimed property or escheatment?" — the thread is finance staff comparing penalty assessments. https://www.reddit.com/r/Accounting/comments/1wpvegc/have_any_of_you_been_assessed_late_charges_for/
- r/Accounting, May 2025: old outstanding checks sitting in reconciliation, and what happens when they are never escheated. https://www.reddit.com/r/Accounting/comments/1ko3a66/penalties_for_unclaimed_checks/
- r/Payroll, July 2026: how teams handle escheatment of uncashed paychecks going back years. https://www.reddit.com/r/Payroll/comments/1uxb6or/how_are_you_all_handling_escheatment_on_uncashed/
- Baker Tilly, March 2026: late-reporting risk in the 2026 compliance season when "internal administrative capacity and resource availability" do not line up with the deadlines. https://www.bakertilly.com/insights/unclaimed-property-risk-of-late-reporting

**Money is already being spent on the failure mode.** States contract contingent-fee unclaimed property audit firms — Sovos counts 8+ such firms contracted by states — and those contracts are public: Wisconsin's own contract with Kelmar Associates for "unclaimed property auditing, processing, and delivery" runs July 2026 to June 2027 (https://www.revenue.wi.gov/Documents/UCP-AuditContract-Kelmar-Associates-LLC.pdf). A company that misses filings meets an auditor whose fee is a share of what the state recovers.

**The recurrence is structural**, not a bad month: it is an annual obligation per state, with deadlines that genuinely differ. Florida's is 30 April for property that reached dormancy in the prior calendar year; Texas's is 1 November; California runs holders on a cycle keyed to their own fiscal year end. A team with property in twenty states has twenty dates.

## What it does

1. **Import** a held-items file (owner, state, property type, amount, last activity, reference) from any CSV export.
2. **Determine dormancy** per item: the state's period for that property type (California 3 years, 1 year for wages; Texas 3 years; Florida 5 years), applied to the last activity date.
3. **Compute the deadline and the notice window** from the same rule: the filing date for that state, including Florida's one-year lag, and the due-diligence window before it.
4. **Flag what the law does not cover**: items in states without a cited rule are marked `unconfigured` and excluded from filing totals instead of being guessed at.
5. **Draft the statutory notice** for items above the state's threshold, quoting the dormancy date, the report date and the owner's reference.
6. **Export the filing file** per state, plus a filing calendar of every cycle with its item count and total.

![State rules](docs/screenshots/rules.png)

## Run it

```bash
pip install -r requirements.txt
python3 -m dormancy seed      # 160 held items across CA, TX, FL and an unconfigured state
python3 -m dormancy serve     # http://127.0.0.1:8000
```

Other commands: `python3 -m dormancy report` (exposure by state and filing cycles), `python3 -m dormancy naupa --state FL` (filing file to stdout), `python3 -m dormancy import file.csv --holder "Company"`. Tests: `python3 -m pytest -q` — 14 tests covering per-state dormancy, deadline offsets, notice windows and thresholds, unconfigured states, import mapping, letters and exports.

## What actually works

- Dormancy, deadline and notice-window arithmetic per state, with the Florida one-year lag and California's wage period handled as rules rather than hard-coded dates. The tests pin all three states.
- The unconfigured-state path is real: items in New York are counted, shown, and kept out of filing totals.
- Notices are generated from the item's own dates and the state's threshold, and their status (drafted, sent, responded) is tracked.
- Filing export per state and a filing calendar computed from the same rules.

## What does not work, and the honest limits

- **Three states are configured.** California, Texas and Florida, each with a cited source. Twenty more are listed as unconfigured. A production version needs all fifty plus the District of Columbia, with property-type granularity (securities, safe deposit boxes, insurance proceeds, mineral royalties) — that rulebase is the actual product and it does not exist yet.
- **The export is a flat CSV, not the official NAUPA II file format.** States accept NAUPA II; this file is a working paper to build it from, and the README says so rather than implying portal-ready output.
- **Notices are not mailed.** The letter is generated and its status tracked; sending and address hygiene are the customer's mail process.
- **Demo data is synthetic.** 160 items for a fictional logistics company, shaped like a real check register.
- **Statutes change.** The rules were read from the sources above in December 2026 and will drift; the product's maintenance cost is real, which is also why it is defensible.

## Who pays, and what for

- **Buyer:** the controller or AP/finance lead at a mid-market company with high transaction volume — logistics, staffing, healthcare, property management, insurance — where uncashed checks and unapplied credits accumulate faster than anyone tracks them. Second buyer: the CPA firm that files on behalf of many clients.
- **What they pay for today:** either an annual scramble by staff (the Baker Tilly problem), or a specialist service/software subscription, or — worst case — a state audit with a contingent fee.
- **Price:** a per-state annual subscription (roughly the cost of a few hours of a controller's time per state) with a filing-season tier; the honest open question is the exact number, because incumbent list prices are quote-only and I did not verify them, so I am not quoting a figure I cannot source.
- **Market:** unclaimed property is a statutory obligation in every US state, and the states themselves fund recovery through audits. The market is the population of holders, not a consumer niche.

## Why now

States have professionalised recovery: contingent-fee audit firms are contracted at scale, and the audit targets are holders with incomplete filing histories. At the same time the knowledge sits with a shrinking number of finance staff, and remote/hybrid teams no longer have the person who "just knew" that Florida is an April state. A cited, maintained rulebase with an audit trail is more valuable than it was five years ago.

## The hardest part

Not the arithmetic — it is a date plus a period. It is keeping a cited rulebase for fifty jurisdictions and a dozen property types accurate as statutes change, and being right about the edge cases (Florida's lag, California's wage period, Texas's June 30 cut-off). A wrong rule is worse than no tool, which is why this version refuses to compute a state it cannot cite.

## What I would build next

1. All fifty states with a citation per rule, and a diff view when a state amends its statute.
2. Property-type depth: securities, insurance proceeds, safe deposit box contents, payroll-specific rules per state.
3. NAUPA II file generation per state portal, with the validation rules each portal applies.
4. Owner matching and claims: when someone comes back for their money after remittance.
5. Integration with the AP/GL system so the held-item list is not a spreadsheet.

## Layout

```
dormancy/
  rules.py     per-state dormancy, deadlines and notice requirements, each with its source
  engine.py    assessment, import, filing cycles, export
  letters.py   statutory due diligence notice
  api.py       FastAPI app and routes
  web/         single-page UI (no build step)
tests/         14 tests across rules, engine, letters, exports and API
```

## Licence

MIT. Demo data is synthetic.
