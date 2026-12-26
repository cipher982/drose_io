# Pepper

Pepper (a boy, he/him; a maltipom) is the homepage dog and David's front desk.
Visitors chat with him; he answers from public site content only, never speaks
for David, and carries messages to David when asked. David answers from
Telegram. There is no admin page.

Pepper faces the world only. Two neighbours share the name and are not this:
- **Pepper Place** — `drose.io/pepper/` is a separate photo-album app (repo
  `pepper-place`, container `pepper`), routed by Caddy before this site.
- **The Longhouse bot** (`@Longhouse_drose_bot`, repo `~/git/zerg/supervisor`)
  is David's private bot for his own agent sessions. Kept separate on purpose
  (2026-09-25): an agent that reads strangers' messages must not steer his work.

```
 web chat (/api/pepper/chat)  ─┐                              ┌─► live page (SSE /api/pepper/stream)
 email  pepper@agents.drose.io ─┼─► data/pepper/conversations ─┼─► email (SES)
 telegram (visitor or desk)   ─┘     one file per visitor      └─► telegram (visitor chat, David's desk)
                                           deliver.ts decides where each message goes
```

`server/pepper/`, one file per job:

- `conversation.ts` — the only store. `data/pepper/conversations/<visitorId>.jsonl`
  (messages plus relay/contact/telegram-linked events) and
  `data/pepper/visitors.json` (token, email, Telegram chat, desk topic). One
  token per visitor is the `/m/<token>` link, the Telegram `start=` payload,
  and the reply address `pepper+<token>@agents.drose.io`. David's inbox is
  computed: a visitor waits on David when a relay is newer than his last reply.
- `pepper.ts` — prompt, site knowledge, the OpenAI call (`gpt-5.2`, override
  with `PEPPER_MODEL`). Costs money per turn; limits are in `web.ts`.
- `deliver.ts` — the only place that knows the channels: relay to David,
  record contact, deliver David's reply everywhere the visitor can be reached.
- `web.ts` — every HTTP route. `email.ts` and `telegram.ts` — one channel each,
  in and out.

Channels:

