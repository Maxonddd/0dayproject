export type UserRole =
    | 'SYSTEM_ADMIN'
    | 'SOC_ANALYST'
    | 'ASSET_OPERATOR'
    | 'ASSET_OWNER'

export function isGlobalRole(role: UserRole): boolean {
    return role === 'SYSTEM_ADMIN' || role === 'SOC_ANALYST'
}

export function isAssetRole(role: UserRole): boolean {
    return role === 'ASSET_OPERATOR' || role === 'ASSET_OWNER'
}

export function isSystemAdmin(role: UserRole): boolean {
    return role === 'SYSTEM_ADMIN'
}

export function canAssist(role: UserRole): boolean {
    return isGlobalRole(role) || role === 'ASSET_OPERATOR'
}


export interface AuthUser {
    user_id: string
    role: UserRole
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
        role: data.role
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