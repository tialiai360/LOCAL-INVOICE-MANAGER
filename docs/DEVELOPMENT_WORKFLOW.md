# Development and multi-machine workflow

## Source of truth
GitHub is the source of truth for code and documentation. Each workstation maintains its own runtime data.

## Branch flow
1. Pull latest `develop`.
2. Create a `feature/<name>` or `fix/<name>` branch.
3. Implement a bounded change with tests.
4. Run tests and inspect `git diff`.
5. Push branch and open a PR to `develop`.
6. Promote tested integration to `main`.

## Data isolation
Never commit local SQLite databases, invoice archives, payments, generated reports, browser profiles, session cookies, or credentials. Back up business data separately from source control.

## Daily sync
Use `git pull --rebase` before work and `git push` after committing. Do not use force push on shared branches.

## Required verification before release
- Unit tests
- Import/compile checks
- Database migration/initialization check
- API smoke tests
- UI route/template smoke test
- ZIP/XML/PDF fixture tests using synthetic data
- Regression tests for payment matching and packaged-file immutability
