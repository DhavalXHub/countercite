# Security review

## Threat model

**Protect:** users' private papers and chats, the shared library, API keys, the free quota, the site's availability.

**Attackers:** anonymous visitors, a signed-in user targeting another, hostile text inside papers or uploads, bots draining quota.

| Threat | Planned control |
|---|---|
| Reading or changing another user's data | Ownership check in every query; deny by default; role tests |
| Guest or user changes the library | Server-side admin check against `ADMIN_GITHUB_ID` |
| Forged or stolen session | Signed HTTP-only Secure SameSite cookie, expiry, rotation, database lookup, CSRF protection |
| Prompt injection in paper text | Passages delimited as data; no tools given to the model; output citation IDs checked |
| Script injection from paper or model text | No raw HTML, safe link schemes, strict CSP |
| Server-side request forgery via PDF URL | Host allowlist, recheck after redirects, block private addresses, size and time limits |
| Hostile PDF | Type check, page and time caps, no embedded content run |
| Quota or storage exhaustion | Per-user, per-hashed-IP and global limits in Postgres; caching; live-AI off switch |
| Secret leak | `.env.local` only, gitleaks hook and CI, bundle search, no keys or questions in logs |

## OWASP Top 10 (web) and Top 10 for LLM Applications

Status: **not yet assessed**. Each item gets *pass*, *fixed* or *accepted risk* with evidence in Phase 5.
