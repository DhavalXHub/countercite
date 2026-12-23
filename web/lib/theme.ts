import { defineTheme } from "@astryxdesign/core/theme";

// "Marginalia": warm paper, near-black ink, one teal-green accent for citations and actions.
export const theme = defineTheme({
  name: "countercite",
  color: { accent: ["#0b6b60", "#63c7b8"], neutralStyle: "warm" },
  typography: { scale: { base: 16, ratio: 1.2 } },
  radius: { base: 3, multiplier: 1 },
  tokens: {
    "--font-family-body": "var(--font-sans, system-ui), sans-serif",
    "--font-family-heading": "var(--font-serif, Georgia), serif",
    "--color-background-body": ["#fbfaf7", "#151513"],
    "--color-background-surface": ["#fbfaf7", "#151513"],
  },
});
