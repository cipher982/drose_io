# drose.io

Portfolio, writing, and Pepper, the visitor agent. Bun + Hono, no build step. Downtime is cheap; wrong
content is expensive.

```bash
make dev      # :3000
make test
make deploy   # deploy the working tree to clifford, then verify it
make smoke    # does production match this checkout
make energy   # what an open tab costs
```

`make deploy` ships uncommitted changes and needs no push. A smoke fingerprint mismatch means the deploy
failed partway; a matching fingerprint with an asset mismatch points at the route or Cloudflare.

## Content

- A post is `content/blog/<slug>/meta.json` plus `index.html` (a fragment, not Markdown); assets in `assets/`,
  then `make optimize-images`. `server/blog/loader.ts` states the fields. The index, RSS, sitemap and
  homepage list derive from `meta.json`.
- To unpublish, set `status` to `draft`; do not delete or stub. Preview: `?preview=1` with the admin bearer.
- A full rewrite gets a new `publishedAt` and keeps the slug; a revision gets `updatedAt`.
- Automated content goes in its own collection (`content/digests/`), not `content/blog/`.
- A figure with numbers needs a generator in `scripts/figures/` (Python, `uv`) citing its source: one chart
  shipped with a made-up 400x error. Check papers, model names and benchmark numbers at the source.

## Traps

- `data/` is a bind mount holding real visitor conversations. Never clean it up.
- An unanchored `data/` in an ignore or rsync pattern matches at any depth; that once 404'd assets for months.
- Keep `TRACKED_DIRS` in `server/fingerprint.ts` in step with the Dockerfile, or a stale deploy passes.
- The origin drops every connection not from Cloudflare, on purpose: Pepper's rate limits trust
  `CF-Connecting-IP`. Cloudflare can keep serving deleted assets.
- Every animated frame redraws the page's backdrop blurs. Loops step on one shared 1/12 s clock and stop when
  `html[data-energy]` is `calm` or `still`; check with `make energy`.
- `templates/` stays outside `public/`, or raw markers get served. `win98-theme.css` is the current theme.
- `analytics.drose.io` (Umami) must stay public for embedded scripts. Pageviews are lower bounds.

## Pepper

Read `docs/pepper.md` before changing `server/pepper/`. He answers from public site content only and never
speaks for David. Anything in the fleet snapshot can be repeated to a visitor, so it must be fit to publish;
Zeta work never appears in it. `drose.io/pepper/` (repo `pepper-place`) and the Longhouse Telegram bot are
different things.
