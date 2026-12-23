# Architecture & operational boundaries

## Data model
- `invoices`: canonical invoice record, keyed by seller tax ID + template + symbol + number + issue date.
- `invoice_snapshots`: observed snapshots for audit/change history.
- `payments`: imported payment rows; multiple partial payments are retained independently.
- `audit_log`: append-only application activity log.

## Storage
`D:\LOCAL_INVOICE_MANAGER` is the default managed root. The application copies originals into its archive and never offers delete/move operations. OS administrators can still alter files; use NTFS ACLs and independent backups for stronger protection.

## Working / Packaged
Working holds source ZIP, extracted XML/assets and acquired PDFs. Packaged is a separate copy and is never overwritten. Packaging is blocked until the verification PDF exists. Invoice PDF is optional in the current implementation because some portal flows may not expose a printable invoice separately; this should be confirmed with the operator.

## Security
- Localhost binding only (`127.0.0.1`).
- No tax portal password is stored.
- CAPTCHA remains a human step.
- XML parser disables external entity resolution and network access.
- ZIP extraction rejects absolute and parent-traversal paths.
- Never treat portal text as cryptographic signature validation.

## Current boundary
The current build provides local records, ZIP/XML intake, payment import, Excel export and basic packaging. Portal-specific selectors and the exact XML-read/print workflow remain unimplemented pending verified DOM interaction against the live portal. Gmail OAuth, a native tray controller and the full scheduled collector are also pending.
