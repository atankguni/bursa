// API types, generated from the backend's OpenAPI document (schema.gen.ts;
// regenerate with `make api-types`). These are friendlier names for the
// backend's Pydantic models: change a shape there, never here.

import type { components } from './schema.gen'

type Schemas = components['schemas']

// --- Stocks ----------------------------------------------------------------
export type Stock = Schemas['StockOut']
export type PricePoint = Schemas['PricePoint']
export type StockHistory = Schemas['StockHistory']
export type MarketIndex = Schemas['IndexOut']
export type IndexHistory = Schemas['IndexHistoryOut']
export type Fundamental = Schemas['FundamentalOut']
export type DerivedMetrics = Schemas['DerivedMetrics']
export type WatchlistItem = Schemas['WatchlistItemOut']
export type FundamentalsResponse = Schemas['FundamentalsResponse']
export type Valuation = Schemas['ValuationOut']
export type Dividend = Schemas['DividendOut']
export type DividendSummary = Schemas['DividendSummary']
export type Officer = Schemas['OfficerOut']
export type Company = Schemas['CompanyOut']

/** Chart span for daily bars; 5y/max load the stock's full history on first use. */
export type ChartSpan = '1m' | '3m' | '6m' | '1y' | '5y' | 'max'

// --- Recommendation --------------------------------------------------------
export type Category = Schemas['CategoryOut']
export type RecommendationSummary = Schemas['RecommendationSummary']
export type Recommendation = Schemas['RecommendationOut']
export type RatingRecord = Schemas['RatingRecordOut']
/** Rating code, best first: Strong Buy, Buy, Hold, Reduce, Avoid (labels: lib/ratings). */
export type Rating = Recommendation['rating']
/** How strongly the factors agree: Weak … Very Strong. */
export type Conviction = Recommendation['strength']
export type TrackRecord = Schemas['TrackRecordOut']
/** Long-term fundamentals vs short-term (swing, 1-4 weeks) price action. */
export type InvestingStyle = Schemas['PreferencesOut']['investing_style']

// --- AI assistant ------------------------------------------------------------
export type ChatTurn = Schemas['ChatTurn']
export type AssistantReply = Schemas['AssistantChatOut']
export type AssistantStatus = Schemas['AssistantStatusOut']
export type ChatSummary = Schemas['ChatSummaryOut']
export type SavedChatMessage = Schemas['ChatMessageOut']
export type ChatDetail = Schemas['ChatDetailOut']

// --- Preferences / status ------------------------------------------------------
/** The Settings-menu options saved per user (they follow you across devices). */
export type DisplaySettings = Schemas['DisplaySettings-Output']
export type Preferences = Schemas['PreferencesOut']
export type PreferencesInput = Schemas['PreferencesIn']
/** Broker costs in percent (defaults: typical Indonesian online broker). */
export type TradingCosts = Schemas['TradingCosts-Output']
export type QuietHours = Schemas['QuietHours-Output']
export type RiskLimits = Schemas['RiskLimits-Output']
export type Benchmark = Preferences['benchmark']
export type EmailChange = Schemas['EmailChangeOut']
export type MarketStatus = Schemas['MarketStatusOut']
export type Status = Schemas['StatusOut']

// --- Portfolio -------------------------------------------------------------
export type Transaction = Schemas['TransactionOut']
export type TransactionInput = Schemas['TransactionIn']
export type Holding = Schemas['HoldingOut']
export type PortfolioTotals = Schemas['PortfolioTotals']
export type Portfolio = Schemas['PortfolioOut']
/** A projected (not announced) dividend, from last year's ex-date. */
export type ExpectedDividend = Schemas['ExpectedDividendOut']
export type DividendIncome = Schemas['DividendIncomeOut']
export type PortfolioRisk = Schemas['PortfolioRiskOut']
export type EquityPoint = Schemas['EquityPoint']
/** A year's holdings on 31 December, sales and dividends, for the SPT. */
export type TaxSummary = Schemas['TaxSummaryOut']
/** Cash in the trading account (RDN), derived from deposits, trades and dividends. */
export type Cash = Schemas['CashOut']
export type CashMovement = Schemas['CashMovementOut']
export type CashMovementInput = Schemas['CashMovementIn']
/** The user's note on a stock: thesis, target / stop, review date, and flags. */
export type HoldingNote = Schemas['HoldingNoteOut']
export type HoldingNoteInput = Schemas['HoldingNoteIn']

