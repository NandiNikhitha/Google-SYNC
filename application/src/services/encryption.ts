import * as crypto from 'crypto-js';
import 'dotenv/config';

const secretKey = process.env.ENCRYPTION_KEY;

if (!secretKey || secretKey.length !== 32) {
  throw new Error('ENCRYPTION_KEY must be defined in .env and be 32 characters long.');
}

export const encrypt = (text: string): string => {
  return crypto.AES.encrypt(text, secretKey).toString();
};

export const decrypt = (ciphertext: string): string => {
  const bytes = crypto.AES.decrypt(ciphertext, secretKey);
  return bytes.toString(crypto.enc.Utf8);
};