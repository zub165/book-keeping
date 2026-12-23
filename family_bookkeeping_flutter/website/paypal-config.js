window.PAYPAL_CONFIG = {
  appName: 'Family Bookkeeping',
  // Shared backend (multi-app): used to verify unlock codes and receive PayPal IPN.
  appKey: 'familybookkeeping',
  apiBaseUrl: 'https://api.mywaitime.com/family-api',
  verifyUnlockUrl: 'https://api.mywaitime.com/family-api/web/unlock/verify/',

  // PayPal payment. Uses standard PayPal checkout (_xclick) so IPN can auto-email a code.
  // Set business to your PayPal receiver email (the account that receives payments).
  paypalBusiness: 'zub165@yahoo.com',
  paypalCheckoutUrl: 'https://www.paypal.com/cgi-bin/webscr',
  amount: '4.99',
  currency: 'USD',
  priceLabel: '$4.99 per month (web access subscription)',
  billing: 'monthly', // monthly subscription (PayPal subscription button)

  // Legacy/manual fallback codes (server-issued codes also work via verifyUnlockUrl).
  unlockCodes: ['FBK-WEB-7Q4M-2026', 'FBK-WEB-K9P2-FAMILY'],
  storageKey: 'family_bookkeeping_web_paid_v1', // browser unlock flag; server enforces monthly validity via code valid_until
  appPath: (location.pathname.indexOf('/book-keeping/') === 0 ? '/book-keeping' : '') + '/app/',
  // Free demo sessions per browser before payment (keep in sync with DemoAccess.maxUses).
  maxDemoUses: 3,
  contactEmail: 'zub165@yahoo.com',
  adminLoginUrl: 'https://api.mywaitime.com/family-api/auth/login/',
  adminEmails: ['zub165@yahoo.com'],
};
