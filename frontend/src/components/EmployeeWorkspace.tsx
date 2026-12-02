import { useEffect, useState } from 'react'
import { ShieldCheck, Server, Activity } from 'lucide-react'
import { authFetch } from '../auth/auth'
import type { AuthUser } from '../auth/auth'

interface Asset {
  asset_id: string
  name: string
  asset_type: string
  criticality: number
  risk_score: number
  operational_status: string
  security_status: string
  backup_available: boolean
  backup_active: boolean
}

interface AssetEvent {
  event_id: string
  event_type: string
  timestamp: string
  risk_score: number
  classification: string
  details: string
}

interface Incident {
  incident_id: string
  risk_score: number
}

interface AssetDetails {
  asset: Asset
  events: AssetEvent[]
  incidents: Incident[]
}

interface ResponsePlan {
  plan_id: string
  status: string
  verified_steps: number
  total_steps: number
  steps: { action: string; status: string }[]
}

type Source = 'REAL' | 'SIMULATION'
type Action = 'REPORT' | 'COMMENT' | 'RECOMMEND'

export default function EmployeeWorkspace(
  { user }: { user: AuthUser }
) {
  const [assets, setAssets] = useState<Asset[]>([])
  const [selected, setSelected] = useState('')
  const [source, setSource] = useState<Source>('REAL')
  const [details, setDetails] = useState<AssetDetails | null>(null)
  const [plans, setPlans] = useState<ResponsePlan[]>([])
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [content, setContent] = useState('')
  const [incident, setIncident] = useState('')
  const [action, setAction] = useState<Action>('REPORT')
  const [sending, setSending] = useState(false)

  const operator = user.role === 'ASSET_OPERATOR'

  useEffect(() => {
    let active = true
    let pending = false
    const controller = new AbortController()

    const load = async () => {
      if (pending) return
      pending = true

      try {
        const response = await authFetch('/api/city/my-assets', {
          signal: controller.signal
        })

        if (!response.ok) throw new Error()

        const data = await response.json()

        if (data.user_id !== user.user_id) throw new Error()
        if (!active) return

        const list: Asset[] = data.assets
        setAssets(list)

        setSelected(previous =>
          list.some(a => a.asset_id === previous)
            ? previous
            : list[0]?.asset_id || ''
        )
      } catch {
        if (active) {
          setAssets([])
          setSelected('')
          setDetails(null)
          setPlans([])
        }
      } finally {
        pending = false
      }
    }

    load()
    const timer = setInterval(load, 3000)

    return () => {
      active = false
      controller.abort()
      clearInterval(timer)
    }
  }, [user.user_id])

  useEffect(() => {
    setDetails(null)
    setPlans([])
    setIncident('')
    setContent('')
    setMessage('')
    setError('')

    if (!selected) return

    let active = true
    let pending = false
    const controller = new AbortController()

    const base = `/api/city/my-assets/${encodeURIComponent(selected)}`

    const load = async () => {
      if (pending) return
      pending = true

      try {
        const [assetResponse, planResponse] = await Promise.all([
          authFetch(`${base}?source=${source}`, {
            signal: controller.signal
          }),
          authFetch(`${base}/response-progress?source=${source}`, {
            signal: controller.signal
          })
        ])

        if (!assetResponse.ok || !planResponse.ok) {
          throw new Error()
        }

        const assetData = await assetResponse.json()
        const planData = await planResponse.json()

        if (!active) return

        setDetails(assetData)
        setPlans(planData)
        setError('')
      } catch {
        if (active) {
          setDetails(null)
          setPlans([])
          setError('Asset information unavailable or access denied.')
        }
      } finally {
        pending = false
      }
    }

    load()
    const timer = setInterval(load, 2000)

    return () => {
      active = false
      controller.abort()
      clearInterval(timer)
    }
  }, [selected, source])

  const submit = async () => {
    if (!operator || !selected || !content.trim() || sending) return

    setSending(true)
    setMessage('')

    try {
      const response = await authFetch(
        `/api/city/my-assets/${encodeURIComponent(selected)}/assistance`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            action_type: action,
            source,
            incident_id: incident || null,
            content: content.trim()
          })
        }
      )

      if (!response.ok) throw new Error()

      setContent('')
      setMessage('Assistance recorded successfully.')
    } catch {
      setMessage('Submission rejected or unavailable.')
    } finally {
      setSending(false)
    }
  }

  const panel = 'rounded-xl border border-slate-700 bg-[#141d2d] p-5'

  const visible = details?.asset.asset_id === selected &&
    assets.some(a => a.asset_id === selected)

  return (
    <main className="mx-auto max-w-7xl space-y-6 p-6">

      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <ShieldCheck className="text-cyan-400" size={36} />
          <div>
            <h1 className="text-2xl font-bold">My City Assets</h1>
            <p className="text-slate-400">
              {operator ? 'Asset Operator' : 'Asset Owner — Read Only'}
            </p>
          </div>
        </div>

        <select
          value={source}
          onChange={e => setSource(e.target.value as Source)}
          className="rounded-lg bg-slate-800 p-3"
        >
          <option value="REAL">Real environment</option>
          <option value="SIMULATION">Simulation</option>
        </select>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        {assets.map(asset => (
          <button
            key={asset.asset_id}
            onClick={() => setSelected(asset.asset_id)}
            className={`${panel} text-left ${
              selected === asset.asset_id ? 'ring-2 ring-cyan-400' : ''
            }`}
          >
            <Server className="mb-3 text-cyan-400" />
            <h2 className="font-bold">{asset.name}</h2>
            <p className="text-slate-400">{asset.asset_id}</p>
            <p>Criticality: {asset.criticality}/5</p>
          </button>
        ))}
      </div>

      {!assets.length && (
        <p className={panel}>No accessible assets.</p>
      )}

      {error && <p className="text-red-400">{error}</p>}

      {visible && details && (
        <>
          <section className={panel}>
            <h2 className="mb-4 text-xl font-bold">
              {details.asset.name}
            </h2>

            <div className="grid gap-4 md:grid-cols-4">
              <div>Risk: {details.asset.risk_score}/100</div>
              <div>Status: {details.asset.operational_status}</div>
              <div>Security: {details.asset.security_status}</div>
              <div>
                Backup: {details.asset.backup_active
                  ? 'ACTIVE'
                  : details.asset.backup_available
                    ? 'AVAILABLE'
                    : 'UNAVAILABLE'}
              </div>
            </div>
          </section>

          <section className={panel}>
            <h2 className="mb-4 text-xl font-bold">Asset Events</h2>

            {!details.events.length && <p>No recorded events.</p>}

            {[...details.events].reverse().slice(0, 50).map(event => (
              <div key={event.event_id}
                className="border-b border-slate-700 py-3">
                <div className="flex justify-between gap-3">
                  <b>{event.event_type}</b>
                  <span>Risk {event.risk_score}</span>
                </div>
                <p className="text-cyan-400">{event.classification}</p>
                <p className="text-sm text-slate-400">{event.timestamp}</p>
                <p>{event.details}</p>
              </div>
            ))}
          </section>

          <section className={panel}>
            <h2 className="mb-4 flex gap-2 text-xl font-bold">
              <Activity /> Response Progress
            </h2>

            {!plans.length && <p>No response plans.</p>}

            {plans.map(plan => (
              <div key={plan.plan_id} className="mb-4 rounded-lg bg-slate-900 p-4">
                <p className="font-bold">{plan.status}</p>
                <p>{plan.verified_steps}/{plan.total_steps} verified</p>

                <progress
                  className="my-3 w-full"
                  value={plan.verified_steps}
                  max={plan.total_steps || 1}
                />

                {plan.steps.map((step, index) => (
                  <p key={index} className="text-sm text-slate-300">
                    {index + 1}. {step.action} — {step.status}
                  </p>
                ))}
              </div>
            ))}
          </section>

          {operator && (
            <section className={panel}>
              <h2 className="mb-4 text-xl font-bold">Assist SOC</h2>

              <select
                value={action}
                disabled={sending}
                onChange={e => setAction(e.target.value as Action)}
                className="mb-3 w-full rounded-lg bg-slate-800 p-3"
              >
                <option value="REPORT">Report an issue</option>
                <option value="COMMENT">Incident comment</option>
                <option value="RECOMMEND">Recommend a response</option>
              </select>

              <select
                value={incident}
                disabled={sending}
                onChange={e => setIncident(e.target.value)}
                className="mb-3 w-full rounded-lg bg-slate-800 p-3"
              >
                <option value="">Select incident</option>
                {details.incidents.map(item => (
                  <option key={item.incident_id} value={item.incident_id}>
                    {item.incident_id} — Risk {item.risk_score}
                  </option>
                ))}
              </select>

              <textarea
                value={content}
                disabled={sending}
                maxLength={2000}
                onChange={e => setContent(e.target.value)}
                className="w-full rounded-lg bg-slate-800 p-3"
                placeholder="Describe your findings..."
              />

              <button
                onClick={submit}
                disabled={sending || !content.trim() ||
                  (action !== 'REPORT' && !incident)}
                className="mt-3 rounded-lg bg-cyan-700 px-5 py-3 disabled:opacity-40"
              >
                Submit to SOC
              </button>

              <p className="mt-3">{message}</p>
            </section>
          )}
        </>
      )}
    </main>
  )
}
