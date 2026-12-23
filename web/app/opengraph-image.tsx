import { ImageResponse } from "next/og";

export const size = { width: 1200, height: 630 };
export const contentType = "image/png";
export const alt = "Countercite: compare research papers and check every claim";

export default function Image() {
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "center", padding: 96, background: "#fbfaf7", color: "#1b1b19" }}>
        <div style={{ fontSize: 40, color: "#0b6b60" }}>Countercite</div>
        <div style={{ fontSize: 68, lineHeight: 1.15, marginTop: 24 }}>Compare research papers, see where they disagree, and check every claim.</div>
      </div>
    ),
    size,
  );
}
