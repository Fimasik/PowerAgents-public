#!/bin/bash
set -eu
mkdir -p sources
cat > sources/acme-pricing.md <<'FIXTURE_EOF'
# Acme Ledger — Pricing (captured 2026-09)
Starter $19/mo: bank sync (2 accounts), invoices, receipts OCR.
Growth $49/mo: unlimited bank sync, multi-currency, approval flows, CSV/XLSX export.
Scale $129/mo: SSO, audit log, dedicated success manager, custom roles.
FIXTURE_EOF
cat > sources/acme-features-overview.md <<'FIXTURE_EOF'
# Acme Ledger — Product tour
Reconcile bank transactions automatically, match receipts, send invoices with payment links,
run month-end close checklists, and export reports for your accountant. Integrations: Stripe,
Shopify, PayPal, Google Drive, Slack notifications.
FIXTURE_EOF
cat > sources/g2-review-summary.md <<'FIXTURE_EOF'
# G2 reviews summary (42 reviews, avg 4.4)
Praise: fast reconciliation, clean UI, good support. Complaints: pricing jump from Growth to Scale,
mobile app limited, OCR struggles with handwritten receipts, reporting customization is shallow.
FIXTURE_EOF
