# Context Gate · Static Cloudflare Pages Interactive Demo

This directory (`dist-demo/`) is a **100% static, zero-backend, privacy-sanitized** interactive UI demo of the Context Gate console.

- **Zero backend / zero outbound network requests**: All `v1/*` API calls are intercepted locally in the browser by `demo-mock.js` using synthetic sample data (`Acme Studio`, `Nova API`, `Atlas Engine`, `Pulse UI`, `Orbit Docs`), enforced by `Content-Security-Policy: connect-src 'none'` in `_headers`.
- **Zero personal data**: Built cleanly from `console.app.PAGE` with automated privacy redline scanning.

## Option 1: One-Line CLI Deploy (Wrangler)

```bash
npx wrangler pages deploy dist-demo --project-name context-gate-demo
```

## Option 2: Cloudflare Dashboard Drag-and-Drop

1. Open [Cloudflare Dashboard](https://dash.cloudflare.com/) → **Workers & Pages** → **Create** → **Pages** → **Use direct upload**.
2. Enter a project name (for example `context-gate-demo`).
3. Drag and drop the entire `dist-demo/` folder onto the upload zone (containing `index.html`, `demo-mock.js`, and `_headers`).
4. Click **Deploy site**.

## Local Preview (Optional)

```bash
python3 -m http.server 8788 --directory dist-demo
```

Then open `http://127.0.0.1:8788/` in any modern browser.

## Rebuild After Console UI Updates

```bash
python3 scripts/build_static_demo.py
```
