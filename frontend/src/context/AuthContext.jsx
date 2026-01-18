/**
 * Authentication Context
 * ======================
 * 
 * Global state provider for user authentication. Manages session persistence,
 * OAuth redirections, and guest mode state.
 * 
 * Exports:
 * - AuthProvider: Wrapper for the application root
 * - useAuth: Custom hook for accessing auth state and methods
 * 
 * Author: Aryan Verma, Shan Truong, Jerry Wu
 * Last Edited: 2026-01-17
 */

import { createContext, useContext, useState, useEffect } from 'react'
import api from '../config'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
    const [user, setUser] = useState(null)
    const [loading, setLoading] = useState(true)
    const [isGuest, setIsGuest] = useState(false)
    const [authError, setAuthError] = useState(null)

    useEffect(() => {
        // Check if user chose guest mode in this session
        const guestMode = sessionStorage.getItem('haven_guest_mode')
        if (guestMode === 'true') {
            setIsGuest(true)
            setLoading(false)
        } else {
            checkAuth()
        }
    }, [])

    const checkAuth = async () => {
        try {
            // Create an AbortController for timeout
            const controller = new AbortController()
            const timeoutId = setTimeout(() => controller.abort(), 5000) // 5 second timeout

            const response = await fetch(api.authMe, {
                credentials: 'include',  // Important: send cookies
                signal: controller.signal
            })

            clearTimeout(timeoutId)

            if (response.ok) {
                const userData = await response.json()
                setUser(userData)
            } else {
                // Auth failed (401, etc.) - user is not logged in
                setUser(null)
            }
        } catch (error) {
            // Network error, timeout, or backend down - treat as not logged in
            if (error.name === 'AbortError') {
                console.warn('Auth check timed out - continuing as guest')
            } else {
                console.warn('Auth check failed:', error.message, '- continuing as guest')
            }
            setUser(null)
        } finally {
            // ALWAYS set loading to false, regardless of outcome
            setLoading(false)
        }
    }

    // Login with GitHub OAuth (redirect)
    const loginWithGithub = () => {
        window.location.href = api.authGithubLogin
    }

    // Login with Google OAuth (redirect)
    const loginWithGoogle = () => {
        window.location.href = api.authGoogleLogin
    }

    // Login with username/email and password
    const loginLocal = async (usernameOrEmail, password) => {
        setAuthError(null)
        try {
            const response = await fetch(api.authLogin, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                credentials: 'include',
                body: JSON.stringify({
                    username_or_email: usernameOrEmail,
                    password: password
                })
            })

            const data = await response.json()

            if (!response.ok) {
                setAuthError(data.detail || 'Login failed')
                return false
            }

            setUser(data.user)
            setIsGuest(false)
            sessionStorage.removeItem('haven_guest_mode')
            return true

        } catch (error) {
            console.error('Login error:', error)
            setAuthError('Network error. Please try again.')
            return false
        }
    }

    // Register new account with username/password
    const register = async (username, password, email = null) => {
        setAuthError(null)
        try {
            const response = await fetch(api.authRegister, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                credentials: 'include',
                body: JSON.stringify({
                    username: username,
                    password: password,
                    email: email || null
                })
            })

            const data = await response.json()

            if (!response.ok) {
                setAuthError(data.detail || 'Registration failed')
                return false
            }

            setUser(data.user)
            setIsGuest(false)
            sessionStorage.removeItem('haven_guest_mode')
            return true

        } catch (error) {
            console.error('Registration error:', error)
            setAuthError('Network error. Please try again.')
            return false
        }
    }

    // Continue as guest (no persistence)
    const continueAsGuest = () => {
        setIsGuest(true)
        setUser(null)
        sessionStorage.setItem('haven_guest_mode', 'true')
    }

    // Exit guest mode
    const exitGuestMode = () => {
        setIsGuest(false)
        sessionStorage.removeItem('haven_guest_mode')
    }

    const logout = async () => {
        try {
            await fetch(api.authLogout, {
                method: 'POST',
                credentials: 'include'
            })
        } catch (error) {
            console.error('Logout failed:', error)
        }
        setUser(null)
        setIsGuest(false)
        sessionStorage.removeItem('haven_guest_mode')
    }

    const clearError = () => {
        setAuthError(null)
    }

    const value = {
        user,
        loading,
        isAuthenticated: !!user,
        isGuest,
        authError,
        // OAuth methods
        loginWithGithub,
        loginWithGoogle,
        // Local auth methods
        loginLocal,
        register,
        // Guest mode
        continueAsGuest,
        exitGuestMode,
        // General
        logout,
        checkAuth,
        clearError,
        // Legacy alias
        login: loginWithGithub
    }

    return (
        <AuthContext.Provider value={value}>
            {children}
        </AuthContext.Provider>
    )
}

export function useAuth() {
    const context = useContext(AuthContext)
    if (!context) {
        throw new Error('useAuth must be used within an AuthProvider')
    }
    return context
}

export default AuthContext
