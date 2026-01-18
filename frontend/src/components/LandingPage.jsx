/**
 * Landing Page Component
 * ======================
 * 
 * The visual entry point for the application. Features a high-engagement,
 * design-heavy layout focusing on the core value proposition.
 * 
 * Responsibilities:
 * - Render marketing content and feature highlights
 * - Handle repository URL submission
 * - Initiate analysis through the parent component
 * 
 * Author: Aryan Verma, Shan Truong, Jerry Wu
 * Last Edited: 2026-01-17
 */

import { useState } from 'react'
import './LandingPage.css'
import LearnMoreModal from './LearnMoreModal'

function LandingPage({ onAnalyze }) {
    const [repoUrl, setRepoUrl] = useState('')
    const [isLoading, setIsLoading] = useState(false)
    const [showInput, setShowInput] = useState(false)
    const [showLearnMore, setShowLearnMore] = useState(false)

    const handleSubmit = async (e) => {
        e.preventDefault()
        if (!repoUrl.trim()) return

        setIsLoading(true)
        await onAnalyze(repoUrl)
    }

    return (
        <div className="landing">
            {/* Colorful gradient glow */}
            <div className="gradient-glow"></div>

            <div className="landing-content">
                {/* Header */}
                <div className="landing-header animate-slideUp">
                    <h1>Haven</h1>
                    <p className="tagline">
                        Your AI staff engineer for code. Analyze any GitHub repository,
                        ask questions, and plan refactors with confidence.
                    </p>
                </div>

                {/* Action Buttons */}
                {!showInput ? (
                    <div className="landing-buttons animate-slideUp">
                        <button
                            className="btn-primary-landing"
                            onClick={() => setShowInput(true)}
                        >
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                <path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.87a3.37 3.37 0 0 0-.94-2.61c3.14-.35 6.44-1.54 6.44-7A5.44 5.44 0 0 0 20 4.77 5.07 5.07 0 0 0 19.91 1S18.73.65 16 2.48a13.38 13.38 0 0 0-7 0C6.27.65 5.09 1 5.09 1A5.07 5.07 0 0 0 5 4.77a5.44 5.44 0 0 0-1.5 3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 0 0 9 18.13V22" />
                            </svg>
                            Analyze Repository
                        </button>
                        <button
                            className="btn-secondary-landing"
                            onClick={() => setShowLearnMore(true)}
                        >
                            Learn More
                        </button>
                    </div>
                ) : (
                    <form onSubmit={handleSubmit} className="input-section animate-slideUp">
                        <div className="input-wrapper">
                            <svg className="input-icon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                <path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.87a3.37 3.37 0 0 0-.94-2.61c3.14-.35 6.44-1.54 6.44-7A5.44 5.44 0 0 0 20 4.77 5.07 5.07 0 0 0 19.91 1S18.73.65 16 2.48a13.38 13.38 0 0 0-7 0C6.27.65 5.09 1 5.09 1A5.07 5.07 0 0 0 5 4.77a5.44 5.44 0 0 0-1.5 3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 0 0 9 18.13V22" />
                            </svg>
                            <input
                                type="text"
                                placeholder="https://github.com/owner/repository"
                                value={repoUrl}
                                onChange={(e) => setRepoUrl(e.target.value)}
                                disabled={isLoading}
                                autoFocus
                            />
                        </div>
                        <div className="landing-buttons" style={{ marginTop: '12px' }}>
                            <button
                                type="submit"
                                className="btn-primary-landing"
                                disabled={!repoUrl.trim() || isLoading}
                            >
                                {isLoading ? (
                                    <>
                                        <span className="spinner"></span>
                                        Analyzing...
                                    </>
                                ) : (
                                    'Start Analysis'
                                )}
                            </button>
                            <button
                                type="button"
                                className="btn-secondary-landing"
                                onClick={() => setShowInput(false)}
                            >
                                Cancel
                            </button>
                        </div>
                    </form>
                )}

                {/* Features */}
                <div className="features animate-slideUp">
                    <div className="feature">
                        <div className="feature-icon">💬</div>
                        <div className="feature-text">
                            <h3>Ask Questions</h3>
                            <p>Natural language Q&A</p>
                        </div>
                    </div>
                    <div className="feature">
                        <div className="feature-icon">🔗</div>
                        <div className="feature-text">
                            <h3>Visualize</h3>
                            <p>Dependency graphs</p>
                        </div>
                    </div>
                    <div className="feature">
                        <div className="feature-icon">🔧</div>
                        <div className="feature-text">
                            <h3>Refactor</h3>
                            <p>Risk-scored plans</p>
                        </div>
                    </div>
                </div>
            </div>

            {showLearnMore && (
                <LearnMoreModal onClose={() => setShowLearnMore(false)} />
            )}
        </div>
    )
}

export default LandingPage
