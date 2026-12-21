window.PAYPAL_CONFIG = {
  appName: 'Family Bookkeeping',
  paypalMeUrl: 'https://paypal.me/innovatorgeneration',
  amount: '4.99',
  priceLabel: '$4.99 one-time web access',
  unlockCodes: ['FBK-WEB-7Q4M-2026', 'FBK-WEB-K9P2-FAMILY'],
  storageKey: 'family_bookkeeping_web_paid_v1',
  appPath: (location.pathname.indexOf('/book-keeping/') === 0 ? '/book-keeping' : '') + '/app/',
  // Free demo sessions per browser before payment (keep in sync with DemoAccess.maxUses).
  maxDemoUses: 3,
  contactEmail: 'zub165@yahoo.com',
  adminLoginUrl: 'https://api.mywaitime.com/family-api/auth/login/',
  adminEmails: ['zub165@yahoo.com'],
};