// --- Screener / search / market overview -----------------------------------
export type ScreenerRow = Schemas['ScreenerRow']
export type ScreenerPage = Schemas['ScreenerPage']
export type SyncStatus = Schemas['SyncStatusOut']
export type SyncStart = Schemas['SyncStartOut']
export type CatalogRow = Schemas['CatalogRow']
export type CatalogPage = Schemas['CatalogPage']
export type SearchResult = Schemas['SearchResultOut']
export type Mover = Schemas['MoverOut']
export type Sector = Schemas['SectorOut']
export type MarketOverview = Schemas['MarketOverviewOut']

// --- Alerts ----------------------------------------------------------------
export type AlertType = Schemas['AlertOut']['type']
export type Alert = Schemas['AlertOut']
export type AlertInput = Schemas['AlertIn']
export type AlertEvent = Schemas['AlertEventOut']
export type NotificationStatus = Schemas['NotificationStatusOut']

// --- Accounts ----------------------------------------------------------------
export type Me = Schemas['MeOut']
export type Role = Me['role']
export type TwoFactorChallenge = Schemas['TwoFactorChallengeOut']
export type TwoFactorMethod = TwoFactorChallenge['methods'][number]
export type LoginResult = Schemas['LoginOut']
export type TwoFactorStatus = Schemas['TwoFactorStatusOut']
export type TotpSetup = Schemas['TotpSetupOut']
export type AuthOptions = Schemas['AuthOptionsOut']
export type InviteInfo = Schemas['InviteInfoOut']
export type AdminUser = Schemas['UserOut']
export type PendingInvite = Schemas['PendingInviteOut']
/** A one-time link, shown once (the server keeps only its hash). */
export type OneTimeLink = Schemas['LinkOut']
/** A browser signed in to the account. */
export type SignedInSession = Schemas['SessionOut']
/** An entry of the account activity log. */
export type SecurityEvent = Schemas['SecurityEventOut']
export type SecurityEventKind = SecurityEvent['kind']
export type AdminSecurityEvent = Schemas['AdminSecurityEventOut']

// --- Data health -------------------------------------------------------------
export type DataHealth = Schemas['DataHealthOut']
export type JobHealth = Schemas['JobHealth']
export type HealthStatus = Schemas['JobsHealth']['status']

// --- News --------------------------------------------------------------------
export type NewsItem = Schemas['NewsItem']
export type NewsPage = Schemas['NewsPage']
export type NewsExplanation = Schemas['Explanation']
export type NewsSourceInfo = Schemas['SourceOut']
export type NewsTopic = NewsItem['topics'][number]
export type NewsSource = NewsItem['source']
export type NewsScope = 'all' | 'holdings' | 'watchlist' | 'mine'
export type NewsTheme = Schemas['ThemeOut']
export type NewsPolicyKind = NewsItem['policy_kinds'][number]
export type PolicyReading = Schemas['PolicyReading']
export type WorldWeek = Schemas['WorldWeek']
export type WorldEventInfo = Schemas['WorldEventOut']
export type WorldEvent = WorldEventInfo['kind']

// --- Economy indicators (macro) ---------------------------------------------
export type MacroIndicator = Schemas['IndicatorOut']
export type MacroDriver = Schemas['DriverOut']
export type MacroPoint = Schemas['MacroValue']
export type MacroCode = MacroIndicator['code']

// AI advisor
export type Advice = Schemas['Advice']
export type AdviceView = Advice['view']
export type AdviceSource = Schemas['AdviceSource']
export type AdvicePoint = Schemas['Point']
export type AdviceTrackRecord = Schemas['TrackRecord']
export type AdviceOutcome = Schemas['Outcome']
export type Exposure = Schemas['Exposure']
export type ExposureRow = Schemas['ExposureRow']
export type ExposureScope = 'holdings' | 'watchlist' | 'mine'
export type PolicyForMine = Schemas['PolicyForMineOut']
