# Task: Wealth Tracker

Build a tool that tracks how much the player's stash is worth: it snapshots
chosen stash tabs, prices the items with poe.ninja, and shows how much the
player gains per hour, while playing and over the whole league. Think
[WealthyExile](https://wealthyexile.com)'s stash tracking ("currency per
hour, … tab breakdowns, … snapshots over time"), on the overlay.

Path of Exile 2 has no stash API yet; Path of Exile 1 has. The tool is
built for both, so it works for PoE 1 today and for PoE 2 as soon as GGG
opens the API, without a rewrite.

It needs new framework features first: a connection to the player's Path of
Exile account and a client for GGG's API. Both are framework API, so other
tools can use them, e.g. for characters or leagues.

## Background

Researched in December 2026. Re-check before building, as GGG's API changes.

**GGG's API** ([reference](https://www.pathofexile.com/developer/docs/reference),
[authorization](https://www.pathofexile.com/developer/docs/authorization),
[overview](https://www.pathofexile.com/developer/docs)):

- Stashes: `GET /stash[/<realm>]/<league>` lists the tabs, `GET
  /stash[/<realm>]/<league>/<stash_id>[/<substash_id>]` returns one with its
  items. Scope `account:stashes`. Marked **PoE 1 only**: the realm is the PC
  default, `xbox` or `sony`, not `poe2`.
- Already open for PoE 2 (`realm` `poe2`): leagues (`GET /league`), the
  account's leagues (`GET /account/leagues`), characters (`GET /character`),
  and GGG's Currency Exchange (`service:cxapi`, confidential clients only).
- A desktop app must use a **public OAuth client**: Authorization Code with
  PKCE (S256) and a local redirect such as `http://127.0.0.1:8080/callback`.
  Access tokens last 10 hours, refresh tokens 7 days. Rate limits are shared
  by all public clients, and users see a warning that the app can't be
  verified. No `service:*` scopes.
- **GGG doesn't take new applications at the moment** ("We are currently
  unable to process new applications"), so poetk has no client ID yet.
- Every request needs `User-Agent: OAuth {clientId}/{version} (contact:
  {contact})`. Limits are dynamic, announced in `X-Rate-Limit-Policy`,
  `X-Rate-Limit-Rules`, `X-Rate-Limit-{rule}` and `…-State` headers
  (`hits:period:restriction`), with `Retry-After` on 429. Many 4xx
  responses in a short time get the app restricted.
- Terms: only documented endpoints; show "This product isn't affiliated
  with or endorsed by Grinding Gear Games in any way."; no credentials in
  the distributed app.
- Items carry `name`, `typeLine`, `baseType`, `stackSize`, `rarity`,
  `frameTypeId`, `identified`, `ilvl`, mods and properties; tabs carry `id`,
  `name`, `type`, `index`, `children` (folders, sub-tabs) and `items`.

**poe.ninja** (its API page refuses automated reading, so this comes from
search results; confirm the exact URLs when building):

- PoE 1: `currencyoverview` and `itemoverview` with a `league` and a `type`
  (Currency, Fragment, Scarab, UniqueWeapon, …), priced in chaos.
- PoE 2: currency through an "exchange overview" (path to confirm); uniques
  in their own categories, estimated from the trade site.
- PoE 2 data updates about hourly.

## Decisions

| Topic | Decision |
| ----- | -------- |
| Games | PoE 1 and PoE 2. The league picker offers both games' leagues; PoE 2 stashes work once the API allows them, until then the tool says so. |
| Login | Framework feature, shared by all tools: OAuth with PKCE as a public client. The client ID is an option on the General page, prefilled once poetk gets one; until then a player with an approved public client can enter theirs. |
| Snapshots | Of the stash tabs the player chooses, on demand and every *n* minutes while a session runs. |
| Storage | SQLite in the tool's data folder (Python's `sqlite3`), with an export of snapshots as JSON. |
| Prices | poe.ninja, behind an interface so other sources can be added. The prices used are stored with each snapshot, so old snapshots keep their worth. |
| Main currency | Configurable: Divine Orb by default; Exalted Orb, Chaos Orb. All worths are shown in it. |
| Passive panel | The session's gain per hour in the main currency, plus the current worth and the session's length. |
| Sessions | Start and stop; the per-hour rate covers the running session. |
| Breakdown | Items gained and lost between two snapshots, biggest value first, with a threshold that hides cheap items. |
| Chart | The worth of every snapshot over the league, with sessions marked. |

## Framework work

Each part is its own feature with its own commit, tests and docs, before
the tool.

### 1. Requests in the background

Network requests must never freeze the overlay. Add an asynchronous HTTP
client to the framework, e.g. on `QNetworkAccessManager`, that calls back
on the Qt event loop with the response or an error. Tests use a fake
transport with recorded responses; no test touches the network.

### 2. GGG's API client

`poetk.poe_api` (name to decide), on top of 1:

- Sends the User-Agent GGG asks for, with the client ID and poetk's version.
- Reads the rate limit headers of every response and holds back requests
  that would break a rule; honours `Retry-After`. Several tools share it,
  so the limits are counted once.
- Turns errors into clear results: not connected, token expired, forbidden
  (e.g. PoE 2 stashes before GGG opens them), rate limited, server error.
  Never retries a 4xx blindly, as that gets the app restricted.
- Typed results for the endpoints poetk uses: leagues, account leagues,
  stash list, stash tab with items. Realm `pc`, `xbox`, `sony` or `poe2`.

### 3. Account connection

`ToolContext.account` (name to decide):

- **Connect** opens the browser at GGG's authorize URL with PKCE and a
  `state`, receives the code on a local loopback server
  (`http://127.0.0.1:<port>/callback`), exchanges it for tokens, and shows
  a short "You can close this tab" page.
- Tools declare the scopes they need (`account:stashes`,
  `account:leagues`, …); Connect asks for all enabled tools' scopes.
- Tokens are kept in the operating system's credential store, not in
  `config.json`, e.g. with the `keyring` package (to decide; it needs a fake
  in tests and on Linux CI). The access token is refreshed with the refresh
  token while that is valid (7 days for public clients); after that the
  player connects again.
- The General page gets an *Account* section: the client ID option, a
  Connect / Disconnect button, and who is connected. Tools see
  `is_connected` and `on_connection_changed`.
- The not-affiliated notice from GGG's terms goes on the About page.

### 4. A chart widget, maybe

The tool needs a simple line chart. PySide6-Essentials has no QtCharts, so
draw it with `QPainter`. Put it in `poetk.widgets` if other tools could use
it (e.g. the Speedrun Timer's splits), else in the tool.

## The tool

Entry point `wealth-tracker`, name *Wealth Tracker*.

### Options

| Field | Type | Default | Meaning |
| ----- | ---- | ------- | ------- |
| `league` | league (picker) | the current challenge league | Which league's stash to track, PoE 1 or PoE 2. |
| `interval_minutes` | int, 5–120 | 15 | Minutes between snapshots in a session. The tool may wait longer when the rate limits ask for it. |
| `main_currency` | Divine / Exalted / Chaos | Divine | The currency worths and rates are shown in. |
| `hide_below` | float | 1 (in the main currency… or chaos, to decide) | Items worth less in total are hidden in the breakdown. |
| `toggle_hotkey` | `Hotkey \| None` | `None` | Shows or hides the passive panel. |
| `snapshot_hotkey` | `Hotkey \| None` | `None` | Takes a snapshot now. |

The tabs to track are chosen on the panel, from the stash list, not in the
options, as they depend on the league and change during it.

### Snapshots

- A snapshot lists the chosen tabs (one request), then fetches each chosen
  tab with its items (one request each, sub-tabs and folders included).
- Items are counted per *item kind*: stackables by `baseType`
  (`stackSize` summed), uniques by `name` and `baseType`, gems by name and
  level, the rest by `baseType`. Rules to refine with real data.
- Each kind gets its unit price from the price source, converted to the main
  currency. Kinds without a price count with worth 0 and are listed as
  unpriced, so the worth never pretends to be complete.
- A snapshot that fails halfway is discarded, not stored half.

### Prices

- `PriceSource` interface: prices for a league, in a reference currency,
  with their age. First implementation: poe.ninja for PoE 1 and PoE 2.
- Prices are cached per league and refreshed hourly (poe.ninja's own pace),
  not per snapshot.

### Sessions and the rate

- **Start session** takes a snapshot right away and then one every
  `interval_minutes`; **Stop session** takes a last one.
- The rate is the change of worth per hour over the session: the slope of
  the session's snapshots (least squares), so one odd snapshot (e.g. items
  in the inventory instead of the stash) doesn't swing it much. Before two
  snapshots there is no rate.
- Snapshots also run outside sessions when the player asks for one.

### Panels

- **Passive panel** (the main panel): e.g. "+12.4 div/h · 1 h 25 min ·
  worth 2,345 div", and the session state. Hidden or minimised like any
  panel.
- **Interactive panel(s)** (on demand, like the Clipboard's): connection
  state, the league, the stash tabs as a checklist, Start/Stop session,
  Snapshot now, the list of snapshots, the breakdown between two chosen
  snapshots (default: the session's first and last), the chart, and Export.

### Storage

SQLite at `<data folder>/wealth.sqlite3`:

- `snapshot(id, realm, league, taken_at, session_id, worth, currency)`
- `snapshot_item(snapshot_id, kind, name, count, unit_price)`
- `session(id, realm, league, started_at, stopped_at)`
- Prices are stored per snapshot item (`unit_price`), so the breakdown and
  chart don't depend on today's prices.

Export writes chosen snapshots, or a session, as JSON.

## Testing

- No network in tests: the HTTP client takes a fake transport; GGG and
  poe.ninja responses are recorded JSON fixtures, trimmed and anonymised.
- The OAuth flow is tested with a fake browser that calls the loopback
  server, and a fake token endpoint.
- Rate limiting is tested with fake headers and a fake clock.
- The tool is tested through `ToolTester` with a fake account and fake
  sources, as in the other tools.

## Order of work

1. Background HTTP client (framework).
2. GGG API client with rate limits (framework).
3. Account connection and the General page's *Account* section (framework).
4. Tool: league picker, tab list, snapshot on demand, storage.
5. Prices from poe.ninja, worth per snapshot.
6. Sessions, the passive panel's rate, snapshots on a timer.
7. Breakdown between snapshots.
8. Chart.
9. JSON export, docs, README.

## Open questions

- GGG's application process: when it reopens, apply for poetk's public
  client and prefill its ID.
- poe.ninja's PoE 2 endpoints: confirm the exact URLs and categories, and
  whether poe.ninja asks API users for anything (attribution, limits).
- Whether public clients get refresh tokens; GGG says refresh tokens "must
  always be stored in a secure manner server-side" and can be turned off.
  Without them, the player connects again every 10 hours.
- Whether `GET /character` with `realm=poe2` returns the inventory; if so,
  character inventories could be counted too, later.
- The token store: `keyring`, or Windows' own credential store via `ctypes`.
