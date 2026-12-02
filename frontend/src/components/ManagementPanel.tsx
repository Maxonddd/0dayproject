import { useEffect, useState } from 'react'
import { authFetch } from '../auth/auth'
import type { AuthUser } from '../auth/auth'

type User = {
  user_id: string
  role: string
  assets: string[]
}

type Report = {
  id: number
  user_id: string
  asset_id: string
  source: string
  action_type: string
  content: string
  created_at: string
}

const assets = [
  'IT-001', 'TRF-001', 'TRF-002', 'CAM-001',
  'CAM-002', 'IOT-001', 'IOT-002', 'WTR-001', 'PWR-001'
]

// see backend/auth/permissions.py
const roles = [
  'ASSET_OPERATOR', 'ASSET_OWNER', 'SYSTEM_ADMIN',
  'ANALYST', 'OPERATOR', 'FIELD_TECH', 'MANAGER', 'EMPLOYEE'
]

export default function ManagementPanel({ user }: { user: AuthUser }) {
  const admin = !!user.permissions?.includes('users:manage')
  const [open, setOpen] = useState(true)
  const [users, setUsers] = useState<User[]>([])
  const [reports, setReports] = useState<Report[]>([])
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState('ASSET_OPERATOR')
  const [target, setTarget] = useState('')
  const [asset, setAsset] = useState(assets[0])
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)

  const load = async () => {
    try {
      const r = await authFetch('/api/city/assistance-inbox')
      if (!r.ok) throw new Error('Inbox unavailable')
      setReports(await r.json())

      if (admin) {
        const u = await authFetch('/api/auth/admin/users')
        if (!u.ok) throw new Error('Users unavailable')
        setUsers(await u.json())
      }
    } catch {
      setReports([])
      setUsers([])
      setMessage('Unable to load management data')
    }
  }

  useEffect(() => {
    if (!open) return
    void load()
    const timer = setInterval(load, 4000)
    return () => clearInterval(timer)
  }, [open, admin])

  const send = async (
    path: string,
    method: string,
    body?: object
  ) => {
    if (!admin || busy) return
    setBusy(true)
    try {
      const r = await authFetch('/api/auth/admin/' + path, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: body ? JSON.stringify(body) : undefined
      })
      const data = await r.json()
      if (!r.ok) throw new Error(
        typeof data.detail === 'string'
          ? data.detail : 'Request rejected'
      )
      setPassword('')
      setMessage('Operation completed')
      await load()
    } catch (e) {
      setMessage(String(e))
    } finally {
      setBusy(false)
    }
  }

  const field = 'rounded border border-slate-600 bg-slate-900 p-2 text-white'
  const button = 'rounded bg-cyan-700 px-4 py-2 text-white disabled:opacity-50'

  return (
    <section className="m-4 rounded-xl border border-slate-700 bg-[#141d2d] p-4 text-white">
      <button className={button} onClick={() => setOpen(!open)}>
        {open ? 'Close management' : admin
          ? 'System Administration & SOC Inbox'
          : 'Operator Reports'}
      </button>

      {open && (
        <div className="mt-4 space-y-5">
          {admin && (
            <>
              <h2 className="text-xl font-bold">Create User</h2>
              <div className="flex flex-wrap gap-2">
                <input className={field} placeholder="Username"
                  value={username}
                  onChange={e => setUsername(e.target.value)} />
                <input className={field} type="password"
                  placeholder="Password (12+ characters)"
                  value={password}
                  onChange={e => setPassword(e.target.value)} />
                <select className={field} value={role}
                  onChange={e => setRole(e.target.value)}>
                  {roles.map(r => <option key={r}>{r}</option>)}
                </select>
                <button className={button}
                  disabled={busy || username.length < 3 || password.length < 12}
                  onClick={() => send('users', 'POST', {
                    user_id: username, password, role
                  })}>
                  Create
                </button>
              </div>

              <h2 className="text-xl font-bold">Asset Assignments</h2>
              <div className="flex flex-wrap gap-2">
                <select className={field} value={target}
                  onChange={e => setTarget(e.target.value)}>
                  <option value="">Select user</option>
                  {users.filter(u => u.role.startsWith('ASSET_')).map(u =>
                    <option key={u.user_id}>{u.user_id}</option>
                  )}
                </select>
                <select className={field} value={asset}
                  onChange={e => setAsset(e.target.value)}>
                  {assets.map(a => <option key={a}>{a}</option>)}
                </select>
                <button className={button} disabled={busy || !target}
                  onClick={() => send('assignments', 'POST', {
                    user_id: target, asset_id: asset
                  })}>Assign</button>
              </div>

              {users.map(u => (
                <div key={u.user_id}
                  className="rounded bg-slate-900 p-3">
                  <b>{u.user_id}</b> — {u.role}
                  <div className="mt-2 flex flex-wrap gap-2">
                    {u.assets.map(a => (
                      <button key={a} disabled={busy}
                        className="rounded bg-slate-700 px-2 py-1"
                        onClick={() => {
                          if (window.confirm(`Revoke ${a} from ${u.user_id}?`))
                            void send(
                              `assignments/${encodeURIComponent(u.user_id)}/${encodeURIComponent(a)}`,
                              'DELETE'
                            )
                        }}>
                        {a} ×
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </>
          )}

          <h2 className="text-xl font-bold">SOC Assistance Inbox</h2>
          {!reports.length && <p>No reports available.</p>}
          {reports.map(r => (
            <div key={r.id} className="rounded bg-slate-900 p-4">
              <b>{r.asset_id} · {r.action_type} · {r.source}</b>
              <p className="text-sm text-cyan-400">{r.user_id}</p>
              <p className="whitespace-pre-wrap">{r.content}</p>
              <p className="text-xs text-slate-400">{r.created_at}</p>
            </div>
          ))}
          <p>{message}</p>
        </div>
      )}
    </section>
  )
}
