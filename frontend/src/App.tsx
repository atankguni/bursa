import { lazy, Suspense, useEffect, useRef } from 'react'
import { Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import Footer from './components/Footer'
import NavBar from './components/NavBar'
import WeakPasswordBanner from './components/WeakPasswordBanner'
import { useAuth } from './lib/auth'
import { useIdleLock } from './lib/idleLock'
import { useSettings } from './lib/settings'
import { usePreferences } from './hooks'
import Home from './pages/Home'
import Login from './pages/auth/Login'
import LockScreen from './pages/auth/LockScreen'

// Secondary routes are loaded on demand.
const Watchlist = lazy(() => import('./pages/Watchlist'))
const Portfolio = lazy(() => import('./pages/Portfolio'))
const TaxSummary = lazy(() => import('./pages/TaxSummary'))
const Glossary = lazy(() => import('./pages/Glossary'))
const Screener = lazy(() => import('./pages/Screener'))
const News = lazy(() => import('./pages/News'))
const Market = lazy(() => import('./pages/Market'))
const Alerts = lazy(() => import('./pages/Alerts'))
const AdviceHistory = lazy(() => import('./pages/AdviceHistory'))
const Browse = lazy(() => import('./pages/Browse'))
const DataHealth = lazy(() => import('./pages/DataHealth'))
const Settings = lazy(() => import('./pages/Settings'))
const SetupTwoFactor = lazy(() => import('./pages/auth/SetupTwoFactor'))
const ChangeWeakPassword = lazy(() => import('./pages/auth/ChangeWeakPassword'))
const AcceptInvite = lazy(() => import('./pages/auth/AcceptInvite'))
const ResetPassword = lazy(() => import('./pages/auth/ResetPassword'))
const ForgotPassword = lazy(() => import('./pages/auth/ForgotPassword'))
const ConfirmEmail = lazy(() => import('./pages/auth/ConfirmEmail'))

const loading = <div className="w-full px-3 py-6 text-sm text-subtle">Loading…</div>

// Every page needs a signed-in user; invite / reset / email links work signed out.
export default function App() {
  const { user, isAdmin } = useAuth()

  return (
    <Suspense fallback={loading}>
      <Routes>
        <Route path="/invite/:token" element={<AcceptInvite />} />
        <Route path="/reset/:token" element={<ResetPassword />} />
        <Route path="/confirm-email/:token" element={<ConfirmEmail />} />
        <Route
          path="/forgot"
          element={user ? <Navigate to="/" replace /> : <ForgotPassword />}
        />
        <Route
          path="*"
          element={
            user === undefined ? (
              <div className="min-h-full bg-app" /> // checking the session
            ) : user === null ? (
              <Login />
            ) : user.locked ? (
              <LockScreen user={user} /> // idle too long: password to continue
            ) : user.mfa_setup_required ? (
              <SetupTwoFactor /> // admins: 2FA first
            ) : user.password_change_required ? (
              <ChangeWeakPassword /> // admins: then a strong password
            ) : (
              <Shell isAdmin={isAdmin} />
            )
          }
        />
      </Routes>
    </Suspense>
  )
}

/**
 * Settings → Display → Start page: opening Bursa at "/" goes there instead. Only
 * on arrival (the Home link still goes home), and also when the account's
 * settings arrive a moment after the first render.
 */
function useStartPage() {
  const { settings } = useSettings()
  const location = useLocation()
  const navigate = useNavigate()
  const arrival = useRef(location.key)
  const { startPage } = settings
  useEffect(() => {
    if (location.key !== arrival.current || location.pathname !== '/') return
    if (startPage !== 'home') void navigate(`/${startPage}`, { replace: true })
  }, [startPage, location.key, location.pathname, navigate])
}

// App shell: persistent top nav + footer, routed pages (full-width layout).
function Shell({ isAdmin }: { isAdmin: boolean }) {
  const { lock } = useAuth()
  const { lockMinutes, loaded } = usePreferences()
  useIdleLock(loaded ? lockMinutes : 0, lock)
  useStartPage()
  return (
    <div className="flex min-h-full flex-col bg-app pb-[calc(3.5rem+env(safe-area-inset-bottom))] text-ink lg:pb-0 print:pb-0">
      <NavBar />
      <WeakPasswordBanner />
      <div className="flex-1">
        <Suspense fallback={loading}>
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/watchlist" element={<Watchlist />} />
            <Route path="/portfolio" element={<Portfolio />} />
            <Route path="/portfolio/tax" element={<TaxSummary />} />
            <Route path="/glossary" element={<Glossary />} />
            <Route path="/screener" element={<Screener />} />
            <Route path="/news" element={<News />} />
            <Route path="/market" element={<Market />} />
            <Route path="/alerts" element={<Alerts />} />
            <Route path="/advice" element={<AdviceHistory />} />
            <Route path="/browse" element={<Browse />} />
            {isAdmin && <Route path="/data" element={<DataHealth />} />}
            <Route path="/settings/:section?" element={<Settings />} />
            {/* Old addresses, kept for bookmarks. */}
            <Route
              path="/account/security"
              element={<Navigate to="/settings/security" replace />}
            />
            <Route
              path="/admin/users"
              element={<Navigate to="/settings/users" replace />}
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </div>
      <Footer />
    </div>
  )
}
