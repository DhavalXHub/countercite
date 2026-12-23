# Security review

## Threat model

**Protect:** users' private papers and chats, the shared library, API keys, the free quota, the site's availability.

**Attackers:** anonymous visitors, a signed-in user targeting another, hostile text inside papers or uploads, bots draining quota.

| Threat | Control |
|---|---|
| Reading or changing another user's data | Ownership check in every query; deny by default; role tests |
| Guest or user changes the library | Server-side admin check against `ADMIN_GITHUB_ID` |
| Forged or stolen session | Signed HTTP-only Secure SameSite cookie, expiry, rotation, database lookup, CSRF protection |
| Prompt injection in paper text | Passages delimited as data; no tools given to the model; output citation IDs checked |
| Script injection from paper or model text | No raw HTML, safe link schemes, strict CSP |
| Server-side request forgery via PDF URL | Host allowlist, recheck after redirects, block private addresses, size and time limits |
| Hostile PDF | Type check, page and time caps, no embedded content run; uploads also 4 MB and 40 pages, signed in only, 5 a day, file not kept |
| Quota or storage exhaustion | Per-user, per-hashed-IP and global limits in Postgres; caching; live-AI off switch |
| Secret leak | `.env.local` only, gitleaks hook and CI, bundle search, no keys or questions in logs |

## OWASP Top 10 (web, 2021)

*Pass* means a control exists and the evidence shows it working locally. Nothing is deployed yet, so live headers, TLS and a passive scan are still to do. This review was done by the AI assistant that wrote the code; no independent person has reviewed it.

| Item | Result | Evidence |
|---|---|---|
| A01 Broken access control | pass | `tests/test_access.py` tries every route as guest, two users and admin, and fails if a route is missing from the matrix |
| A02 Cryptographic failures | pass, TLS not yet checked | HMAC-signed session cookie checked in the database; HSTS; no passwords stored |
| A03 Injection | pass | Parameterised SQL only; no raw HTML; CSV and Markdown export defused (`tests/test_injection.py`); Semgrep |
| A04 Insecure design | pass | Threat model above; deny by default; quotas and an off switch |
| A05 Security misconfiguration | pass, live headers not yet checked | CSP with nonce, frame and sniff headers on pages and API; no API docs route; generic errors |
| A06 Vulnerable components | pass | pip-audit, npm audit and OSV clean after overriding `domutils`; Dependabot with a 7-day cooldown; actions pinned to hashes |
| A07 Identification and authentication | pass, live sign-in not yet tested | GitHub OAuth only (Better Auth), database sessions, expiry, sign-in rate limit; forged and expired cookies refused |
| A08 Software and data integrity | pass | Lock files; model files pinned to a revision; protected `main` with required checks |
| A09 Logging and monitoring | accepted risk | Request IDs, structured logs and an audit log of admin actions, but no alerting on a free plan |
| A10 Server-side request forgery | pass | Exact host allowlist on every redirect hop, size and time limits (`tests/test_fetch.py`) |

## OWASP Top 10 for LLM applications (2025)

| Item | Result | Evidence |
|---|---|---|
| LLM01 Prompt injection | accepted risk, limited | A passage can still steer the wording of an answer. It cannot call tools, reach other users' data, add links or invent citations (`tests/test_injection.py`, 15 cases) |
| LLM02 Sensitive information disclosure | accepted risk | Retrieval is scoped to the viewer, tested with a canary. Questions are sent to Gemini or Groq; Gemini's free tier may train on them, which the privacy page says |
| LLM03 Supply chain | pass | Pinned model revisions and dependencies |
| LLM04 Data and model poisoning | pass | Only the owner can change the shared library |
| LLM05 Improper output handling | pass | Output rendered as text; citation IDs validated; labels whitelisted |
| LLM06 Excessive agency | pass | The model has no tools and takes no actions |
| LLM07 System prompt leakage | pass | Prompts hold no secrets; an uncited reply is never shown |
| LLM08 Vector and embedding weaknesses | pass | Private vectors are filtered by owner in the same query |
| LLM09 Misinformation | accepted risk | Citations and refusal reduce it; support is not guaranteed and not yet measured with a real model |
| LLM10 Unbounded consumption | pass | Per-visitor and global daily limits, request size limit, page and size caps on PDFs |

## Scans (2026-12-23)

| Check | Result |
|---|---|
| gitleaks, full history and working folder | no leaks |
| Semgrep (Python, TypeScript, React, OWASP, Actions rules) | 4 findings, all missing dependency cooldowns; fixed |
| pip-audit, npm audit, OSV-Scanner | clean after the fix above (OSV found 6 advisories in the dev-only `domutils`) |
| CodeQL | workflows analysed; Python and TypeScript analysis depends on GitHub's default setup detecting them |
| Built browser files | no secret values; CI checks every build |
| OWASP ZAP full scan of a throwaway copy (`zap.yml`) | no high findings. Medium: `style-src unsafe-inline` (accepted). Low: no `Cross-Origin-Embedder-Policy` (accepted, it would block GitHub avatars); `/api/auth/sign-in/social` returned 500 because the test copy has no GitHub app (recheck once configured) |

## Remaining risk

- An uploaded PDF is parsed by PDFium inside the API process. A flaw in PDFium would be reachable by a signed-in user; keep it updated.
- Guest limits are per IP address, so someone with many addresses can use up the global daily quota; the site then serves saved examples only.
- `style-src` allows inline styles because the component library needs them.
- No alerting, and free services have no uptime guarantee.
