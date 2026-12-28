import { Hono } from 'hono';
import { serveStatic } from 'hono/bun';
import { cors } from 'hono/cors';
import { blogIndex, blogPost, blogRss, blogAsset, blogSitemap } from './blog/routes';
import { hnDigestIndex, hnDigestPost, hnDigestRss, hnDigestSitemap } from './digests/hn';
import pepper, { continuePage } from './pepper/web';
import { liveStats } from './pepper/deliver';
import { registerWebhook } from './pepper/telegram';
import { startBuilder } from './pepper/world';
import { handleAnalyticsSummary, handleAnalyticsInsights, handleAnalyticsDeep } from './api/analytics';
import { adminAuthRateLimit } from './auth/admin-auth';
import { homePage, researchPage } from './render/pages';
import { computeFingerprint, fingerprintFileCount } from './fingerprint';
import { join, normalize, resolve } from 'path';

const app = new Hono();

const REPO_ROOT = join(import.meta.dir, '..');
const PUBLIC_ROOT = resolve(REPO_ROOT, 'public');
const FINGERPRINT = computeFingerprint(REPO_ROOT);
const FINGERPRINT_FILES = fingerprintFileCount(REPO_ROOT);
const STARTED_AT = new Date().toISOString();

// CORS for API endpoints
const ALLOWED_CORS_ORIGINS = new Set([
  'https://drose.io',
  'https://www.drose.io',
  ...(Bun.env.NODE_ENV !== 'production'
    ? ['http://localhost:3000', 'http://127.0.0.1:3000']
    : []),
]);
app.use('/api/*', cors({
  origin: (origin) => (ALLOWED_CORS_ORIGINS.has(origin) ? origin : null),
}));

// Cheap browser-side hardening. No CSP yet: templates carry inline scripts.
app.use('/*', async (c, next) => {
  await next();
  c.res.headers.set('X-Content-Type-Options', 'nosniff');
  c.res.headers.set('X-Frame-Options', 'SAMEORIGIN');
  c.res.headers.set('Referrer-Policy', 'strict-origin-when-cross-origin');
});

// Cache-Control: immutable for hashed asset URLs (?v=...), short TTL for HTML.
// Registered early so it wraps all downstream routes/handlers.
app.use('/*', async (c, next) => {
  await next();
  if (c.req.method !== 'GET' || !c.res || c.res.status !== 200) return;
  if (c.res.headers.has('Cache-Control')) return;

  const path = c.req.path;
  const hasVersion = c.req.query('v');

  if (hasVersion && /\.(css|js|png|jpe?g|gif|webp|svg|woff2?|ico)$/i.test(path)) {
    c.res.headers.set('Cache-Control', 'public, max-age=31536000, immutable');
    return;
  }
  if (path === '/' || path === '/research' || path.startsWith('/blog') || path.startsWith('/digests') || path.endsWith('.html')) {
    c.res.headers.set('Cache-Control', 'public, max-age=300, must-revalidate');
    return;
  }
  if (/\.(png|jpe?g|gif|webp|svg|woff2?|ico)$/i.test(path)) {
    c.res.headers.set('Cache-Control', 'public, max-age=86400, must-revalidate');
  }
});

// Pepper: the visitor chat and David's inbox. See server/pepper/web.ts.
app.route('/api/pepper', pepper);
app.get('/m/:token', continuePage);
startBuilder(); // Pepper works on his dog house through the day
if (Bun.env.PEPPER_TELEGRAM_BOT_TOKEN && Bun.env.PUBLIC_BASE_URL?.startsWith('https://')) {
  registerWebhook(`${Bun.env.PUBLIC_BASE_URL.replace(/\/$/, '')}/api/pepper/telegram`)
    .catch(e => console.error('pepper telegram webhook registration failed:', e));
}

// Rendered pages. These must stay ahead of serveStatic so nothing can serve an
// unrendered template, and the templates live outside public/ so there is
// nothing unrendered to serve in the first place.
const HTML_HEADERS = { 'Content-Type': 'text/html; charset=utf-8' } as const;

app.get('/', (c) => c.body(homePage(), 200, HTML_HEADERS));
app.get('/index.html', (c) => c.body(homePage(), 200, HTML_HEADERS));

app.get('/research', (c) => c.body(researchPage(), 200, HTML_HEADERS));
app.get('/research/', (c) => c.redirect('/research', 301));

// Analytics dashboard (admin-gated)
app.use('/api/admin/*', adminAuthRateLimit);
app.get('/api/admin/analytics/summary', handleAnalyticsSummary);
app.get('/api/admin/analytics/insights', handleAnalyticsInsights);
app.get('/api/admin/analytics/deep', handleAnalyticsDeep);
app.get('/analytics', serveStatic({ path: './public/analytics.html' }));

// Public blog routes
app.get('/blog', blogIndex);
app.get('/blog/rss.xml', blogRss);
app.get('/blog/sitemap.xml', blogSitemap);
app.get('/blog/:slug/assets/:path{.+}', blogAsset);
app.get('/blog/:slug', blogPost);

// Public digest routes
app.get('/digests/hn', hnDigestIndex);
app.get('/digests/hn/rss.xml', hnDigestRss);
app.get('/digests/hn/sitemap.xml', hnDigestSitemap);
app.get('/digests/hn/:slug', hnDigestPost);

// Health check
app.get('/api/health', (c) => c.json({
  status: 'ok',
  timestamp: Date.now(),
  connections: liveStats(),
}));

// Deployment identity. scripts/smoke.ts compares this against the local
// checkout, so a stale deploy fails verification even when every route is 200.
app.get('/api/version', (c) => c.json({
  fingerprint: FINGERPRINT,
  files: FINGERPRINT_FILES,
  startedAt: STARTED_AT,
}));

// Fix HEAD requests for XML files (Hono serveStatic bug workaround)
// Google Search Console uses HEAD requests to check sitemaps before fetching
// Without this, serveStatic returns content-length: 0 for HEAD requests
app.use('*', async (c, next) => {
  if (c.req.method === 'HEAD' && c.req.path.endsWith('.xml')) {
    let relPath = c.req.path;
    try {
      relPath = decodeURIComponent(relPath);
    } catch {
      return c.notFound();
    }
    const stripped = relPath.replace(/^\/+/, '');
    if (!stripped || stripped.includes('\0') || stripped.split(/[\\/]/).includes('..')) {
      return c.notFound();
    }
    const normalized = normalize(stripped);
    const resolved = resolve(PUBLIC_ROOT, normalized);
    if (!resolved.startsWith(PUBLIC_ROOT + '/')) {
      return c.notFound();
    }
    const file = Bun.file(resolved);

    if (await file.exists()) {
      return new Response(null, {
        status: 200,
        headers: {
          'Content-Type': 'application/xml',
          'Content-Length': file.size.toString(),
          'Cache-Control': c.req.path.includes('sitemap') ? 'public, max-age=3600' : 'public, max-age=86400',
        },
      });
    }
  }

  await next();
});

// Serve static files (CSS, JS, images)
app.use('/*', serveStatic({ root: './public' }));

// Fallback to the rendered homepage for SPA routing
app.get('/*', (c) => c.body(homePage(), 200, HTML_HEADERS));

const port = parseInt(Bun.env.PORT || '3000');
console.log(`🚀 Server running on http://localhost:${port}`);

export default {
  port,
  fetch: app.fetch,
  idleTimeout: 255, // Max allowed by Bun for SSE connections
};
