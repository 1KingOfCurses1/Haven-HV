/**
 * Login Page Component
 * ====================
 * 
 * Authentication hub for the application. Supports multiple providers:
 * - GitHub OAuth
 * - Google OAuth
 * - Local Username/Password (Standard and Guest mode)
 * 
 * Works in conjunction with AuthContext to manage user sessions.
 * 
 * Author: Aryan Verma, Shan Truong, Jerry Wu
 * Last Edited: 2026-01-17
 */

import { useState } from 'react'
import { useAuth } from '../context/AuthContext'
import './LoginPage.css'

function LoginPage() {
    const {
        loginWithGithub,
        loginWithGoogle,
        loginLocal,
        register,
        continueAsGuest,
        authError,
        clearError,
        loading
    } = useAuth()

    const [mode, setMode] = useState('login') // 'login' or 'register'
    const [formData, setFormData] = useState({
        username: '',
        email: '',
        password: '',
        confirmPassword: ''
    })
    const [validationError, setValidationError] = useState('')
    const [isSubmitting, setIsSubmitting] = useState(false)

    const handleInputChange = (e) => {
        const { name, value } = e.target
        setFormData(prev => ({ ...prev, [name]: value }))
        setValidationError('')
        clearError()
    }

    const validatePassword = (password) => {
        if (password.length < 6) {
            return 'Password must be at least 6 characters'
        }
        if (!/[A-Z]/.test(password)) {
            return 'Password must contain an uppercase letter'
        }
        if (!/[a-z]/.test(password)) {
            return 'Password must contain a lowercase letter'
        }
        if (!/[0-9]/.test(password)) {
            return 'Password must contain a number'
        }
        return ''
    }

    const handleSubmit = async (e) => {
        e.preventDefault()
        setValidationError('')
        clearError()

        if (mode === 'register') {
            // Validate password
            const passwordError = validatePassword(formData.password)
            if (passwordError) {
                setValidationError(passwordError)
                return
            }

            // Check password confirmation
            if (formData.password !== formData.confirmPassword) {
                setValidationError('Passwords do not match')
                return
            }

            // Validate username
            if (formData.username.length < 3) {
                setValidationError('Username must be at least 3 characters')
                return
            }

            setIsSubmitting(true)
            const success = await register(
                formData.username,
                formData.password,
                formData.email || null
            )
            setIsSubmitting(false)

            if (!success) {
                // Error is already set in authError by the register function
            }
        } else {
            // Login
            if (!formData.username) {
                setValidationError('Please enter your username or email')
                return
            }
            if (!formData.password) {
                setValidationError('Please enter your password')
                return
            }

            setIsSubmitting(true)
            const success = await loginLocal(formData.username, formData.password)
            setIsSubmitting(false)
        }
    }

    if (loading) {
        return (
            <div className="login-page">
                <div className="login-loading">
                    <div className="spinner-ring">
                        <svg viewBox="0 0 50 50">
                            <circle cx="25" cy="25" r="20" fill="none" strokeWidth="4" />
                        </svg>
                    </div>
                    <p>Loading...</p>
                </div>
            </div>
        )
    }

    return (
        <div className="login-page">
            <div className="login-container">
                <div className="login-header">
                    <div className="login-logo">
                        <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                            <path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
                            <polyline points="9 22 9 12 15 12 15 22" />
                        </svg>
                    </div>
                    <h1>Haven</h1>
                    <p className="login-subtitle">Your AI Staff Engineer</p>
                </div>

                <div className="login-card">
                    <h2>{mode === 'login' ? 'Welcome Back' : 'Create Account'}</h2>
                    <p className="login-description">
                        {mode === 'login'
                            ? 'Sign in to analyze repositories and continue your work.'
                            : 'Create an account to save your analyzed repos and chat history.'
                        }
                    </p>

                    {/* OAuth Buttons */}
                    <div className="oauth-buttons">
                        <button className="btn-github" onClick={loginWithGithub}>
                            <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
                                <path d="M12 0c-6.626 0-12 5.373-12 12 0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23.957-.266 1.983-.399 3.003-.404 1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.293c0 .319.192.694.801.576 4.765-1.589 8.199-6.086 8.199-11.386 0-6.627-5.373-12-12-12z" />
                            </svg>
                            Continue with GitHub
                        </button>
                        <button className="btn-google" onClick={loginWithGoogle}>
                            <svg width="20" height="20" viewBox="0 0 24 24">
                                <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
                                <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
                                <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" />
                                <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
                            </svg>
                            Continue with Google
                        </button>
                    </div>

                    <div className="divider">
                        <span>or</span>
                    </div>

                    {/* Local Auth Form */}
                    <form onSubmit={handleSubmit} className="auth-form">
                        <div className="form-group">
                            <input
                                type="text"
                                name="username"
                                placeholder={mode === 'login' ? 'Username or Email' : 'Username'}
                                value={formData.username}
                                onChange={handleInputChange}
                                autoComplete={mode === 'login' ? 'username' : 'new-username'}
                            />
                        </div>

                        {mode === 'register' && (
                            <div className="form-group">
                                <input
                                    type="email"
                                    name="email"
                                    placeholder="Email (optional)"
                                    value={formData.email}
                                    onChange={handleInputChange}
                                    autoComplete="email"
                                />
                                <span className="input-hint">Allows email login & OAuth linking</span>
                            </div>
                        )}

                        <div className="form-group">
                            <input
                                type="password"
                                name="password"
                                placeholder="Password"
                                value={formData.password}
                                onChange={handleInputChange}
                                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                            />
                        </div>

                        {mode === 'register' && (
                            <div className="form-group">
                                <input
                                    type="password"
                                    name="confirmPassword"
                                    placeholder="Confirm Password"
                                    value={formData.confirmPassword}
                                    onChange={handleInputChange}
                                    autoComplete="new-password"
                                />
                                <span className="input-hint">Min 6 chars, uppercase, lowercase, number</span>
                            </div>
                        )}

                        {(validationError || authError) && (
                            <div className="error-message">
                                {validationError || authError}
                            </div>
                        )}

                        <button
                            type="submit"
                            className="btn-primary"
                            disabled={isSubmitting}
                        >
                            {isSubmitting ? (
                                <>
                                    <span className="spinner"></span>
                                    {mode === 'login' ? 'Signing in...' : 'Creating account...'}
                                </>
                            ) : (
                                mode === 'login' ? 'Sign In' : 'Create Account'
                            )}
                        </button>
                    </form>

                    <div className="auth-switch">
                        {mode === 'login' ? (
                            <p>
                                Don't have an account?{' '}
                                <button
                                    type="button"
                                    className="link-button"
                                    onClick={() => {
                                        setMode('register')
                                        setFormData({ username: '', email: '', password: '', confirmPassword: '' })
                                        setValidationError('')
                                        clearError()
                                    }}
                                >
                                    Sign up
                                </button>
                            </p>
                        ) : (
                            <p>
                                Already have an account?{' '}
                                <button
                                    type="button"
                                    className="link-button"
                                    onClick={() => {
                                        setMode('login')
                                        setFormData({ username: '', email: '', password: '', confirmPassword: '' })
                                        setValidationError('')
                                        clearError()
                                    }}
                                >
                                    Sign in
                                </button>
                            </p>
                        )}
                    </div>

                    <div className="guest-option">
                        <button
                            type="button"
                            className="btn-ghost"
                            onClick={continueAsGuest}
                        >
                            Continue as Guest
                        </button>
                        <span className="guest-hint">Data won't be saved</span>
                    </div>
                </div>

                <div className="login-features">
                    <div className="feature">
                        <span className="feature-icon">📖</span>
                        <span>Analyze any GitHub repo</span>
                    </div>
                    <div className="feature">
                        <span className="feature-icon">💬</span>
                        <span>Chat with your codebase</span>
                    </div>
                    <div className="feature">
                        <span className="feature-icon">🔗</span>
                        <span>Visualize dependencies</span>
                    </div>
                    <div className="feature">
                        <span className="feature-icon">🛠️</span>
                        <span>Generate refactor plans</span>
                    </div>
                </div>
            </div>
        </div>
    )
}

export default LoginPage
