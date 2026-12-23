import type { Metadata } from "next";

export const metadata: Metadata = { title: "Privacy" };

export default function Privacy() {
  return (
    <div className="page">
      <div className="measure serif">
        <h1>Privacy</h1>
        <h2>What is stored</h2>
        <p>If you sign in with GitHub: your name, email address, avatar address and GitHub account number, your sessions, your saved questions and answers, and the papers you add.</p>
        <p>For everyone: a daily count of use, keyed by a one-way hash of your IP address. Answers are cached so that a repeated question costs nothing.</p>
        <h2>Who else sees it</h2>
        <p>Your question and the passages used to answer it are sent to a free language-model provider (Google Gemini or Groq). On Google’s free tier this content may be used to improve Google products and may be read by human reviewers. Do not type anything confidential.</p>
        <p>Search words are sent to arXiv and OpenAlex. The site is hosted by Vercel and the database by Neon.</p>
        <h2>Uploaded files</h2>
        <p>A PDF you upload is read and then discarded; only its text is kept, visible only to you, and deleted 24 hours later (at the next visit to the site after that time). Questions that used it are not saved. Do not upload confidential files.</p>
        <h2>Deleting it</h2>
        <p>Delete single questions or your whole account on the account page.</p>
      </div>
    </div>
  );
}
