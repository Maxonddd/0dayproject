import { useEffect, useState } from 'react'
import { authFetch } from '../auth/auth'

import {
  X,
  ShieldAlert,
  UserRound,
  Globe,
  Activity,
  Clock,
  ClipboardList
} from 'lucide-react'


interface SecurityEvent {
  user_id: string
  ip_address: string
  event_type: string
  details: string
  timestamp: string
  risk_score: number | null
  risk_level: string | null
  action: string | null
}


interface AuditLog {
  id: number
  action: string
  source: string
  reason: string
  timestamp: string
}


interface InvestigationData {
  user_id: string
  total_events: number
  failed_logins: number
  successful_logins: number
  ip_addresses: string[]
  current_risk_score: number
  current_risk_level: string
  peak_risk_score: number | null
  restricted: boolean
  timeline: SecurityEvent[]
  audit_logs: AuditLog[]
}


interface Props {
  userId: string
  onClose: () => void
}


export default function UserInvestigation({
  userId,
  onClose
}: Props) {

  const [data, setData] =
    useState<InvestigationData | null>(null)

  const [loading, setLoading] = useState(true)

  const [error, setError] = useState('')


  useEffect(() => {

    const controller = new AbortController()

    setLoading(true)
    setData(null)
    setError('')

    authFetch(
      `/api/users/${encodeURIComponent(userId)}/investigation`,
      { signal: controller.signal }
    )

      .then(response => {

        if (!response.ok) {
          throw new Error('Investigation failed')
        }

        return response.json()
      })

      .then(result => {
        setData(result)
        setLoading(false)
      })

      .catch(error => {

        if (error.name !== 'AbortError') {
          setError('Unable to load investigation data.')
          setLoading(false)
        }

      })

    return () => controller.abort()

  }, [userId])


  useEffect(() => {

    const handleKey = (event: KeyboardEvent) => {

      if (event.key === 'Escape') {
        onClose()
      }

    }

    window.addEventListener('keydown', handleKey)

    return () => {
      window.removeEventListener('keydown', handleKey)
    }

  }, [onClose])


  const riskColor = (level: string | null) => {

    if (level === 'HIGH') {
      return 'text-red-400'
    }

    if (level === 'MEDIUM') {
      return 'text-yellow-400'
    }

    if (level === 'LOW') {
      return 'text-green-400'
    }

    return 'text-slate-400'
  }


  return (

    <div
      className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4"
      onClick={onClose}
    >

      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="investigation-title"
        className="bg-[#141d2d] border border-slate-700 rounded-2xl w-full max-w-5xl max-h-[90vh] overflow-y-auto"
        onClick={event => event.stopPropagation()}
      >

        {/* Header */}

        <div className="sticky top-0 bg-[#141d2d] border-b border-slate-700 p-6 flex items-center justify-between z-10">

          <div className="flex items-center gap-4">

            <UserRound
              size={40}
              className="text-cyan-400"
            />

            <div>

              <h2
                id="investigation-title"
                className="text-2xl font-bold"
              >
                User Investigation
              </h2>

              <p className="text-slate-400">
                {userId}
              </p>

            </div>

          </div>

          <button
            onClick={onClose}
            aria-label="Close investigation"
            className="p-2 rounded-lg hover:bg-slate-700"
          >

            <X size={24} />

          </button>

        </div>


        <div className="p-6">

          {loading && (

            <p className="text-cyan-400">
              Loading investigation...
            </p>

          )}


          {error && (

            <p className="text-red-400">
              {error}
            </p>

          )}


          {data && (

            <>

              {/* Statistics */}

              <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">

                <Metric
                  title="Current Risk"
                  value={`${data.current_risk_score}/100`}
                  color={riskColor(data.current_risk_level)}
                />

                <Metric
                  title="Peak Risk"
                  value={
                    data.peak_risk_score !== null
                      ? `${data.peak_risk_score}/100`
                      : 'N/A'
                  }
                  color="text-orange-400"
                />

                <Metric
                  title="Failed Logins"
                  value={String(data.failed_logins)}
                  color="text-red-400"
                />

                <Metric
                  title="Successful Logins"
                  value={String(data.successful_logins)}
                  color="text-green-400"
                />

              </div>


              {/* Access Status */}

              <div className="mt-6 bg-[#090e19] border border-slate-700 rounded-xl p-5">

                <div className="flex items-center gap-3">

                  <ShieldAlert className="text-yellow-400" />

                  <h3 className="font-bold">
                    Access Status
                  </h3>

                </div>

                <p className={`mt-3 text-xl font-bold ${
                  data.restricted
                    ? 'text-red-400'
                    : 'text-green-400'
                }`}>

                  {data.restricted
                    ? 'RESTRICTED'
                    : 'NOT RESTRICTED'}

                </p>

                <p className="text-sm text-slate-400 mt-2">
                  Current risk level: {data.current_risk_level}
                </p>

              </div>


              {/* IP Addresses */}

              <div className="mt-6 bg-[#090e19] border border-slate-700 rounded-xl p-5">

                <div className="flex items-center gap-3 mb-4">

                  <Globe className="text-cyan-400" />

                  <h3 className="font-bold">
                    Observed IP Addresses
                  </h3>

                </div>

                <div className="flex flex-wrap gap-3">

                  {data.ip_addresses.map(ip => (

                    <span
                      key={ip}
                      className="bg-slate-800 border border-slate-700 px-4 py-2 rounded-lg font-mono text-cyan-400"
                    >
                      {ip}
                    </span>

                  ))}

                  {data.ip_addresses.length === 0 && (
                    <p className="text-slate-400">
                      No IP addresses recorded.
                    </p>
                  )}

                </div>

              </div>


              {/* Investigation Timeline */}

              <div className="mt-6">

                <div className="flex items-center gap-3 mb-4">

                  <Activity className="text-cyan-400" />

                  <h3 className="text-xl font-bold">
                    Investigation Timeline
                  </h3>

                  <span className="text-slate-400 text-sm">
                    {data.total_events} Events
                  </span>

                </div>

                <div className="space-y-3">

                  {[...data.timeline].reverse().map(
                    (event, index) => (

                      <div
                        key={`${event.timestamp}-${index}`}
                        className="bg-[#090e19] border border-slate-700 rounded-xl p-4"
                      >

                        <div className="flex flex-wrap items-center justify-between gap-3">

                          <p className={`font-bold ${
                            event.event_type === 'LOGIN_FAILED'
                              ? 'text-red-400'
                              : event.event_type === 'LOGIN_SUCCESS'
                                ? 'text-green-400'
                                : 'text-slate-400'
                          }`}>

                            {event.event_type}

                          </p>

                          <span className={`font-bold ${
                            riskColor(event.risk_level)
                          }`}>

                            {event.risk_level ?? 'UNKNOWN'}
                            {' | '}
                            {event.risk_score ?? 'N/A'}

                          </span>

                        </div>

                        <p className="text-slate-400 text-sm mt-2 font-mono">
                          {event.ip_address}
                        </p>

                        <p className="text-sm mt-2 break-all">
                          {event.details}
                        </p>

                        <div className="flex flex-wrap justify-between gap-3 mt-3">

                          <span className="text-cyan-400 text-sm">
                            {event.action ?? 'N/A'}
                          </span>

                          <span className="flex items-center gap-2 text-slate-400 text-sm">

                            <Clock size={14} />

                            {new Date(
                              event.timestamp
                            ).toLocaleString()}

                          </span>

                        </div>

                      </div>

                    )
                  )}

                  {data.timeline.length === 0 && (
                    <p className="text-slate-400">
                      No events recorded.
                    </p>
                  )}

                </div>

              </div>


              {/* User Audit Trail */}

              <div className="mt-6">

                <div className="flex items-center gap-3 mb-4">

                  <ClipboardList className="text-cyan-400" />

                  <h3 className="text-xl font-bold">
                    User Audit Trail
                  </h3>

                </div>

                <div className="space-y-3">

                  {data.audit_logs.map(log => (

                    <div
                      key={log.id}
                      className="bg-[#090e19] border border-slate-700 rounded-xl p-4"
                    >

                      <div className="flex flex-wrap justify-between gap-3">

                        <p className={`font-bold ${
                          log.action === 'USER_RELEASED'
                            ? 'text-green-400'
                            : 'text-red-400'
                        }`}>

                          {log.action}

                        </p>

                        <span className="text-cyan-400 text-sm">
                          {log.source}
                        </span>

                      </div>

                      <p className="text-slate-400 text-sm mt-2">
                        {log.reason}
                      </p>

                      <p className="text-slate-500 text-sm mt-2">

                        {new Date(
                          log.timestamp
                        ).toLocaleString()}

                      </p>

                    </div>

                  ))}

                  {data.audit_logs.length === 0 && (

                    <p className="text-slate-400">
                      No administrative actions recorded.
                    </p>

                  )}

                </div>

              </div>

            </>

          )}

        </div>

      </div>

    </div>
  )
}


function Metric({
  title,
  value,
  color
}: {
  title: string
  value: string
  color: string
}) {

  return (

    <div className="bg-[#090e19] border border-slate-700 rounded-xl p-4">

      <p className="text-slate-400 text-sm">
        {title}
      </p>

      <h3 className={`text-2xl font-bold mt-3 ${color}`}>
        {value}
      </h3>

    </div>
  )
}