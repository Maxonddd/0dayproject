import { useState } from 'react'
import type { FormEvent } from 'react'

import {
    ShieldCheck,
    UserRound,
    Lock,
    Eye,
    EyeOff,
    ArrowRight,
    LoaderCircle,
    AlertCircle
} from 'lucide-react'

import { login } from '../auth/auth'
import type { AuthUser } from '../auth/auth'


interface LoginProps {

    onLogin: (user: AuthUser) => void
}


export default function Login({ onLogin }: LoginProps) {

    const [userId, setUserId] = useState('')
    const [password, setPassword] = useState('')
    const [showPassword, setShowPassword] = useState(false)
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState('')


    const handleSubmit = async (
        event: FormEvent<HTMLFormElement>
    ) => {

        event.preventDefault()

        if (loading) return

        setError('')
        setLoading(true)

        try {

            const user = await login(
                userId.trim(),
                password
            )

            setPassword('')

            onLogin(user)

        } catch (error) {

            setError(
                error instanceof Error
                    ? error.message
                    : 'Authentication failed'
            )

        } finally {

            setLoading(false)
        }
    }


    return (

        <div className="min-h-screen bg-[#090e19] text-white flex items-center justify-center p-6">

            <div className="w-full max-w-md">

                {/* Logo */}

                <div className="flex flex-col items-center mb-8">

                    <div className="bg-cyan-500/10 border border-cyan-500/20 rounded-2xl p-5 mb-5">

                        <ShieldCheck
                            size={56}
                            className="text-cyan-400"
                        />

                    </div>

                    <h1 className="text-4xl font-bold tracking-tight">

                        SentinelFlow

                    </h1>

                    <p className="text-slate-400 text-center mt-3 text-sm">

                        Intelligent Security & Access Control

                    </p>

                </div>


                {/* Login Card */}

                <div className="bg-[#141d2d] border border-slate-700 rounded-2xl p-8 shadow-2xl">

                    <h2 className="text-2xl font-bold">

                        Welcome back

                    </h2>

                    <p className="text-slate-400 text-sm mt-2 mb-8">

                        Sign in to your secure workspace

                    </p>


                    <form
                        onSubmit={handleSubmit}
                        className="space-y-5"
                    >

                        {/* Username */}

                        <div>

                            <label
                                htmlFor="username"
                                className="block text-sm text-slate-300 mb-2"
                            >

                                Username

                            </label>

                            <div className="relative">

                                <UserRound
                                    size={19}
                                    className="absolute left-4 top-3.5 text-slate-500"
                                />

                                <input
                                    id="username"
                                    type="text"
                                    value={userId}
                                    onChange={(event) =>
                                        setUserId(event.target.value)
                                    }
                                    placeholder="Enter your username"
                                    autoComplete="username"
                                    maxLength={128}
                                    required
                                    disabled={loading}
                                    className="w-full bg-[#090e19] border border-slate-700 rounded-lg py-3 pl-12 pr-4 outline-none focus:border-cyan-400 transition"
                                />

                            </div>

                        </div>


                        {/* Password */}

                        <div>

                            <label
                                htmlFor="password"
                                className="block text-sm text-slate-300 mb-2"
                            >

                                Password

                            </label>

                            <div className="relative">

                                <Lock
                                    size={19}
                                    className="absolute left-4 top-3.5 text-slate-500"
                                />

                                <input
                                    id="password"
                                    type={
                                        showPassword
                                            ? 'text'
                                            : 'password'
                                    }
                                    value={password}
                                    onChange={(event) =>
                                        setPassword(event.target.value)
                                    }
                                    placeholder="Enter your password"
                                    autoComplete="current-password"
                                    maxLength={1024}
                                    required
                                    disabled={loading}
                                    className="w-full bg-[#090e19] border border-slate-700 rounded-lg py-3 pl-12 pr-12 outline-none focus:border-cyan-400 transition"
                                />

                                <button
                                    type="button"
                                    aria-label={
                                        showPassword
                                            ? 'Hide password'
                                            : 'Show password'
                                    }
                                    onClick={() =>
                                        setShowPassword(!showPassword)
                                    }
                                    className="absolute right-4 top-3.5 text-slate-500 hover:text-cyan-400"
                                >

                                    {showPassword
                                        ? <EyeOff size={19} />
                                        : <Eye size={19} />
                                    }

                                </button>

                            </div>

                        </div>


                        {/* Error Message */}

                        {error && (

                            <div
                                role="alert"
                                className="flex items-center gap-3 bg-red-500/10 border border-red-500/30 text-red-400 rounded-lg p-3 text-sm"
                            >

                                <AlertCircle
                                    size={20}
                                    className="shrink-0"
                                />

                                {error}

                            </div>

                        )}


                        {/* Submit Button */}

                        <button
                            type="submit"
                            disabled={
                                loading ||
                                !userId.trim() ||
                                !password
                            }
                            className="w-full bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 disabled:cursor-not-allowed rounded-lg py-3.5 font-semibold flex items-center justify-center gap-3 transition"
                        >

                            {loading ? (

                                <>

                                    <LoaderCircle
                                        size={20}
                                        className="animate-spin"
                                    />

                                    Authenticating...

                                </>

                            ) : (

                                <>

                                    Sign In

                                    <ArrowRight size={20} />

                                </>

                            )}

                        </button>

                    </form>


                    {/* Security Footer */}

                    <div className="border-t border-slate-700 mt-8 pt-5 flex items-center justify-center gap-2 text-slate-400 text-xs">

                        <ShieldCheck
                            size={17}
                            className="text-cyan-400"
                        />

                        Secure Authentication

                    </div>

                </div>


                {/* Footer */}

                <p className="text-center text-slate-500 text-xs mt-8">

                    SentinelFlow © 2026 · Security Operations Platform

                </p>

            </div>

        </div>
    )
}