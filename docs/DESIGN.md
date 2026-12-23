# Design

The job of every screen: read a claim, check its evidence, trust it or not.

## Three directions

**A. Marginalia (chosen).** A research journal crossed with a precise tool. Warm white paper, near-black ink, one deep teal-green accent used only for citations and primary actions. Answers are set in a serif (Source Serif 4) at a reading measure; controls and labels in a sans (Source Sans 3). Evidence sits in a margin column beside the text, like annotations. Structure comes from hairline rules and spacing, with almost no boxes or shadows.

**B. Instrument.** A dense analysis console: cool greys, one sans, tabular numbers everywhere, three panes (papers, answer, trace) always visible. Excellent for power users, but at first sight it reads as a dashboard and makes long answers tiring to read.

**C. Index.** A card catalogue: the library is the home screen, papers are large typographic entries, and questions open over them. Handsome for browsing, but it hides the thing that must impress in 30 seconds, which is a checked answer.

**Why A:** the product's promise is checkable claims. A keeps the claim and its passage side by side at reading size, and the accent means one thing: "this can be checked".

## System

- **Type:** Source Serif 4 (answers, passages, page titles) and Source Sans 3 (everything else), self-hosted through `next/font`. Scale: base 16 px, ratio 1.2. Reading measure about 68 characters. Tabular numerals in tables and the trace.
- **Colour:** neutrals with a slight warm cast; accent teal-green. Light and dark follow the system.
- **Space and shape:** Astryx's 4 px spacing scale; small radii; borders before shadows.
- **Icons:** Heroicons outline only.
- **Signature:** hovering or focusing a citation highlights its passage in the margin. On narrow screens it opens in a bottom sheet.
- **Motion:** only to show a change (highlight, sheet), 150 to 200 ms, off with reduced motion.

## Screens and states

Ask, Search, Library, Compare, Contradictions, Evaluation, Privacy. Every screen designs: empty, loading, error, signed out, quota reached and provider unavailable, plus 404 and 500.