- **Email** is AWS SES both ways on `agents.drose.io` (its own MX record;
  drose.io's MX stays with Google). Inbound: SES receipt rule → SNS →
  `POST /api/pepper/email/<PEPPER_WEBHOOK_SECRET>`. The webhook also checks
  the TopicArn and AWS's signature on every message (`verifySns`).
  That secret lives in a URL, so it opens nothing else: Telegram has its own
  (`PEPPER_TELEGRAM_WEBHOOK_SECRET`).
- **Telegram**: the bot's webhook is `POST /api/pepper/telegram`, registered at
  boot from `PUBLIC_BASE_URL`. David's private group "Pepper's Desk" has one
  topic per visitor; replying in a topic answers that visitor.
- **Sauron** watches `/api/pepper/history` (store readable); keep its shape.
  Nothing watches for a relay Telegram never received (`status: 'failed'` in the
  conversation file): the stale-unread watchdog and `/api/admin/inbox/health`
  were removed 2026-09-28, since they paged on every note David had seen but not
  answered.

Env (Infisical `ops-infra/prod`): `OPENAI_API_KEY`, `PEPPER_SES_ACCESS_KEY_ID`,
`PEPPER_SES_SECRET_ACCESS_KEY`, `PEPPER_WEBHOOK_SECRET`, `PEPPER_SNS_TOPIC_ARN`,
`PEPPER_TELEGRAM_WEBHOOK_SECRET`, `PEPPER_TELEGRAM_BOT_TOKEN`, `PEPPER_TELEGRAM_BOT_USERNAME`,
`PEPPER_TELEGRAM_DESK_CHAT_ID`, `PEPPER_TELEGRAM_DAVID_USER_ID`,
`PUBLIC_BASE_URL`; optional `PEPPER_MODEL`, `PEPPER_MAIL_FROM`,
`PEPPER_LONGHOUSE_TOKEN` (the fleet window; dark without it).

`data/` is a bind mount on clifford, not in the image, and excluded from
deploys. It holds real visitor conversations: never "clean it up".
`scripts/migrate-threads-to-pepper.ts` converted the old `data/threads` inbox.


**Pepper's home.** `public/assets/js/pepper.js` is one component: a glass
habitat fixed bottom-right where the sprite lives (wanders a little, sits, naps,
watches the cursor, runs off with a relayed note and back with David's letter),
and the chat panel that grows out of it. The whole habitat is the button. Under
`prefers-reduced-motion` he sits still. What he says is written by the model from live signals, never canned:
- `POST /api/pepper/hello` (`server/pepper/hello.ts`): the arrival thought. It
  gets four checked traits (timezone, language, phone or not, browser; nothing
  finer, see `cleanTraits`), local time, referrer, what they read before, their
  marks on the dog house and what changed on it since they were last here, what
  Pepper already said to them and to everyone lately, the site pulse, his mood,
  and two random angles. It also remembers the visit in `data/visitors/`;
  thoughts (page, angles, thought) are logged to `data/pepper-logs/`.
- `GET /api/pepper/day` (`server/pepper/day.ts`): his mood and status lines per
  activity, one model call every 20 minutes shared by all visitors. A status
  only ever describes what the sprite is doing in that activity.
- `GET /api/pepper/fleet` (`server/pepper/fleet.ts`): David's agents right now
  from Longhouse's wall endpoint, which has live presence: live and running is
  working, live and idle is waiting on David. Named only when the repo is a
  PUBLIC cipher982 repo (GitHub API list): a GitHub remote wins, else the
  checkout folder `~/git/<name>`; `~/git/zerg` (Longhouse plus its private
  control plane) is named "longhouse" for the product, and a private remote
  inside it stays private. Zeta work never leaves the module. Everything not provably public is
  one count, "other projects" (never "private": many are public-repo sessions
  that report no remote); Zeta is not even counted. It also carries the last
  day's commits on public repos from GitHub (first lines and links, what anyone
  browsing the profile sees). Rule: everything in the snapshot can reach the
  chat and be repeated verbatim, so it must be fine to publish. Counts, repo names, providers
  and timings only, never titles or text. Polls at most once a minute and only
  while someone is looking. The chat gets it too (`fleetForChat`), so "what is
  David working on?" is answered from it. Needs `PEPPER_LONGHOUSE_TOKEN` (device token
  `drose-web-pepper`; device tokens are account-wide, so revoke it from
  Longhouse's Devices page if it ever leaks).
- Fixed strings are limited to system states (delivery, contact card, errors).

**Pepper's dog house.** `server/pepper/world.ts` is his long-running project: a
dog house built over days from items and design ideas visitors give him (in chat,
or the "help him" palette in the panel). It is an append-only log in
`data/pepper/world/log.jsonl`; the world is a replay of it. Only a closed
catalog of items, colors and roof styles is accepted, so no visitor text is ever
shown to anyone else. A builder tick in the server works a step every 20-60
minutes, and when nobody has brought anything for a day he forages what he needs.
`public/assets/js/pepper.js` draws it as pixel art next to him, with one line on
the home ("dog house · needs 2 planks") that opens the palette. Every build step
names the gift it used (`source`), so undoing a gift also undoes the step built
with it, and a gift traces to the part it became (`marksBy`). A returning visitor
sees their own mark and what changed since they last looked; Pepper's chat and
hello remember it too, lightly (at most once, never a recital). Gifts are capped
per visitor, per IP (8/day, `web.ts`) and globally (60/day). The city label
comes only from a real IANA timezone. David controls it from the General topic
of Pepper's Desk: `/world`, `/undo <id>`, `/pause`, `/resume`,
`/give <item> [color]`.

**Analytics.** `/analytics` is a custom dashboard reading the Umami HTTP API
(`server/api/analytics.ts`, admin-gated), with an optional raw collector at
`ANALYTICS_COLLECTOR_URL`. It logs into Umami with admin credentials from env
and caches a token. Umami itself runs as a separate manual-app on clifford.
Treat pageview numbers as lower bounds: the per-path data is top-pages per
interval, so a missing post is not proven to be zero.
