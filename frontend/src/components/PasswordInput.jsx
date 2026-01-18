/**
 * Password Input Component
 * ========================
 *
 * Reusable password input field with visibility toggle.
 * Displays an eye icon (when hidden) or eye-slash icon (when visible)
 * inside the input on the right side.
 *
 * Features:
 * - Toggle password visibility (type="password" ⇄ type="text")
 * - Accessible (keyboard navigation, dynamic aria-labels)
 * - Maintains existing autocomplete and validation behavior
 *
 * Author: Haven Team
 * Last Edited: 2026-01-18
 */

import { useState } from 'react'
import './PasswordInput.css'

function PasswordInput({
    name,
    placeholder,
    value,
    onChange,
    autoComplete,
    className = ''
}) {
    const [showPassword, setShowPassword] = useState(false)

    const togglePasswordVisibility = () => {
        setShowPassword(prev => !prev)
    }

    return (
        <div className="password-input-wrapper">
            <input
                type={showPassword ? 'text' : 'password'}
                name={name}
                placeholder={placeholder}
                value={value}
                onChange={onChange}
                autoComplete={autoComplete}
                className={`password-input ${className}`}
            />
            <button
                type="button"
                className="password-toggle-btn"
                onClick={togglePasswordVisibility}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                tabIndex={0}
            >
                {showPassword ? (
                    // Eye icon (password is visible)
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                        <circle cx="12" cy="12" r="3" />
                    </svg>
                ) : (
                    // Eye-slash icon (password is hidden)
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24" />
                        <line x1="1" y1="1" x2="23" y2="23" />
                    </svg>
                )}
            </button>
        </div>
    )
}

export default PasswordInput
