import express, { Request, Response } from 'express';
import { getAuthUrl, handleOAuth2Callback } from './services/googleAuth';
import { syncInvoices } from './services/sheetsSync';

const app = express();
const port = 3000;

// For simplicity, we'll store the logged-in user's ID in memory.
// In a real app, you'd use sessions (e.g., with express-session).
let currentUserId: string | null = null;

// Homepage with login link
app.get('/', (req: Request, res: Response) => {
  if (currentUserId) {
    res.send(`
      <h1>Logged in!</h1>
      <p>User ID: ${currentUserId}</p>
      <a href="/sync">Sync Invoices Now</a>
      <p><i>(Provide a Sheet ID and Range as query params, e.g., /sync?sheetId=...&range=...)</i></p>
    `);
  } else {
    res.send('<h1>Google Sheets Sync Service</h1><a href="/auth">Login with Google</a>');
  }
});

// 1. Redirect to Google's consent screen
app.get('/auth', (req: Request, res: Response) => {
  const authUrl = getAuthUrl();
  res.redirect(authUrl);
});

// 2. Handle the callback from Google
app.get('/oauth2callback', async (req: Request, res: Response) => {
  try {
    const code = req.query.code as string;
    if (!code) {
      return res.status(400).send('Authorization code missing.');
    }
    const userId = await handleOAuth2Callback(code);
    currentUserId = userId; // Store user ID after successful login
    res.redirect('/');
  } catch (error) {
    console.error('Error during OAuth2 callback:', error);
    res.status(500).send('Authentication failed.');
  }
});

// 3. Trigger the data sync (protected endpoint)
app.get('/sync', async (req: Request, res: Response) => {
  if (!currentUserId) {
    return res.status(401).send('Unauthorized. Please <a href="/auth">login</a> first.');
  }

  const { sheetId, range = 'A:D' } = req.query;
  if (!sheetId) {
    return res.status(400).send('Missing required query parameter: sheetId');
  }

  const result = await syncInvoices(currentUserId, sheetId as string, range as string);
  
  if (result.success) {
    res.status(200).json({ message: `Sync successful! ${result.synced} rows processed.` });
  } else {
    res.status(500).json({ message: 'Sync failed.', error: result.error });
  }
});


app.listen(port, () => {
  console.log(`🚀 Server running at http://localhost:${port}`);
});