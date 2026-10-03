# ADR-007: Balances are computed per currency and never converted

**Date:** Sep 2026

## Context

`expenses.currency` is per expense, so one group can hold several currencies — a trip
crossing a border is the obvious case. Netting a CHF debt against a USD debt requires an
exchange rate, and there is no neutral choice: today's rate, the rate at expense time and
the rate at settlement time all give different numbers, and someone absorbs the difference.

## Decision

Group balances by `expenses.currency` and simplify each currency independently. No
conversion anywhere; amounts in different currencies are never summed.

## Alternatives considered

- **One currency per group**: simplest, matches most groups. But a multi-country trip is
  exactly this app's use case, forcing a second group or manual conversion.
- **Convert to a group base currency**: one balance per user, but needs a rate provider,
  historical rates, and a decision about who absorbs the rounding difference.
- **Convert at display time only**: still needs a rate source, and a displayed total that
  matches nothing anyone actually owes is misleading.

## Consequences

- A user can be a creditor in one currency and a debtor in another at the same time.
- Every balance endpoint returns a list with one entry per currency, not a single number.
- The zero-sum invariant `simplify_debts` asserts holds per currency, not group-wide.
- Settling a multi-currency group takes more transfers than a converted view would.
- Conversion can be added later as a display-layer feature, without a schema change.
