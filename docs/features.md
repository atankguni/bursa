# Features

## Market data

- **Multi-index tracking**: LQ45, IDX30, JII, ISSI, IDXHIDIV20, IDXBUMN20.
  Selecting several indices filters to stocks present in **all** of them (AND).
- **Live prices**: batched Yahoo Finance fetch with rate-limit protection, refreshed every 3 minutes.
- **Market overview**: **33 IDX stock indices** (indeks saham), including IHSG, LQ45, IDX30, IDX80,
  Kompas100, JII/JII70/ISSI, all 11 sector indices, ESG/thematic indices and boards. They appear as headline cards
  plus grouped, change-tinted tiles. IHSG/LQ45/JII charts go back decades; the others build
  up daily. Also shows breadth, top gainers/losers and a sector-performance view. IHSG is always
  visible in the top bar.
- **Market clock**: a navbar indicator (dot + label) shows whether IDX is
  **Open / Pre-open / Break / Closed** (sessions + holidays), and the background
  sync uses the same clock.
- **Special monitoring**: stocks on IDX's Papan Pemantauan Khusus get a warning badge
  everywhere and their signals are capped at Hold. Boards, IPOs and official share
  counts come from the IDX listing, refreshed weekly.

## Stocks and charts

- **Search**: find any symbol from the navbar (IDX by default); ⌘K / Ctrl+K or "/"
  jumps to it, ↑/↓ and Enter pick a result. A result opens in the detail modal. New tickers are auto-added to the tracked universe
  (not your watchlist).
- **Browse IDX**: the full IDX catalog (~960 listed stocks) with search, pagination and a
  Track toggle. Tracked stocks get intraday updates; clicking a row opens the detail modal.
- **Stock pop-up**: price and change, then the latest day's open / high / low / volume and
  a **52-week range** bar showing where the price sits. **Record trade** (the trade form
  with the stock and price filled in) and **Alert** (a price, % move, signal or dividend
  alert) open on top of it, next to Watch.
- **Charts**: line (default) or candlestick, daily (1d) and intraday (1m), 1M–Max spans, an
  optional **vs IHSG** overlay (% change) and stock-split markers, via Lightweight Charts.
  The chart fills the pop-up. A **legend** above it reads out the bar under the cursor
  (date, open / high / low / close, change, volume, moving averages) or the latest one,
  and the **change across what's on screen** (with IHSG's, when compared), updated as
  you zoom or scroll. The Portfolio and index charts have the same legend.
- **Chart indicators** (one **Indicators** menu, each with its colour): MA 20/50/200 in
  amber / pink / cyan, volume, and RSI in its own pane below the price (it scrolls and
  zooms with it; drag the line between them to resize). Turning one on or off keeps your
  zoom.
- **Relative valuation**: where current PBV/RoE sit within the stock's own history.
- **Dividends**: dividend history, trailing yield, and projected annual income for holdings.
- **Company**: a detail tab with the company description, sector/industry, employees,
  HQ/website, and the **board & management** (directors) list.

## Signals and screening

- **Recommendation**: an explainable, cross-sectional **factor score** (Quality, Valuation,
  Growth, Momentum, Health) → rating + conviction, with a factor breakdown and
  plain-language reasons. Ratings read **Very positive / Positive / Neutral / Negative /
  Very negative**: a rank against the other stocks, not buy/sell advice (the API keeps
  the codes Strong Buy … Avoid). Investor style tops out at **Positive**: in the 5-year
  backtest its highest scores (often the very cheapest stocks) did no better than the
  next band, so "Very positive" would overstate the evidence. It appears on **Home** (sortable column, "Positive only"
  filter, buy-signal counts) and the **Watchlist**, plus a detail tab.
  - Only stocks with fundamentals are rated.
  - Thinly traded names (< Rp 1bn/day median traded value) are capped at Hold.
  - Financials skip leverage-based Health.
- **Investing style**: choose **Investor** (default, fundamentals-led factor score) or
  **Trader** (swing, 1–4 weeks: price stability and setup near the 20-day high).
  Trader mode can rate liquid stocks without fundamentals. The choice is stored on the server.
- **Screener**: rank/filter the tracked universe by score, PBV, RoE, sector, or
  "Positive signals only", with pagination. Stocks without a price in about the last
  year (long suspended, or not served by Yahoo) aren't listed, and don't count as
  missing data; they come back once prices arrive. Data health still counts them. **Sync missing** backfills fundamentals
  (PBV/RoE/sector) in a capped, throttled background job (never-tried stocks first, then
  the ones tried longest ago). **Sync all** runs a paced job over every stock never tried
  and can be cancelled; once every missing stock has been tried (the provider had no
  statements for them) it is off, the count says "(all tried)", and Sync 40 retries them.

