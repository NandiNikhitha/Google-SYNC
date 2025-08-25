import { google } from 'googleapis';
import { getAuthenticatedClient } from './googleAuth';
import { pool } from './database';

// A simple data normalization function
const normalizeRow = (row: any[]) => ({
  invoice_id: row[0] || null,
  customer_name: row[1] || 'N/A',
  amount: parseFloat(row[2]) || 0,
  status: row[3] || 'pending',
});

export const syncInvoices = async (googleId: string, spreadsheetId: string, range: string) => {
  console.log(`[Sync] Starting sync for user ${googleId}...`);
  try {
    const authClient = await getAuthenticatedClient(googleId);
    const sheets = google.sheets({ version: 'v4', auth: authClient });

    // 1. Read data from Google Sheets
    const response = await sheets.spreadsheets.values.get({
      spreadsheetId,
      range,
    });

    const rows = response.data.values;
    if (!rows || rows.length === 0) {
      console.log('[Sync] No data found in sheet.');
      return { success: true, synced: 0 };
    }

    const invoices = rows.slice(1).map(normalizeRow).filter(inv => inv.invoice_id); // Skip header and rows without an ID
    if (invoices.length === 0) {
        console.log('[Sync] No valid invoices to sync after normalization.');
        return { success: true, synced: 0 };
    }
    
    // 2. Write data to PostgreSQL with an idempotent upsert
    const client = await pool.connect();
    try {
      await client.query('BEGIN');
      const query = `
        INSERT INTO invoices (invoice_id, customer_name, amount, status, synced_at)
        VALUES ($1, $2, $3, $4, NOW())
        ON CONFLICT (invoice_id) DO UPDATE SET
          customer_name = EXCLUDED.customer_name,
          amount = EXCLUDED.amount,
          status = EXCLUDED.status,
          synced_at = NOW();
      `;

      for (const invoice of invoices) {
        await client.query(query, [invoice.invoice_id, invoice.customer_name, invoice.amount, invoice.status]);
      }
      
      await client.query('COMMIT');
      console.log(`[Sync] Successfully upserted ${invoices.length} rows.`);
      return { success: true, synced: invoices.length };
    } catch (error) {
      await client.query('ROLLBACK');
      throw error; // Rethrow to be caught by the outer catch block
    } finally {
      client.release();
    }
  } catch (error) {
    console.error('[Sync] Sync failed:', error);
    // 🚨 ALERTING HOOK: Send a Slack or email alert here!
    // Example: sendAlert('sheets-sync-failed', { userId: googleId, error: error.message });
    return { success: false, error: error.message };
  }
};