# Shared PayPal monthly paywall for all GitHub web apps

One backend rule serves every GitHub Pages app (`https://<user>.github.io/...`):

- PayPal monthly subscription (`_xclick-subscriptions`) + IPN verification
- Auto-generated unlock code emailed to the PayPal payer email
- Server-side code validation + 31-day expiry (monthly)
- Shared pay page and one-line gate script served by this backend

## 1. Register an app on the backend (no code changes)

Set `WEB_UNLOCK_APPS_JSON` in the server `.env` (single JSON line). Example with two apps:

```bash
WEB_UNLOCK_APPS_JSON={"familybookkeeping":{"name":"Family Bookkeeping","app_url":"https://familybookkeeping.store/app/","paypal_business":"zub165@yahoo.com","receivers":["zub165@yahoo.com"],"amount":"4.99","currency":"USD","code_prefix":"FBK-WEB","billing":"monthly","period_days":31,"max_demo_uses":3,"contact_email":"zub165@yahoo.com"},"myotherapp":{"name":"My Other App","app_url":"https://zub165.github.io/myotherapp/","paypal_business":"zub165@yahoo.com","receivers":["zub165@yahoo.com"],"amount":"2.99","currency":"USD","code_prefix":"OTHER","billing":"monthly","period_days":31,"max_demo_uses":3,"contact_email":"zub165@yahoo.com"}}
```

`CORS_ALLOWED_ORIGIN_REGEXES` already allows any `https://<user>.github.io` origin. If an app uses a custom domain, add it to `CORS_EXTRA_ORIGINS` (comma-separated) in `.env`.

## 2. Add the shared gate to any GitHub app's `index.html`

Put this **before** the Flutter/app bootstrap script:

```html
<script src="https://api.mywaitime.com/family-api/web/gate.js"
        data-app="myotherapp"
        data-pay="https://api.mywaitime.com/family-api/web/pay.html?app=myotherapp"
        data-max-demo="3"></script>
```

JavaScript apps can use the same pattern; Flutter web builds can call `DemoAccess.hasFullAccess()` normally (it reads `flutter.web_paid` set by the gate) and set `flutter.demo_login_uses` on demo login.

## 3. PayPal (once, for all apps)

- Use the same PayPal Business account as `paypal_business`/`receivers`.
- Enable IPN and set URL: `https://api.mywaitime.com/family-api/web/paypal-ipn/`.
- Each app's pay button passes `item_number`/`custom=<app_key>`, so IPN routes payments to the right app automatically and emails the code to the PayPal payer email.

## Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /family-api/web/config/<app_key>/` | Public app config |
| `GET /family-api/web/pay.html?app=<app_key>` | Shared PayPal subscription + code entry page |
| `GET /family-api/web/gate.js` | Shared access gate script |
| `POST /family-api/web/paypal-ipn/` | PayPal IPN -> create + email code |
| `POST /family-api/web/unlock/verify/` | Verify code -> signed unlock token |
| `POST /family-api/web/unlock/redeem/` | Redeem token on app origin -> set localStorage |
| `POST /family-api/web/unlock/issue/` | Admin manual issue/email (`X-Unlock-Secret`) |
