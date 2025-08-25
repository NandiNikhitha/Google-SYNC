import { google } from 'googleapis';
import 'dotenv/config';
import { decrypt, encrypt } from './encryption';
import { getUserToken, saveUserToken } from './database';

const oauth2Client = new google.auth.OAuth2(
  process.env.GOOGLE_CLIENT_ID,
  process.env.GOOGLE_CLIENT_SECRET,
  process.env.REDIRECT_URI
);

// Generate the URL for the consent screen
export const getAuthUrl = (): string => {
  const scopes = [
    'https://www.googleapis.com/auth/userinfo.profile',
    'https://www.googleapis.com/auth/drive.readonly',
    'https://www.googleapis.com/auth/spreadsheets.readonly',
  ];
  return oauth2Client.generateAuthUrl({
    access_type: 'offline', // Important to get a refresh token
    scope: scopes,
  });
};

// Exchange authorization code for tokens and save them
export const handleOAuth2Callback = async (code: string) => {
  const { tokens } = await oauth2Client.getToken(code);
  oauth2Client.setCredentials(tokens);

  // Get user profile to identify the user
  const oauth2 = google.oauth2({ version: 'v2', auth: oauth2Client });
  const { data: userInfo } = await oauth2.userinfo.get();

  if (!userInfo.id || !userInfo.email) {
    throw new Error('Could not retrieve user info.');
  }

  if (tokens.refresh_token) {
    // Encrypt and save the refresh token
    const encryptedToken = encrypt(tokens.refresh_token);
    await saveUserToken(userInfo.id, userInfo.email, encryptedToken);
    console.log('[Auth] New refresh token saved.');
  } else {
    console.log('[Auth] User re-authenticated, refresh token not rotated.');
  }

  return userInfo.id;
};

/**
 * Creates and returns an authenticated OAuth2 client for a given user.
 * It automatically handles fetching and refreshing the token.
 */
export const getAuthenticatedClient = async (googleId: string) => {
  const encryptedToken = await getUserToken(googleId);
  if (!encryptedToken) {
    throw new Error(`[Auth] No refresh token found for user ${googleId}. Please re-authenticate.`);
  }

  const refreshToken = decrypt(encryptedToken);
  
  const client = new google.auth.OAuth2(
    process.env.GOOGLE_CLIENT_ID,
    process.env.GOOGLE_CLIENT_SECRET,
    process.env.REDIRECT_URI
  );
  
  client.setCredentials({ refresh_token: refreshToken });

  // The googleapis library will automatically use the refresh token to get a new
  // access token whenever it's needed. This is the automatic refresh mechanism.
  console.log(`[Auth] Created authenticated client for user ${googleId}.`);
  return client;
};