- **Track record**: the signal tab shows how often each rating beat the typical
  (median) stock over the next 3 months (investor) or 4 weeks (trader), 50% being a
  coin flip, with the current rating highlighted:
  - **Backtest**: the model replayed over 5 years of prices, with the overall edge in
    words and the years it didn't work.
  - **Live record**: each trading day's ratings are saved at the close and checked once
    the horizon has passed (first results about 5 weeks / 3 months after recording starts).

Signals are heuristics, **not financial advice**. Measure changes with the point-in-time
backtest (see [Development](development.md#signal-backtest)).

## Accounts

- **Invite-only**: every page needs a signed-in user. Admins invite people by email
  from **Users & invites**; the invite link is shown to copy, and also emailed when
  email is set up.
- **Your own data**: watchlist, portfolio, alerts, investing style and assistant
  settings belong to each user. Market data (prices, fundamentals, indices) is shared.
- **Email + password** sign-in. Change your password in Settings → Security (other
  devices are signed out). Forgot it? Get a reset link by email, or from an admin.
- **Strong passwords**: at least 12 characters and hard to guess. A strength meter on
  every new-password form explains what to improve; common passwords, keyboard runs,
  repeats and passwords built from your name, email or "bursa" are refused, as are
  passwords leaked in data breaches. Passwords set before the policy are checked at
  sign-in: admins must change a weak one before continuing, other users see a reminder.
- **Two-factor authentication**: an authenticator app (QR setup), email codes and
  single-use recovery codes, with "remember this device" for 30 days. Required for
  admins, optional for others. Security changes (password, 2FA, a recovery code used)
  are emailed to the user when email is set up.
- **Screen lock**: after 15 minutes without use (choose Off, 5, 15, 30 or 60 in
  Settings → Security, for every user including admins) the app locks and asks for the
  password, without a 2FA code. Enforced by the server, shared by all tabs; **Lock
  now** is in the account menu.
- **Profile** (Settings → Profile): change your name; change your email through a
  link sent to the new address (it changes only when the link is opened, and the old
  address is told). Shows your role and when you joined.
- **Your data** (Settings → Your data): **clear my portfolio** (transactions, cash and
  notes; the watchlist and alerts stay) or **delete my account**, each after your
  password; deleting also asks you to type DELETE. The only admin can't delete theirs.
- **Admins** also manage users (role, disable, delete, reset 2FA), start data syncs, track new
  symbols, and see data health, email and Telegram setup.

## Personal tracking

- **Watchlist**: add/remove stocks; yearly figures (shares, revenue, net income, assets,
  liabilities, equity) with derived **PBV** and **RoE**. Sorted by ticker by default;
  every column is sortable.
- **Portfolio**: record buy/sell transactions (**in lots**: 1 lot = 100 shares, with a
  shares toggle). Shows holdings with average-cost **P/L**, allocation weights, day change,
  realized P/L and a portfolio value curve. A **hide values** toggle masks amounts
  when others can see your screen.
- **Trading costs** (Settings → Investing): your broker's buy fee, sell fee (incl. the
  0.1% sales tax) and dividend tax; defaults 0.1513% / 0.2513% / 10%. New transactions
  pre-fill their fee from them (editable), and the portfolio shows:
  - P/L **after selling costs** (what selling everything now would leave);
  - **dividends received**: cash dividends on shares held before each ex-date, after tax;
  - **total return**: P/L after selling costs + realized P/L + dividends;
  - estimated annual income after tax.
- **Cash (RDN)**: record the money you move into and out of your trading account;
  Bursa works out the rest from your trades and dividends. Buys take cash on the
  trade date, sales arrive at T+2 (shown as "settling" until then), dividends after
  tax. It shows the account value (shares + cash) and the gain on the money you put
  in, and after a year a money-weighted annual return (XIRR), which isn't flattered
  or hurt by when you added money. If you held shares before you started recording,
  add an opening deposit for what they cost, or cash shows below zero.
- **Rights issues and bonus shares** (Add transaction → Type): an exercised rights issue
  (HMETD) is recorded as shares received at the exercise price, and blends into the
  average cost; bonus shares or a stock dividend as free shares, which keep the total
  cost and lower the average. Bursa refuses bonus shares that the market data already
  shows as a stock split (it applies those automatically). Selling unexercised rights
  isn't covered.
- **Buy calculator** (Portfolio → **Buy…** on a holding): lots and price in, out come
  the cash needed with the buy fee, the new average cost, and the break-even price
  before and after (the lowest valid IDX price where selling everything returns your
  money after the sell fee and tax). With cash tracked, **Max** fills in the lots your
  available cash buys. **Record this buy** opens the transaction form, filled in.
- **Holding notes** (the note icon next to a ticker): why you own it, a target and a
  stop price, and a review date (+1/3/6/12 months). On the review date, or when the
  last close reaches the target or the stop, the icon turns amber, a line above the
  holdings lists it, and the daily email has a "time to look again" section.
- **Sell calculator** (Portfolio → **Sell…** on a holding): pick the lots and price
  (default: all whole lots at the last price, checked against IDX's price steps) and
  see the sale value, the fee and tax at your sell rate, the **cash you receive**,
  when it arrives (T+2 trading days, IDX holidays included), and the profit or loss
  against your average cost. **Record this sale** fills in the sell transaction. The
  holdings table also shows **Net if sold** for every position. An estimate: the
  actual price and your broker's fee rounding can differ slightly.
- **Tax summary** (Portfolio → **Tax summary**, `/portfolio/tax`): a year's figures for
  the SPT Tahunan, printable and as CSV:
  - shares held on 31 December, with the year acquired, the **acquisition cost** (harga
    perolehan, buy fees included) and the year-end close and market value;
  - cash dividends (by ex-date): gross, tax at your dividend rate, net;
  - share sales: sale value, the 0.1% final tax, fees and realized P/L.

  Shares and prices are as they were then, before later splits. The current year is
  marked provisional until 31 December. A worksheet from your recorded trades, not tax
  advice: check it against your broker's annual statement.
- **Portfolio analytics**:
  - **Return vs IHSG** (or LQ45 / JII, Settings → Investing), time-weighted so buys and
    sells don't count as gains, with dividends (after tax) counted as income. The index
    itself is price only (no dividends).
  - A **risk view**: diversification, sector exposure, beta vs IHSG, an "if IHSG
    falls 10%" stress test and max drawdown. It warns above your **limits** for one stock
    (default 25%) and one sector (40%), set in Settings → Investing.
  - **Dividend income per month** (Income tab): net of tax, the last 12 months
    received and the next 6 expected, as a bar chart.
  - An **expected dividend calendar**, projected from last year's ex-dates.
  - Holdings are **split-adjusted** automatically.
- **Alerts**: price-above/below, %-change, signal-change, **dividend coming up**,
  **company news** (see News) and **big move in what drives it** (see Economy) rules
  with in-app notifications (navbar bell) and optional **Telegram** delivery (admins'
  alerts). Rules are evaluated after each market sync. A dividend reminder fires once,
  N days (default 3) before the estimated **cum date** (the last day to buy and still get
  the dividend: the trading day before the ex-date), projected from last year's ex-date.
- **Alert emails** (opt-in, Settings → Notifications; needs email set up): triggered
  alerts are emailed too, several at once in one email. Optional **quiet hours**
  (Jakarta time, may cross midnight) hold them until the window ends; alerts waiting
  more than a day aren't emailed.
- **Daily summary email** (opt-in, Settings → Notifications; needs email set up): after the
  close on trading days, your portfolio's day and total return, the biggest moves among
  holdings and watchlist, signal changes, dividends expected in the next 10 days and how
  many alerts fired. "Send now" emails a preview.

- **Saved and Undo**: saving a transaction, cash movement, note or alert shows a short
  "Saved" message. Deleting one (or removing a stock from the watchlist) takes effect at
  once with **Undo** for 6 seconds; the delete reaches the server after that, or straight
  away if you close the tab.

## News

- **News** page: business headlines from **CNBC Indonesia**, **ANTARA** and **IDX
  Channel** (their RSS feeds; world news, see World events), fetched by the worker every 30 minutes (06:00-22:00 WIB) and
  kept 120 days. Only the headline, link, time and the feed's short summary are stored;
  the title links to the full story on the source's site.
- Each headline is matched to **IDX stocks** (the code in capitals, the company name, or a
  common short name like BRI, Telkom, Antam; codes that are ordinary words, like EMAS or
  BUMI, need context such as "saham EMAS" or "(EMAS)") and to **topics**: company events
  (results, dividend, rights issue, buyback, suspension, corporate action, AGM), policy,
  economy, commodities and global events.
- Filters: all news (optionally **IDX stocks only**), **my stocks** (holdings and watchlist),
  holdings, watchlist; topic, source and search. Stock codes open the stock.
- **Explain** asks the AI what a headline means: a short summary in English (Indonesian
  terms kept) and, per stock mentioned, the likely effect (positive / negative / mixed /
  unclear) with a reason. It reads only the headline and summary, says so, and is
  context, not a buy or sell call. Made once per headline and then shown to everyone, so
  it uses one assistant question only the first time.
- The stock pop-up has a **News** tab, and its **Signal** tab shows the 3 latest headlines
  next to the rating.
- **Company news** alerts: a headline about a company event mentions the stock (at most 3
  per alert per fetch; old stories resurfacing in a feed don't alert).
- The assistant can read the news (`get_news`; `get_my_news` for your stocks when personal
  data is on) and is told to cite source and date and to treat news as context.

## Government policy

- Headlines that report **government policy or regulation** are tagged with its kind:
  export rules (bans, export duty, hilirisasi, DHE), tax and excise (rates, PPN/PPh,
  cukai, tax holidays), subsidies and incentives, royalties and DMO, import rules and
  tariffs, price controls (HET, fuel and power prices), permits and quotas (RKAB, IUP),
  OJK / IDX rules (POJK, free float, short selling). A plain mention of tax revenue
  doesn't count.
- And with the **parts of the market** they touch: coal, nickel, other minerals, palm
  oil, oil and gas, power, banks, stock-market rules, property, construction, cars,
  tobacco, food, retail, telecoms, healthcare, transport. Each is a fixed group of
  stocks (`backend/news/policy.py`, reusing the macro lists), not an AI guess.
- **News → Policy timeline**: policy headlines by month, filtered by part of the market
  and kind of policy.
- The stock pop-up's **News** tab adds **Policy for its sector**: policy headlines about
  its part of the market, or naming it.
- **Explain** on a policy headline adds **what changed**, **when it starts** (only as the
  news says it; otherwise "not stated"), and **who gains / loses**, limited to the
  groups and stocks Bursa linked to the headline. Explanations made before this are made
  again once for policy headlines.
- Headlines stored before this are tagged by the next news sync.
- **Policy for its sector** alerts fire when a new policy headline is about the stock's
  part of the market or names it. You get one alert per headline, listing every one of
  your stocks it touches, e.g. "Policy for ADRO, PTBA (coal): …". At most 3 headlines
  per news fetch, and only headlines from the last 2 days. Alerts → **Turn on for all
  my stocks** adds one for every holding and watched stock that doesn't have one yet.
- The assistant's news tools take `policy` and `theme`.

## World events

- Headlines about **big global events** are tagged: war and conflict, sanctions, trade
  disputes and tariffs, central banks (the Fed, ECB, BOJ…), China's economy, OPEC and oil
  supply. War words count only in the title, and "trade war" or "price war" isn't a war.
- World news comes from **BBC News**, **Al Jazeera** and **CNBC** (their RSS feeds), kept
  only for headlines about one of these events; Indonesian headlines are tagged too.
- **News → World this week** (or 14 / 30 days), per event: the headline count and the
  latest headlines; **what it moves**: the indicators the event usually moves (oil, gold,
  coal, nickel, copper, CPO, USD/IDR, BI-Rate), the usual direction and why, and how each
  actually moved (1 week; 1 month for monthly ones); the **stocks exposed** through those
  indicators; and **your stocks** (holdings and watchlist) with tailwind or headwind from
  the actual move.
- Events reach IDX stocks **only through the indicators** and their fixed links (see
  Economy and commodities), never directly (`backend/news/world.py`).
- Headlines carry a **World · event** label; the news API filters by `world_event`.
- The assistant reads it with `get_world_events` (and `get_news` takes `world_event`).

## Economy and commodities

- **Market page → Economy and commodities**: coal, nickel, tin, palm oil (CPO), oil
  (Brent), gold, copper, USD/IDR, BI rate and inflation. Each card shows the latest value
  and its date, the change over 1 and 3 months, a year's line, and the stocks it tends to
  move (▲ gain / ▼ lose when it rises). A value older than expected is marked **old**.
- Sources: Yahoo Finance (daily: CPO, oil, gold, copper, USD/IDR), the **World Bank Pink
  Sheet** (monthly averages: coal, nickel, tin; Yahoo has no prices for these), and
  **Bank Indonesia** for the BI rate and inflation, **entered by an admin** in the
  card's details (BI's site refuses automated readers). Fetched at 07:10 and 17:40 WIB.
- **Links to stocks are fixed rules in code** (`backend/macro/indicators.py`), from how
  the businesses earn and spend, never guessed by the AI: coal → coal miners; nickel,
  tin, copper, gold → their miners; CPO → plantations; oil → oil and gas producers (up)
  and airlines (down); a weaker rupiah → dollar exporters (up), importers and banks
  (down); BI rate → banks, property, consumer credit (down); inflation → consumer
  spending and food producers (down). A rule naming a stock beats one by industry,
  which beats one by sector (a plantation filed under "Packaged Foods" counts as an
  exporter, not a food importer).
- The stock pop-up's **Signal** tab shows **What moves this stock**: each linked
  indicator, its change over the last month and whether that was a **tailwind** or a
  **headwind** (under 2%, or 0.1 point, is "little change"). Bursa's rating doesn't use
  these yet.
- **Big move in what drives it** alerts: a linked indicator moves at least N% (default
  5) in a week, or a new monthly value differs that much from the last; the BI rate or
  inflation by 0.25 point. At most every 5 days per alert.
- The assistant reads them with `get_macro` (all indicators, or one stock's drivers).
- News can be filtered **by sector** (headlines that mention a stock in it).

## AI second opinion

- The stock pop-up's **Signal** tab has **AI second opinion**: **buy, hold or sell**
  with low / medium / high confidence, a short summary, **reasons**, **risks**, **what
  would change it**, and the **sources** each point rests on, with dates and links.
- The AI reads only facts Bursa gathers (`backend/advisor/facts.py`), numbered so it
  must cite them:
  - **R**: the rating for your style;
  - **P**: price, 1M / 3M / 1Y return against IHSG, volatility, distance from the
    1-year high and daily traded value;
  - **N**: headlines naming the stock (30 days), with their stored Explain reading;
  - **G**: policy news for its part of the market (90 days);
  - **M**: the economy indicators linked to it and how they moved;
  - **W**: this week's world events that reach it through those indicators.
- Checks on the answer: unknown fact ids are dropped. Confidence is set to low when the
  app can't rate the stock. "Buy / hold / sell" means add / keep / reduce for a stock
  you hold, and buy now / wait / avoid for one you don't. The AI knows which only when
  personal data is on.
- One assistant question per view. Asking again on the same day returns that view
  unless you choose **Ask again** or the price has moved on.
- Every view is kept with the price at the time. **AI views** (`/advice`, "Past views"
  link) shows each one: the change since, the change after 20 trading days, IHSG over
  the same days, and whether it **went its way** (a buy beat IHSG, a sell lagged it).
  Totals are shown per view.
- **Exposure check** (no AI). Portfolio → Risk shows, per holding:
  - the rating;
  - headlines in the last 14 days and their good / bad readings;
  - policy news;
  - economy tailwinds and headwinds;
  - world events this week;
  - an overall lean.
- Watchlist → **Ideas** lists the watched stocks where the rating and the evidence point
  the same way: **lines up: buy** or **lines up: caution**.
- In the assistant, **get_stock_view** returns the same facts, **check_exposure** the
  exposure check, and **get_advice_record** past views (the last two need personal
  data). Buy / sell questions are answered as view, reasons, risks, what would change
  it, then sources, ending with "a second opinion, not financial advice".

## Assistant and tools

- **AI assistant**: ask questions in plain language (English or Indonesian) from the
  ✨ navbar button. It answers with the app's own data via read-only tools (stocks,
  signals, screener, fundamentals, price history, market overview); it can't trade or
  change anything. It uses Google Gemini's free tier behind a provider-neutral interface.
  Portfolio/watchlist access is **off** by default (`assistant_personal_data`).
- **Saved chats**: conversations are saved to your account, so you can continue one
  later or on another device. Opening the assistant continues your last chat; the
  history button lists the others (Today / Yesterday / Earlier) with **New chat** and
  delete. A chat from an earlier day shows that prices in older answers may be outdated.
  Chats are private and deleted **90 days after their last message**
  (`ASSISTANT_CHAT_DAYS`). **Save assistant chats** in Settings → Investing turns saving
  off and deletes the saved ones. Long chats are kept whole, but only the last 40
  messages are sent to the AI.
- **Data health** (`/data`, footer link): scheduled jobs, provider calls, price
  freshness, fundamentals coverage and suspicious values. Missed jobs (e.g. while the
  host slept) run on wake, and 1-minute gaps are back-filled.
- **Nightly backups** (SQLite): a compressed copy of the database plus the 2FA secret,
  newest 7 kept in `backend/data/backups/` (see [Configuration](configuration.md#backups)).

## Explanations

A small **?** next to PBV, RoE, market cap, the score, rating,
conviction, data coverage and each rating category opens a plain-language
explanation with an example and how to read it (tap on phones; Escape or a tap
elsewhere closes it). All of them are on one page, **What the numbers mean**
(`/glossary`, linked in the footer).

## Phones and tablets

- **Phones and tablets** (under 1024 px): a slim top bar (search opens below it) and
  the six sections in a **bottom tab bar**. On phones Home lists each stock as a
  two-line card (price, change, signal); other tables scroll sideways with the ticker
  column pinned. Pop-up windows fill the screen, and the phone's **Back** (or swipe)
  closes the top one instead of leaving the page (also in desktop browsers). Form fields use 16 px text so iPhones
  don't zoom in, and the layout keeps clear of the notch and home indicator.
- **Laptops and wider** (1024 px and up): one top bar with the sections in it.
- **Long tables** (Home, Screener, Browse, Watchlist) keep their column names in view
  while scrolling.
- **Prices that move** on a refresh flash green or red for a moment (not with Reduce
  motion).

## Personalization

- **Theme**: light / dark / **follow system**.
- **Accent colour**: Blue (default), Indigo, Violet or Graphite for buttons, toggles, selected
  chips, focus rings, links, the logo and chart lines. Each has its own shade for light, dark
  and high-contrast mode (all WCAG AA). Green and red stay reserved for price up/down, and amber
  for warnings, so the accent never looks like a market signal.
- **Account menu** (your initial, top right): name and email, a **theme** switch
  (light / dark / system), Settings, Security, Users & invites for admins, and sign out. An
  amber dot on it means two-factor authentication is off.
- **Settings** page (`/settings`, from the account menu or the `,` key), one section at a
  time: Profile, Investing, Notifications, Appearance, Display, Tables & indices, Security
  (password, two-factor, remembered devices), Your data, Shortcuts and, for admins, Users &
  invites. A **search box** finds a section by what's in it (Enter opens the first match).
  It covers theme, accent colour, display **density** (compact/medium/large), reduce
  motion, high contrast, default indices, chart defaults, auto-refresh, number format,
  **number style** (1,234.5 or Indonesian 1.234,5), **dates** (16 Nov 2026 or 16/11/2026),
  the **start page** (Home, Watchlist or Portfolio), **hide portfolio amounts on open**,
  lots or shares in the trade form, change coloring and per-table **column visibility**.
  Each section says where it is kept:
  - **Your account** (follows you to every device): investing style, notifications,
    benchmark and limits, default indices, chart defaults, auto-refresh, number and date
    style, start page, change coloring and column visibility.
  - **This device** (each screen can differ): theme, accent, density, reduce motion, high
    contrast, and the portfolio's **hide values** toggle.

  Settings a browser had before accounts existed are uploaded to the first account that signs
  in there. Signing out returns the account settings to their defaults, so the next person on
  a shared computer doesn't inherit them.
- **Alerts bell**: which alerts you've seen is saved to your account, so opening the bell on
  one device clears the unread badge everywhere.
- **Remembered views**: each page reopens as you left it (Home's indices and filters,
  table sorting, Screener filters, page sizes, the chart's span and indicators). Kept
  per account in this browser; Settings → Reset forgets them.
- **Getting started**: a new account sees a four-step checklist on Home (follow a
  stock, record a transaction, check broker fees, turn on 2FA) that ticks itself off
  and can be hidden.

## Accessibility

- A **High contrast** toggle (Settings → Appearance) switches the palette to a
  **WCAG AA** set (body text ≥ 4.5:1, interactive borders ≥ 3:1). Charts follow it too.
- Colour is never the only signal: price changes carry **↑/↓ arrows** and `+/−`
  signs in addition to green/red.
- **Reduce motion** honors the OS `prefers-reduced-motion` by default (also toggleable).
- Visible **focus rings**, `scope="col"` table headers, ARIA labels on icon-only
  controls and an `aria-label` summary on the charts.
