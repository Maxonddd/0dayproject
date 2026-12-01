import UserInvestigation from './components/UserInvestigation'
import SecurityAnalytics from './components/SecurityAnalytics'
import EmployeeWorkspace from './components/EmployeeWorkspace'
import CityDashboard from './components/CityDashboard'
import RecoveryDashboard from './components/RecoveryDashboard'
import Login from './components/Login'

import { useState, useEffect } from 'react'

import {
  authFetch,
  getCurrentUser,
  getToken,
  logout
} from './auth/auth'

import type { AuthUser } from './auth/auth'

import {
  ShieldCheck,
  Activity,
  ShieldAlert,
  Users,
  Server,
  UserRound,
  Unlock,
  ClipboardList,
  ExternalLink,
  LogOut,
  LoaderCircle
} from 'lucide-react'


interface SecurityEvent {
  source?: string | null
  user_id: string
  ip_address: string
  event_type: string
  details: string
  timestamp: string
  risk_score?: number | null
  risk_level?: 'LOW' | 'MEDIUM' | 'HIGH' | null
  action?: string | null
  restricted?: boolean | null
}


interface AuditLog {
  id: number
  user_id: string
  action: string
  source: string
  reason: string
  timestamp: string
}


interface DashboardProps {
  user: AuthUser
  onLogout: () => void
}


// ==========================
// Application Authentication
// ==========================

