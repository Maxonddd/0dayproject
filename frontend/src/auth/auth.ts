// See backend/auth/permissions.py
export type UserRole =
    | 'ANALYST' | 'OPERATOR' | 'FIELD_TECH' | 'MANAGER' | 'EMPLOYEE'
    // added by PR #14: system administration and per-asset access
    | 'SYSTEM_ADMIN' | 'ASSET_OPERATOR' | 'ASSET_OWNER'

// Asset owner / operator: sees only the city systems assigned to them.
export function isAssetRole(role: UserRole): boolean {
    return role === 'ASSET_OPERATOR' || role === 'ASSET_OWNER'
}

export interface AuthUser {
    user_id: string
    role: UserRole
    role_label?: string
    permissions?: string[]
}

interface LoginResponse extends AuthUser {
    access_token: string
    token_type: string
}

const TOKEN_KEY = 'sentinelflow_token'


// ==========================
// Token Management
// ==========================

export function getToken(): string | null {

    return sessionStorage.getItem(TOKEN_KEY)
}


export function saveToken(token: string): void {

    sessionStorage.setItem(TOKEN_KEY, token)
}


export function logout(): void {

    sessionStorage.removeItem(TOKEN_KEY)
}


// ==========================
// Login
// ==========================

export async function login(
    userId: string,
    password: string
): Promise<AuthUser> {

    const response = await fetch('/api/auth/login', {

        method: 'POST',

        headers: {
            'Content-Type': 'application/json'
        },

        body: JSON.stringify({
            user_id: userId,
            password: password
        })
    })

    if (response.status === 401) {

        throw new Error('Invalid username or password')
    }

    if (!response.ok) {

        throw new Error('Unable to connect to authentication service')
    }

    const data: LoginResponse = await response.json()

    saveToken(data.access_token)

    return {
        user_id: data.user_id,
        role: data.role,
        role_label: data.role_label,
        permissions: data.permissions
    }
}


// ==========================
// Authenticated Requests
// ==========================

export async function authFetch(
    url: string,
    options: RequestInit = {}
): Promise<Response> {

    const token = getToken()

    if (!token) {

        throw new Error('Authentication required')
    }

    const headers = new Headers(options.headers)

    headers.set(
        'Authorization',
        `Bearer ${token}`
    )

    const response = await fetch(url, {
        ...options,
        headers
    })

    if (response.status === 401) {

        if (getToken() === token) {
            logout()
        }

        throw new Error('Session expired or invalid')
    }

    return response
}


// ==========================
// Current User
// ==========================

export async function getCurrentUser(): Promise<AuthUser> {

    const response = await authFetch('/api/auth/me')

    if (!response.ok) {

        throw new Error('Unable to retrieve current user')
    }

    return response.json()
}


// ==========================
// Session Status
// ==========================

export function isAuthenticated(): boolean {

    return getToken() !== null
}