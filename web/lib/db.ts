import { Pool } from "pg";

// Node's driver already verifies the certificate for "require"; saying so silences its warning.
const connectionString = process.env.DATABASE_URL?.replace("sslmode=require", "sslmode=verify-full");

export const pool = new Pool({ connectionString, max: 3 });