function App() {

  const [user, setUser] = useState<AuthUser | null>(null)
  const [loading, setLoading] = useState(true)
  const [dashboard, setDashboard] =
    useState<'soc' | 'city' | 'recovery'>('city')

  useEffect(() => {

    let active = true

    const initialize = async () => {

      if (!getToken()) {
        if (active) setLoading(false)
        return
      }

      try {

        const currentUser = await getCurrentUser()

        if (active) {
          setUser(currentUser)
        }

      } catch {

        if (active) {
          logout()
          setUser(null)
        }

      } finally {

        if (active) {
          setLoading(false)
        }
      }
    }

    initialize()

    return () => {
      active = false
    }

  }, [])


  const handleLogin = (authenticatedUser: AuthUser) => {

    setUser(authenticatedUser)

    window.history.replaceState(
      null,
      '',
      authenticatedUser.role === 'ANALYST'
        ? '/'
        : '/employee'
    )
  }


  const handleLogout = () => {

    logout()
    setUser(null)

    window.history.replaceState(null, '', '/')
  }


  // Session validation

  useEffect(() => {

    if (!user) return

    let active = true
    let pending = false

    const validateSession = async () => {

      if (pending) return

      pending = true

      try {

        const currentUser = await getCurrentUser()

        if (
          active &&
          (
            currentUser.user_id !== user.user_id ||
            currentUser.role !== user.role
          )
        ) {
          logout()
          setUser(null)
        }

      } catch {

        if (active && !getToken()) {
          setUser(null)
        }

      } finally {

        pending = false
      }
    }

    const interval = setInterval(
      validateSession,
      5000
    )

    return () => {
      active = false
      clearInterval(interval)
    }

  }, [user])


  if (loading) {

    return (

      <div className="min-h-screen bg-[#090e19] text-white flex flex-col items-center justify-center gap-5">

        <ShieldCheck
          size={60}
          className="text-cyan-400"
        />

        <h1 className="text-3xl font-bold">
          SentinelFlow
        </h1>

        <LoaderCircle
          size={30}
          className="animate-spin text-cyan-400"
        />

        <p className="text-slate-400">
          Verifying session...
        </p>

      </div>
    )
  }


  if (!user) {

    return <Login onLogin={handleLogin} />
  }


  if (user.role === 'EMPLOYEE') {

    return (

      <div className="min-h-screen bg-[#090e19] text-white">

        <div className="border-b border-slate-800 px-6 py-4 flex flex-wrap items-center justify-between gap-4">

          <div className="flex items-center gap-3">

            <UserRound className="text-cyan-400" />

            <div>

              <p className="font-semibold">
                {user.user_id}
              </p>

              <p className="text-xs text-slate-400">
                Authenticated Employee
              </p>

            </div>

          </div>

          <button
            onClick={handleLogout}
            className="flex items-center gap-2 border border-slate-700 rounded-lg px-4 py-2 hover:bg-slate-800 transition"
          >

            <LogOut size={18} />

            Logout

          </button>

        </div>

        <EmployeeWorkspace user={user} />

      </div>
    )
  }


  return (

    <div className="min-h-screen bg-[#090e19] text-white">

        <nav className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 bg-[#111827] px-8 py-4">

            <div className="flex flex-wrap items-center gap-3">

                <button
                    onClick={() => setDashboard('soc')}
                    className={`rounded-lg px-5 py-3 font-semibold transition ${
                        dashboard === 'soc'
                            ? 'bg-cyan-500/15 border border-cyan-500 text-cyan-400'
                            : 'border border-slate-700 text-slate-400 hover:bg-slate-800'
                    }`}
                >
                    SOC Dashboard
                </button>

                <button
                    onClick={() => setDashboard('city')}
                    className={`rounded-lg px-5 py-3 font-semibold transition ${
                        dashboard === 'city'
                            ? 'bg-cyan-500/15 border border-cyan-500 text-cyan-400'
                            : 'border border-slate-700 text-slate-400 hover:bg-slate-800'
                    }`}
                >
                    Smart City Command Center
                </button>

                <button
                    onClick={() => setDashboard('recovery')}
                    className={`rounded-lg px-5 py-3 font-semibold transition ${
                        dashboard === 'recovery'
                            ? 'bg-emerald-500/15 border border-emerald-500 text-emerald-400'
                            : 'border border-slate-700 text-slate-400 hover:bg-slate-800'
                    }`}
                >
                    Recovery Center
                </button>

            </div>

            <div className="flex items-center gap-4">

                <span className="text-sm text-slate-400">
                    {user.user_id}
                </span>

                <button
                    onClick={handleLogout}
                    className="flex items-center gap-2 rounded-lg border border-slate-700 px-4 py-2 hover:border-red-500 hover:text-red-400 transition"
                >
                    <LogOut size={18} />
                    Logout
                </button>

            </div>

        </nav>

        {dashboard === 'city' ? (

            <CityDashboard />

        ) : dashboard === 'recovery' ? (

            <RecoveryDashboard />

        ) : (

            <SOCDashboard
                user={user}
                onLogout={handleLogout}
            />

        )}

    </div>
)
}


// ==========================
// Security Operations Center
// ==========================

function SOCDashboard({
  user,
  onLogout
}: DashboardProps) {

  const [events, setEvents] = useState<SecurityEvent[]>([])
  const [online, setOnline] = useState(false)

  const [selectedUser, setSelectedUser] =
    useState<string | null>(null)

  const [restrictedUsers, setRestrictedUsers] =
    useState<string[]>([])

  const [releasingUser, setReleasingUser] =
    useState<string | null>(null)

  const [releaseError, setReleaseError] = useState('')

  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([])
  const [auditError, setAuditError] = useState('')


  const threatAlerts = events.filter(
    event =>
      event.risk_level === 'MEDIUM' ||
      event.risk_level === 'HIGH'
  ).length


  // Load restricted users

  const loadRestrictedUsers = async () => {

    const response = await authFetch(
      '/api/restricted-users'
    )

    if (!response.ok) {
      throw new Error('Failed to load restricted users')
    }

    const data = await response.json()

    setRestrictedUsers(data.users)
  }


  // Load audit logs

  const loadAuditLogs = async () => {

    const response = await authFetch(
      '/api/audit-logs'
    )

    if (!response.ok) {
      throw new Error('Failed to load audit logs')
    }

    const data = await response.json()

    setAuditLogs(data.logs)
    setAuditError('')
  }


  // Release restricted user

  const releaseUser = async (userId: string) => {

    const confirmed = window.confirm(
      `Release ${userId} from restriction?`
    )

    if (!confirmed) return

    setReleasingUser(userId)
    setReleaseError('')

    try {

      const response = await authFetch(
        `/api/users/${encodeURIComponent(userId)}/release`,
        {
          method: 'POST'
        }
      )

      if (!response.ok) {
        throw new Error('Failed to release user')
      }

      const data = await response.json()

      if (!data.released) {
        throw new Error('User was not released')
      }

      await loadRestrictedUsers()

      loadAuditLogs().catch(() => {
        setAuditError('Unable to refresh audit logs.')
      })

    } catch (error) {

      console.error(error)

      setReleaseError(
        'Unable to confirm release. Check the user status.'
      )

    } finally {

      setReleasingUser(null)
    }
  }


  // Restricted users polling

  useEffect(() => {

    const refresh = () => {
      loadRestrictedUsers().catch(console.error)
    }

    refresh()

    const interval = setInterval(refresh, 2000)

    return () => clearInterval(interval)

  }, [])


  // Audit logs polling

  useEffect(() => {

    const refresh = () => {

      loadAuditLogs().catch(error => {

        console.error(error)

        setAuditError('Unable to load audit logs.')

      })
    }

    refresh()

    const interval = setInterval(refresh, 2000)

    return () => clearInterval(interval)

  }, [])


  // Load historical events

  useEffect(() => {

    authFetch('/api/events')
      .then(response => {

        if (!response.ok) {
          throw new Error('Failed to load events')
        }

        return response.json()
      })
      .then(data => setEvents(data))
      .catch(error => console.error(error))

  }, [])


  // Authenticated real-time polling

  useEffect(() => {

    let active = true

    let timer: ReturnType<typeof setTimeout>

    const controller = new AbortController()

    async function loadSecurityEvents() {

      try {

        const response = await authFetch(
          '/api/events',
          { signal: controller.signal }
        )

        if (!response.ok) {
          throw new Error('Security feed unavailable')
        }

        const data = await response.json()

        if (!Array.isArray(data)) {
          throw new Error('Unexpected events response')
        }

        if (active) {
          setEvents(data)
          setOnline(true)
        }

      } catch {

        if (active) {
          setOnline(false)
        }

      } finally {

        if (active) {
          timer = setTimeout(loadSecurityEvents, 1000)
        }

      }
    }

    loadSecurityEvents()

    return () => {

      active = false

      clearTimeout(timer)

      controller.abort()
    }

  }, [])


  return (

    <div className="min-h-screen bg-[#090e19] text-white">

      {/* Header */}

      <header className="border-b border-slate-800 px-8 py-5 flex flex-wrap items-center justify-between gap-4">

        <div className="flex items-center gap-3">

          <ShieldCheck
            size={40}
            className="text-cyan-400"
          />

          <div>

            <h1 className="text-2xl font-bold">
              SentinelFlow
            </h1>

            <p className="text-sm text-slate-400">
              Security Operations Center
            </p>

          </div>

        </div>


        {/* Account and Controls */}

        <div className="flex flex-wrap items-center gap-5">

          <span className={
            online ? 'text-green-400' : 'text-red-400'
          }>

            {online ? '● Online' : '● Offline'}

          </span>

          <a
            href="/employee"
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-2 px-4 py-2 border border-cyan-700 text-cyan-400 rounded-lg hover:bg-cyan-900/30 transition"
          >

            <UserRound size={18} />

            Employee Workspace

            <ExternalLink size={16} />

          </a>


          <div className="flex items-center gap-3 border-l border-slate-700 pl-5">

            <UserRound
              size={28}
              className="text-cyan-400"
            />

            <div>

              <p className="font-semibold text-sm">
                {user.user_id}
              </p>

              <p className="text-xs text-cyan-400">
                SOC ANALYST
              </p>

            </div>

          </div>


          <button
            onClick={onLogout}
            className="flex items-center gap-2 px-4 py-2 border border-slate-700 rounded-lg hover:bg-red-500/10 hover:border-red-500/50 hover:text-red-400 transition"
          >

            <LogOut size={18} />

            Logout

          </button>

        </div>

      </header>


      <main className="p-8">

        <h2 className="text-2xl font-bold mb-6">
          Security Overview
        </h2>


        {/* Statistics */}

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-5">

          <StatCard
            title="Total Events"
            value={String(events.length)}
            icon={<Activity className="text-cyan-400" />}
          />

          <StatCard
            title="Threat Alerts"
            value={String(threatAlerts)}
            icon={<ShieldAlert className="text-red-400" />}
          />

          <StatCard
            title="Restricted Users"
            value={String(restrictedUsers.length)}
            icon={<Users className="text-yellow-400" />}
          />

          <StatCard
            title="System Status"
            value={online ? 'Online' : 'Offline'}
            icon={
              <Server className={
                online ? 'text-green-400' : 'text-red-400'
              } />
            }
          />

        </div>


        {/* Security Analytics */}

        <SecurityAnalytics events={events} />


        {/* Restricted Users Management */}

        <section className="mt-8 bg-[#141d2d] border border-slate-800 rounded-xl p-6">

          <div className="flex items-center justify-between mb-6">

            <div className="flex items-center gap-3">

              <ShieldAlert className="text-yellow-400" />

              <h2 className="text-xl font-bold">
                Restricted Users Management
              </h2>

            </div>

            <span className="text-yellow-400">
              {restrictedUsers.length} Restricted
            </span>

          </div>

          {releaseError && (

            <p className="text-red-400 mb-4">
              {releaseError}
            </p>

          )}

          {restrictedUsers.length === 0 ? (

            <p className="text-slate-400">
              No restricted users.
            </p>

          ) : (

            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">

              {restrictedUsers.map(userId => (

                <div
                  key={userId}
                  className="bg-[#090e19] border border-slate-700 rounded-lg p-4 flex items-center justify-between gap-3"
                >

                  <div className="flex items-center gap-3 min-w-0">

                    <UserRound
                      size={30}
                      className="text-slate-400 shrink-0"
                    />

                    <div className="min-w-0">

                      <p className="font-bold break-all">
                        {userId}
                      </p>

                      <p className="text-red-400 text-sm">
                        Access Restricted
                      </p>

                    </div>

                  </div>

                  <button
                    onClick={() => releaseUser(userId)}
                    disabled={releasingUser !== null}
                    className="flex items-center gap-2 shrink-0 px-3 py-2 border border-green-700 text-green-400 rounded-lg hover:bg-green-900/30 transition disabled:opacity-50 disabled:cursor-not-allowed"
                  >

                    <Unlock size={16} />

                    {releasingUser === userId
                      ? 'Releasing...'
                      : 'Release User'}

                  </button>

                </div>

              ))}

            </div>

          )}

        </section>


        {/* Live Security Feed */}

        <section className="mt-8 bg-[#141d2d] border border-slate-800 rounded-xl p-6">

          <div className="flex items-center justify-between mb-6">

            <h2 className="text-xl font-bold">
              Live Security Feed
            </h2>

            <span className={
              online ? 'text-green-400' : 'text-red-400'
            }>

              {online ? '● Live' : '● Disconnected'}

            </span>

          </div>

          <div className="overflow-x-auto max-h-[500px] overflow-y-auto">

            <table className="w-full text-left">

              <thead className="text-slate-400 border-b border-slate-700">

                <tr>
                  <th className="p-3">Time</th>
                  <th className="p-3">User</th>
                  <th className="p-3">IP Address</th>
                  <th className="p-3">Event Type</th>
                  <th className="p-3">Source</th>
                  <th className="p-3">Risk Level</th>
                  <th className="p-3">Risk Score</th>
                  <th className="p-3">Response</th>
                </tr>

              </thead>

              <tbody>

                {[...events].reverse().map((event, index) => (

                  <tr
                    key={`${event.timestamp}-${index}`}
                    className="border-b border-slate-800 hover:bg-slate-800"
                  >

                    <td className="p-3 text-slate-400">

                      {new Date(event.timestamp).toLocaleTimeString()}

                    </td>


                    {/* User Investigation */}

                    <td className="p-3">

                      <button
                        onClick={() => setSelectedUser(event.user_id)}
                        className="text-cyan-400 hover:underline cursor-pointer font-semibold"
                      >

                        {event.user_id}

                      </button>

                    </td>


                    <td className="p-3 font-mono">
                      {event.ip_address}
                    </td>


                    <td className={`p-3 font-semibold ${
                      event.event_type === 'LOGIN_FAILED'
                        ? 'text-red-400'
                        : event.event_type === 'LOGIN_SUCCESS'
                        ? 'text-green-400'
                        : 'text-slate-400'
                    }`}>

                      {event.event_type}

                    </td>

                    <td className="p-3">

                      <span className={`px-3 py-1 rounded-full text-xs font-bold whitespace-nowrap ${
                        event.source === 'AUTHENTICATION'
                          ? 'bg-green-500/20 text-green-400'
                          : event.source === 'LOG_AGENT'
                          ? 'bg-cyan-500/20 text-cyan-400'
                          : event.source === 'SIMULATOR'
                          ? 'bg-purple-500/20 text-purple-400'
                          : 'bg-slate-700 text-slate-400'
                      }`}>

                        {event.source ?? 'LEGACY'}

                      </span>

                    </td>


                    <td className="p-3">

                      <span className={`px-3 py-1 rounded-full text-xs font-bold ${
                        event.risk_level === 'HIGH'
                          ? 'bg-red-500/20 text-red-400'
                          : event.risk_level === 'MEDIUM'
                          ? 'bg-yellow-500/20 text-yellow-400'
                          : event.risk_level === 'LOW'
                          ? 'bg-green-500/20 text-green-400'
                          : 'bg-slate-700 text-slate-400'
                      }`}>

                        {event.risk_level ?? 'N/A'}

                      </span>

                    </td>


                    <td className="p-3">

                      {event.risk_score ?? 'N/A'}

                    </td>


                    <td className={`p-3 font-semibold ${
                      event.restricted
                        ? 'text-red-400'
                        : event.action === 'ALERT'
                        ? 'text-yellow-400'
                        : event.action === 'MONITOR'
                        ? 'text-green-400'
                        : 'text-slate-500'
                    }`}>

                      {event.action ?? 'N/A'}

                    </td>

                  </tr>

                ))}

              </tbody>

            </table>

          </div>

        </section>


        {/* Audit Trail */}

        <section className="mt-8 bg-[#141d2d] border border-slate-800 rounded-xl p-6">

          <div className="flex items-center justify-between mb-6">

            <div className="flex items-center gap-3">

              <ClipboardList className="text-cyan-400" />

              <h2 className="text-xl font-bold">
                Audit Trail
              </h2>

            </div>

            <span className="text-slate-400">
              {auditLogs.length} Actions
            </span>

          </div>

          {auditError && (

            <p className="text-red-400 mb-4">
              {auditError}
            </p>

          )}

          {auditLogs.length === 0 && !auditError && (

            <p className="text-slate-400">
              No administrative actions recorded.
            </p>

          )}

          <div className="space-y-3 max-h-[400px] overflow-y-auto">

            {auditLogs.map(log => (

              <div
                key={log.id}
                className="bg-[#090e19] border border-slate-700 rounded-lg p-4"
              >

                <div className="flex flex-wrap items-center justify-between gap-4">

                  <div className="flex items-center gap-4">

                    {log.action === 'USER_RELEASED' ? (

                      <Unlock
                        size={28}
                        className="text-green-400"
                      />

                    ) : (

                      <ShieldAlert
                        size={28}
                        className="text-red-400"
                      />

                    )}

                    <div>

                      <p className={`font-bold ${
                        log.action === 'USER_RELEASED'
                          ? 'text-green-400'
                          : 'text-red-400'
                      }`}>

                        {log.action}

                      </p>

                      <p className="font-semibold mt-1">
                        {log.user_id}
                      </p>

                      <p className="text-sm text-slate-400 mt-1">
                        {log.reason}
                      </p>

                    </div>

                  </div>

                  <div className="text-right">

                    <span className={`px-3 py-1 rounded-full text-xs font-bold ${
                      log.source === 'AUTOMATED'
                        ? 'bg-purple-500/20 text-purple-400'
                        : 'bg-cyan-500/20 text-cyan-400'
                    }`}>

                      {log.source}

                    </span>

                    <p className="text-sm text-slate-400 mt-2">

                      {new Date(log.timestamp).toLocaleString()}

                    </p>

                  </div>

                </div>

              </div>

            ))}

          </div>

        </section>

      </main>


      {/* User Investigation Modal */}

      {selectedUser !== null && (

        <UserInvestigation
          userId={selectedUser}
          onClose={() => setSelectedUser(null)}
        />

      )}

    </div>
  )
}


// ==========================
// Statistics Card
// ==========================

function StatCard({
  title,
  value,
  icon
}: {
  title: string
  value: string
  icon: React.ReactNode
}) {

  return (

    <div className="bg-[#141d2d] border border-slate-800 rounded-xl p-6">

      <div className="flex items-center justify-between">

        <p className="text-slate-400">
          {title}
        </p>

        {icon}

      </div>

      <h3 className="text-3xl font-bold mt-4">
        {value}
      </h3>

    </div>
  )
}


export default App