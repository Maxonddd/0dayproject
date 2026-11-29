import { useState, useEffect, useRef } from 'react'

import {
  ShieldCheck,
  ShieldAlert,
  Home,
  Folder,
  Building2,
  Server,
  Lock,
  UserRound
} from 'lucide-react'

import { authFetch } from '../auth/auth'
import type { AuthUser } from '../auth/auth'


interface EmployeeWorkspaceProps {
  user: AuthUser
}


interface Permissions {
  user_id: string
  restricted: boolean
  access_mode: string
  allowed_resources: string[]
}


interface ResourceData {
  title: string
  content: string | string[]
}


const resources = [
  {
    id: 'HOME',
    title: 'Home',
    description: 'Your personal workspace',
    icon: Home
  },
  {
    id: 'PERSONAL_FILES',
    title: 'Personal Files',
    description: 'Your personal documents',
    icon: Folder
  },
  {
    id: 'COMPANY_FILES',
    title: 'Company Files',
    description: 'Sensitive organizational documents',
    icon: Building2
  },
  {
    id: 'INTERNAL_RESOURCES',
    title: 'Internal Resources',
    description: 'Internal organizational systems',
    icon: Server
  }
]


function EmployeeWorkspace({
  user
}: EmployeeWorkspaceProps) {

  const userId = user.user_id

  const [permissions, setPermissions] =
    useState<Permissions | null>(null)

  const [resourceData, setResourceData] =
    useState<ResourceData | null>(null)

  const [selectedResource, setSelectedResource] =
    useState<string | null>(null)

  const [error, setError] = useState('')

  const [connectionError, setConnectionError] =
    useState(false)

  const [loading, setLoading] = useState(false)

  const requestRef = useRef<AbortController | null>(null)


  // ==========================
  // Refresh permissions
  // ==========================

  useEffect(() => {

    let active = true
    let pending = false

    const controller = new AbortController()

    setPermissions(null)
    setResourceData(null)
    setSelectedResource(null)
    setError('')

    const loadPermissions = async () => {

      if (pending) return

      pending = true

      try {

        const response = await authFetch(
          `/api/users/${encodeURIComponent(userId)}/permissions`,
          {
            signal: controller.signal
          }
        )

        if (!response.ok) {
          throw new Error('Failed to load permissions')
        }

        const data: Permissions = await response.json()

        if (data.user_id !== userId) {
          throw new Error('Invalid user identity')
        }

        if (!active) return

        setPermissions(data)
        setConnectionError(false)

      } catch {

        if (!active) return

        setPermissions(null)
        setConnectionError(true)

      } finally {

        pending = false
      }
    }

    loadPermissions()

    const interval = setInterval(
      loadPermissions,
      1000
    )

    return () => {

      active = false

      controller.abort()

      requestRef.current?.abort()

      clearInterval(interval)
    }

  }, [userId])


  // ==========================
  // Handle permission revocation
  // ==========================

  useEffect(() => {

    if (
      selectedResource &&
      (
        !permissions ||
        !permissions.allowed_resources.includes(
          selectedResource
        )
      )
    ) {

      requestRef.current?.abort()

      setResourceData(null)

      setError(
        'Access unavailable or revoked by SentinelFlow.'
      )
    }

  }, [permissions, selectedResource])


  // ==========================
  // Request protected resource
  // ==========================

  const accessResource = async (resource: string) => {

    if (!permissions || loading) return

    const controller = new AbortController()

    requestRef.current?.abort()

    requestRef.current = controller

    setError('')
    setResourceData(null)
    setSelectedResource(resource)
    setLoading(true)

    try {

      const response = await authFetch(
        `/api/resources/${resource}?user_id=${encodeURIComponent(userId)}`,
        {
          signal: controller.signal
        }
      )

      if (controller.signal.aborted) return

      if (response.status === 403) {

        setError(
          'Access denied by SentinelFlow security policy.'
        )

        return
      }

      if (!response.ok) {

        throw new Error('Resource unavailable')
      }

      const data = await response.json()

      if (controller.signal.aborted) return

      if (data.user_id !== userId) {

        throw new Error('Invalid resource identity')
      }

      setResourceData(data.data)

    } catch {

      if (!controller.signal.aborted) {

        setError(
          'Unable to access the requested resource.'
        )
      }

    } finally {

      if (requestRef.current === controller) {

        requestRef.current = null

        setLoading(false)
      }
    }
  }


  const restricted = permissions?.restricted === true

  const visibleResource =
    permissions?.user_id === userId &&
    selectedResource !== null &&
    permissions.allowed_resources.includes(
      selectedResource
    )
      ? resourceData
      : null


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
              Employee Workspace
            </p>

          </div>

        </div>


        {/* Authenticated Identity */}

        <div className="flex items-center gap-3 bg-[#141d2d] border border-slate-700 rounded-lg px-4 py-3">

          <UserRound className="text-cyan-400" />

          <div>

            <p className="font-semibold">
              {userId}
            </p>

            <p className="text-xs text-slate-400">
              Authenticated Identity
            </p>

          </div>

          <Lock
            size={17}
            className="text-green-400 ml-3"
          />

        </div>

      </header>


      <main className="max-w-6xl mx-auto p-8">

        <h2 className="text-3xl font-bold mb-2">

          Welcome to your workspace

        </h2>

        <p className="text-slate-400 mb-8">

          Your access is continuously monitored
          by SentinelFlow.

        </p>


        {/* Security Status */}

        <div
          className={`border rounded-xl p-6 mb-8 flex items-center gap-5 ${
            !permissions
              ? 'border-slate-700 bg-slate-900'
              : restricted
                ? 'border-red-800 bg-red-950/30'
                : 'border-green-800 bg-green-950/30'
          }`}
        >

          {restricted || !permissions ? (

            <ShieldAlert
              size={48}
              className={
                restricted
                  ? 'text-red-400'
                  : 'text-slate-400'
              }
            />

          ) : (

            <ShieldCheck
              size={48}
              className="text-green-400"
            />

          )}

          <div>

            <h3
              className={`text-xl font-bold ${
                !permissions
                  ? 'text-slate-400'
                  : restricted
                    ? 'text-red-400'
                    : 'text-green-400'
              }`}
            >

              {!permissions
                ? connectionError
                  ? 'Security Service Unavailable'
                  : 'Checking Permissions...'
                : restricted
                  ? 'Restricted Access Mode'
                  : 'Normal Access Mode'}

            </h3>

            <p className="text-slate-400 mt-1">

              {!permissions
                ? 'Resource access is unavailable.'
                : restricted
                  ? 'Suspicious activity was detected. Your access has been temporarily limited.'
                  : 'Your organizational resources are available.'}

            </p>

          </div>

        </div>


        {/* Resource Cards */}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">

          {resources.map((resource) => {

            const Icon = resource.icon

            const allowed =
              permissions?.user_id === userId &&
              permissions.allowed_resources.includes(
                resource.id
              )

            return (

              <button
                key={resource.id}
                disabled={!permissions || loading}
                onClick={() =>
                  accessResource(resource.id)
                }
                className={`text-left rounded-xl border p-6 transition disabled:opacity-50 ${
                  allowed
                    ? 'bg-[#141d2d] border-slate-700 hover:border-cyan-400'
                    : 'bg-red-950/20 border-red-900 hover:border-red-500'
                }`}
              >

                <div className="flex items-center justify-between mb-5">

                  <Icon
                    size={40}
                    className={
                      allowed
                        ? 'text-cyan-400'
                        : 'text-red-400'
                    }
                  />

                  {allowed ? (

                    <ShieldCheck
                      className="text-green-400"
                    />

                  ) : (

                    <Lock
                      className="text-red-400"
                    />

                  )}

                </div>

                <h3 className="text-xl font-bold">

                  {resource.title}

                </h3>

                <p className="text-slate-400 text-sm mt-2">

                  {resource.description}

                </p>

                <p
                  className={`mt-4 text-sm font-bold ${
                    allowed
                      ? 'text-green-400'
                      : 'text-red-400'
                  }`}
                >

                  {allowed
                    ? 'ACCESS AVAILABLE'
                    : permissions
                      ? 'ACCESS RESTRICTED'
                      : 'ACCESS UNAVAILABLE'}

                </p>

              </button>

            )
          })}

        </div>


        {/* Loading */}

        {loading && (

          <p className="text-slate-400 mt-6">

            Loading resource...

          </p>

        )}


        {/* Access Denied */}

        {error && (

          <div className="mt-8 border border-red-800 bg-red-950/30 rounded-xl p-6">

            <div className="flex items-center gap-3">

              <Lock className="text-red-400" />

              <h3 className="text-xl font-bold text-red-400">

                Access Unavailable

              </h3>

            </div>

            <p className="text-slate-300 mt-3">

              {error}

            </p>

          </div>

        )}


        {/* Resource Content */}

        {visibleResource && (

          <div className="mt-8 bg-[#141d2d] border border-slate-700 rounded-xl p-6">

            <h3 className="text-xl font-bold text-cyan-400 mb-4">

              {visibleResource.title}

            </h3>

            {Array.isArray(visibleResource.content) ? (

              <div className="space-y-3">

                {visibleResource.content.map((item) => (

                  <div
                    key={item}
                    className="bg-[#090e19] border border-slate-800 rounded-lg p-4 flex items-center gap-3"
                  >

                    <Folder className="text-cyan-400" />

                    {item}

                  </div>

                ))}

              </div>

            ) : (

              <p>{visibleResource.content}</p>

            )}

          </div>

        )}

      </main>

    </div>

  )
}


export default EmployeeWorkspace