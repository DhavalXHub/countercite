# Free limits

All checked 2026-12-23. "Unconfirmed" means an official page did not state it.

| Service | Free limit | Source |
|---|---|---|
| Vercel Hobby | 1M invocations, 4 active CPU-hours, 360 GB-hours memory, 100 GB transfer per month | https://vercel.com/docs/plans/hobby |
| Vercel Python functions | 500 MB uncompressed bundle, 2 GB memory, 300 s, 4.5 MB request body | https://vercel.com/docs/functions/limitations |
| Neon Free | 1 GB storage per project, 100 CU-hours, 5 GB transfer per month; sleeps after 5 min; pgvector included | https://neon.com/docs/introduction/plans |
| Gemini API free tier | `gemini-3.8-flash` is free. Its request limits are **unconfirmed**: shown only inside AI Studio. Prompts may be used to improve Google products. Not allowed for users in EEA/UK/CH | https://ai.google.dev/gemini-api/docs/pricing , /rate-limits , /terms |
| Groq free plan | `openai/gpt-oss-120b`: 10 requests/min, 100/day, 8K tokens/min, 200K/day. **Unconfirmed**: the page did not label which plan the table belongs to | https://console.groq.com/docs/rate-limits |
| arXiv API | 1 request per 3 seconds, one connection; do not store and serve PDFs | https://info.arxiv.org/help/api/tou.html |
| OpenAlex | USD 1 of usage per day with a free account, no payment method | https://help.openalex.org/access/pricing/ |
| GitHub Actions | Standard runners free for public repositories | https://docs.github.com/en/billing/concepts/product-billing/github-actions |
| CodeRabbit | Free reviews for public repositories; review rate limits not checked | https://www.coderabbit.ai/pricing |

Observed 2026-12-23 with real keys: Gemini flash models answered 503 (busy) and 429 after a few calls; Groq answered 429 when more than a few long requests arrived in a minute. No sign-up asked for a card. Exact account limits were not read from the consoles.

Storage budget: stay under 700 MB (70% of Neon's 1 GB).
