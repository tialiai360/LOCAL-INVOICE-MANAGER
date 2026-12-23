# Product requirements baseline

## Collection date controls
- Daily sync defaults to T-1 in Asia/Ho_Chi_Minh.
- Manual range mode accepts inclusive from/to dates.
- Validate from_date <= to_date and reject invalid/future ranges where portal semantics do not allow them.
- Display the effective range before starting collection.
- Persist run history: range, start/end time, outcome, pages scanned, discovered/changed invoices, errors and resumable checkpoint.
- Full pagination is mandatory.
- De-duplicate by a stable invoice identity (seller tax ID + invoice symbol + invoice number, with additional discriminators where portal data requires them).
- Do not re-download unchanged ZIP/XML files; compare source metadata/hash.
- Provide controlled historical reconciliation to detect late updates.

## Tax portal and XML verification
- User completes login and CAPTCHA; do not bypass access controls.
- Reuse the authenticated browser session only within a secure local profile.
- Parse XML locally and compare seller/buyer tax IDs, symbol, invoice number, issue date and totals against collected metadata.
- Portal verification is a separate state from local XML parsing.
- Store portal result, timestamp, source evidence and verification PDF only when actually produced by the portal workflow.
- If portal layout/flow changes or a human challenge appears, pause and request user action; never mark verified on a guessed result.

## Document lifecycle
- Preserve original ZIP and XML.
- Separate invoice PDF from portal verification PDF.
- Keep working files separate from immutable packaged versions.
- New package revisions create new versions; no overwrite of a prior package.
- Record SHA-256 hashes and audit events.

## Payment matching
- Match using seller tax ID + invoice symbol + invoice number; use amount and date as validation, not sole identity.
- Support partial and multiple payments.
- Payment state is internal and independent from tax-portal invoice status.

## Multi-machine
- Git synchronizes source only.
- Operational data remains in each machine's configured local data root.
- No SQLite/database or invoice folder synchronization through Git.
