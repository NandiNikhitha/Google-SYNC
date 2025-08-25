import { Pool } from 'pg';
import 'dotenv/config';

export const pool = new Pool({
  user: process.env.DB_USER,
  host: process.env.DB_HOST,
  database: process.env.DB_DATABASE,
  password: process.env.DB_PASSWORD,
  port: parseInt(process.env.DB_PORT || '5432'),
});

// Upsert user and their encrypted refresh token
export const saveUserToken = async (googleId: string, email: string, encryptedToken: string) => {
  const query = `
    INSERT INTO users (google_id, email, encrypted_refresh_token)
    VALUES ($1, $2, $3)
    ON CONFLICT (google_id) DO UPDATE
    SET email = $2, encrypted_refresh_token = $3;
  `;
  await pool.query(query, [googleId, email, encryptedToken]);
  console.log(`[DB] Saved/updated token for user ${email}`);
};

// Get a user's encrypted refresh token by their Google ID
export const getUserToken = async (googleId: string): Promise<string | null> => {
  const query = 'SELECT encrypted_refresh_token FROM users WHERE google_id = $1';
  const result = await pool.query(query, [googleId]);
  if (result.rows.length > 0) {
    return result.rows[0].encrypted_refresh_token;
  }
  return null;
};