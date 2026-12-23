import { betterAuth } from "better-auth";
import { Pool } from "pg";

// GitHub sign-in only: no passwords are created or stored. Sessions live in Postgres,
// where the Python API looks them up itself on every protected request.
export const auth = betterAuth({
  database: new Pool({ connectionString: process.env.DATABASE_URL, max: 3 }),
  socialProviders: {
    github: {
      clientId: process.env.GITHUB_CLIENT_ID ?? "",
      clientSecret: process.env.GITHUB_CLIENT_SECRET ?? "",
    },
  },
  session: { expiresIn: 60 * 60 * 24 * 7, updateAge: 60 * 60 * 24 },
  rateLimit: { enabled: true, storage: "database" },
});
