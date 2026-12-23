# Decisions

- **Name: Countercite.** "PaperLens" is already used by a very similar product (chat over arXiv papers) and an iOS app. A web search on 2026-12-23 found no product called Countercite.
- **Brainstorming:** the project brief answers the Superpowers brainstorming questions and waives approval stops; choices are recorded here.
- **The project brief is not committed.** It is a personal instruction file.
- **Commits use the GitHub noreply address** so a personal email is not published.
- **Live Gemini is not served to the EEA, UK or Switzerland.** Gemini's terms allow only paid services for users there. Those visitors get Groq or saved examples; an unknown country is treated the same way.
- **Gemini first elsewhere, Groq backup.** Both are one small interface with model IDs in environment variables.
- **Free-tier prompts may be used by Google for training.** The privacy page and upload warning must say so.
- **Better Auth, not Auth.js.** The Auth.js team joined Better Auth in 2025.
- **OpenAlex is the second search source**, not Semantic Scholar: CC0 data and a clear free daily budget.
- **Uploads capped at 4 MB.** Vercel function request bodies are limited to 4.5 MB.
- **Same origin for web and API**, so no cross-origin access is needed.
- **RAG written by hand**, no large framework.
- **Show short passages only**, with attribution and a link to the source. Many arXiv licences do not permit redistributing the full text.
