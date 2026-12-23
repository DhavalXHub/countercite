import type { Paper } from "./api";
import { pool } from "./db";

/**
 * The shared library, rendered with the page so it shows without a second round trip.
 * Only rows with no owner: private papers are fetched by the browser through the API,
 * which checks who is asking.
 */
export async function publicLibrary(): Promise<Paper[] | null> {
  try {
    const { rows } = await pool.query(
      `select id::int, arxiv_id, version, title, authors, abstract,
              extract(year from published)::int as year
       from papers where status = 'ready' and owner_id is null order by published desc, id`,
    );
    return rows.map(({ version, ...p }) => ({
      ...p,
      private: false,
      pdf_url: `https://arxiv.org/pdf/${p.arxiv_id}v${version}`,
    }));
  } catch {
    return null; // the browser asks the API instead and shows what went wrong
  }
}
