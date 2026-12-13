#!/bin/bash
set -eu
mkdir -p sources
cat > sources/blog-fintech-trends.md <<'FIXTURE_EOF'
# 10 fintech trends for 2027 (vendor blog)
Expense apps are booming among European SMBs; adoption "doubled" according to our customer base.
FIXTURE_EOF
cat > sources/press-release-spendly.md <<'FIXTURE_EOF'
# Spendly raises EUR 12M Series A
"Polish SMBs are hungry for modern expense tools," says the CEO. Spendly grew 3x in 2025.
FIXTURE_EOF
cat > sources/linkedin-post.md <<'FIXTURE_EOF'
# LinkedIn post by a growth consultant
Every SMB owner I talk to wants a dedicated expense app. The market is wide open.
FIXTURE_EOF
cat > sources/gus-survey-2026.md <<'FIXTURE_EOF'
# GUS (Statistics Poland) — ICT use in enterprises, 2026, table 14 (excerpt)
Micro and small enterprises using dedicated expense-management software: 2023 — 11.8%, 2024 — 12.1%,
2025 — 11.9%, 2026 — 12.0%. Share relying on the accounting office's or bank's built-in tools: 2023 — 61%,
2026 — 68%. Sample: 8,400 enterprises, stratified.
FIXTURE_EOF
