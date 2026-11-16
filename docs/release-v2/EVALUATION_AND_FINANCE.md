# Multi-team evaluation and financial evidence

## Supported estimators

The same persisted estimator service processes fictional or authorized organizational panels. Inputs define the protocol, outcome/unit, common treatment start, stable team assignment, assumptions, implementation evidence and optional completed intervention IDs. Every included team has the same complete reporting periods. The implementation deliberately rejects missing panels, changing treatment assignment and staggered adoption rather than silently using an invalid estimator.

For a cluster-randomized pilot, the independent observations are follow-up means for each team; the effect is the treated mean minus the comparison mean. For common-start difference-in-differences, the independent observations are each team's follow-up-minus-baseline change; the effect is the between-arm difference in these changes. Teams are equally weighted. The service reports a Welch standard error, small-sample degrees of freedom, two-sided p-value and 95% interval. At least four teams per arm and two pre/two post periods are needed by this implementation; that is not a guarantee of adequate power.

Additional outputs include baseline/follow-up means, observed treated change, pretrend slope difference, a preperiod placebo when enough baseline periods exist, and leave-one-team-out effect range. All rows/protocol inputs are hashed. A separate authorized reviewer accepts or rejects the immutable record. An approved record is still an estimate conditional on its design—not automatic external causal certification.

## Synthetic scenarios

The beneficial, null and harmful fixtures use 24 authorized teams (or a smaller eligible scope), eight periods, deterministic random allocation and a fixed random seed. Fixture-generation coefficients are not part of the estimator payload or assistant tools. The fixture validates recovery and sign/uncertainty behavior; it does not establish organizational outcomes.

In the actual HTTP acceptance run the beneficial fixture produced an estimated absence-rate effect near **−1.240 percentage points** with a 95% interval near **[−1.467, −1.012]**. This is a simulated acceptance result. The source record `artifacts/platform-http-acceptance.json` contains the full calculated values. The backend tests also validate null/harmful scenarios and compare randomized and DID calculations with independently called SciPy reference calculations.

Randomization documentation, appropriate cluster assignment, no spillovers, stable measurement, attrition, parallel trends for DID, implementation fidelity and concurrent interventions require review. Software cannot confirm unobserved identifying assumptions or turn synthetic evidence into real customer impact.

## Finance ledger

Each financial line has a unique source-line ID, classification, description, quantity, unit amount, booked amount, date, source reference and optional source-document ID. Decimal arithmetic enforces quantity × unit amount equals the booked amount to cents. Real-data lines require approved authorized source documents. Duplicate source-line IDs across the tenant are rejected to prevent double counting.

Cash saving, cost avoidance, capacity value and intervention cost are totaled separately. Reported net cash benefit is cash saving minus intervention cost. Reported cash ROI is 100 × reported net cash benefit / intervention cost. Capacity and cost avoidance are not added to cash savings. This ledger arithmetic is **not** the defensible attributable-benefit ROI required for a certified causal financial claim unless the source and attribution evidence separately justify it.

The fictional example contains $24,000 reported cash savings, $6,700 intervention costs and $4,800 separately reported capacity value. Arithmetic yields $17,300 reported net cash benefit and 258.21% reported cash ROI. Those figures demonstrate reconciliation, not real savings or a product-value guarantee. A null-effect trial can still have a reconciled ledger; the software does not pretend the cash change was caused by that trial. The trial's confidence interval and interpretation are retained.

A separate reviewer records the finance decision and rationale. Real marginal costs, full-cost completeness, payroll/invoice/ledger linkage, realized versus forecast classification, realization dates and causality require an approved evidence record. The software does not set `verified_organizational_savings` or `validated_organizational_impact` to true merely because a form was approved.

## Existing evaluation retained

The original intervention evaluation and scenario ROI modules remain available. They are not replaced by the new multi-team trial workspace. The original one-treated-team limitations are still disclosed. Independent human feedback annotation and validated NLP findings likewise remain distinct from generated synthetic themes.
