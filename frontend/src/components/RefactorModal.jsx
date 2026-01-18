/**
 * Refactor Planning Modal
 * =======================
 * 
 * Interactive tool for generating and reviewing code refactor plans.
 * Integrates with the backend reasoning engine to produce risk-scored
 * implementation options.
 * 
 * Capabilities:
 * - Natural language refactor request processing
 * - Risk assessment visualization (Blast Radius, Complexity)
 * - Automated branch and PR creation for selected plans
 * 
 * Author: Aryan Verma, Shan Truong, Jerry Wu
 * Last Edited: 2026-01-17
 */

import { useState } from 'react'
import './RefactorModal.css'
import AudioPlayer from './AudioPlayer'
import api from '../config'

function RefactorModal({ repoId, onClose }) {
    const [request, setRequest] = useState('')
    const [loading, setLoading] = useState(false)
    const [plan, setPlan] = useState(null)
    const [error, setError] = useState(null)
    const [creatingPR, setCreatingPR] = useState(null) // option id being created
    const [prResult, setPRResult] = useState(null) // { optionId, success, pr_url, error }
    const [applyingCode, setApplyingCode] = useState(null) // option id being applied
    const [applyResult, setApplyResult] = useState(null) // { optionId, success, filesChanged, error }
    const [activeAudioOption, setActiveAudioOption] = useState(null) // ID of option currently showing audio player

    const handleSubmit = async (e) => {
        e.preventDefault()
        if (!request.trim()) return

        setLoading(true)
        setError(null)

        try {
            const response = await fetch(api.refactor(repoId), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                credentials: 'include',
                body: JSON.stringify({ request: request.trim() })
            })

            if (!response.ok) throw new Error('Failed to generate refactor plan')

            const data = await response.json()
            setPlan(data)
        } catch (err) {
            setError(err.message)
        } finally {
            setLoading(false)
        }
    }

    const handleCreatePR = async (optionId) => {
        setCreatingPR(optionId)
        setPRResult(null)

        try {
            const response = await fetch(api.createPR(repoId, plan.id), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                credentials: 'include',
                body: JSON.stringify({ option_id: optionId })
            })

            const data = await response.json()

            if (data.success) {
                setPRResult({
                    optionId,
                    success: true,
                    pr_url: data.pr_url,
                    pr_number: data.pr_number
                })
            } else {
                setPRResult({
                    optionId,
                    success: false,
                    error: data.error || 'Failed to create PR'
                })
            }
        } catch (err) {
            setPRResult({
                optionId,
                success: false,
                error: err.message
            })
        } finally {
            setCreatingPR(null)
        }
    }

    const handleApplyCode = async (optionId) => {
        setApplyingCode(optionId)
        setApplyResult(null)

        try {
            const response = await fetch(api.applyRefactor(repoId, plan.id), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                credentials: 'include',
                body: JSON.stringify({ option_id: optionId })
            })

            const data = await response.json()

            setApplyResult({
                optionId,
                success: data.success,
                filesChanged: data.files_changed,
                filesFailed: data.files_failed,
                changes: data.changes,
                error: data.error
            })
        } catch (err) {
            setApplyResult({
                optionId,
                success: false,
                error: err.message
            })
        } finally {
            setApplyingCode(null)
        }
    }

    const getRiskColor = (score) => {
        if (score <= 3) return 'var(--success)'
        if (score <= 6) return 'var(--warning)'
        return 'var(--error)'
    }

    const getRiskLabel = (score) => {
        if (score <= 3) return 'Low'
        if (score <= 6) return 'Medium'
        return 'High'
    }

    return (
        <div className="modal-overlay" onClick={onClose}>
            <div className="modal refactor-modal" onClick={(e) => e.stopPropagation()}>
                <div className="modal-header">
                    <h2>Refactor Planner</h2>
                    <button className="modal-close" onClick={onClose}>
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M18 6L6 18M6 6l12 12" />
                        </svg>
                    </button>
                </div>

                <div className="modal-content">
                    {!plan ? (
                        <>
                            <form onSubmit={handleSubmit} className="refactor-form">
                                <textarea
                                    placeholder="Describe the refactoring you want to do...&#10;&#10;Examples:&#10;• Extract authentication logic into a separate module&#10;• Split UserService into smaller services&#10;• Move database queries to a repository layer"
                                    value={request}
                                    onChange={(e) => setRequest(e.target.value)}
                                    rows={5}
                                    disabled={loading}
                                />
                                <button
                                    type="submit"
                                    className="btn-primary"
                                    disabled={!request.trim() || loading}
                                >
                                    {loading ? (
                                        <>
                                            <span className="spinner"></span>
                                            Generating Plan...
                                        </>
                                    ) : (
                                        'Generate Refactor Plan'
                                    )}
                                </button>
                            </form>

                            {error && (
                                <div className="refactor-error">
                                    <p>❌ {error}</p>
                                </div>
                            )}
                        </>
                    ) : (
                        <div className="refactor-results">
                            <div className="results-header">
                                <h3>Refactor Options</h3>
                                <button
                                    className="btn-ghost"
                                    onClick={() => { setPlan(null); setRequest(''); setPRResult(null); }}
                                >
                                    ← New Request
                                </button>
                            </div>

                            <div className="options-list">
                                {plan.options?.map((option, idx) => (
                                    <div key={option.id || idx} className="option-card">
                                        <div className="option-header">
                                            <h4>{option.title}</h4>
                                            <div
                                                className="risk-badge"
                                                style={{ '--risk-color': getRiskColor(option.risk_score?.overall || 5) }}
                                            >
                                                <span className="risk-bar">
                                                    <span style={{ width: `${(option.risk_score?.overall || 5) * 10}%` }}></span>
                                                </span>
                                                <span className="risk-label">
                                                    {option.risk_score?.overall || 5}/10 ({getRiskLabel(option.risk_score?.overall || 5)})
                                                </span>
                                            </div>
                                        </div>

                                        <p className="option-description">{option.description}</p>

                                        <div className="option-actions-top">
                                            {activeAudioOption === option.id ? (
                                                <div className="audio-wrapper-refactor">
                                                    <AudioPlayer
                                                        text={option.description}
                                                        title="Refactor Briefing"
                                                        autoPlay={true}
                                                    />
                                                    <button
                                                        className="btn-close-audio"
                                                        onClick={() => setActiveAudioOption(null)}
                                                    >
                                                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                                            <path d="M18 6L6 18M6 6l12 12" />
                                                        </svg>
                                                    </button>
                                                </div>
                                            ) : (
                                                <button
                                                    className="btn-voice-refactor"
                                                    onClick={() => setActiveAudioOption(option.id)}
                                                >
                                                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                                        <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z" />
                                                        <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
                                                        <line x1="12" y1="19" x2="12" y2="23" />
                                                        <line x1="8" y1="23" x2="16" y2="23" />
                                                    </svg>
                                                    Listen to Briefing
                                                </button>
                                            )}
                                        </div>

                                        <div className="option-stats">
                                            <span>
                                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                                    <path d="M13 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z" />
                                                    <polyline points="13 2 13 9 20 9" />
                                                </svg>
                                                {option.affected_files?.length || 0} files affected
                                            </span>
                                            <span>
                                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                                    <circle cx="12" cy="12" r="10" />
                                                    <polyline points="12 6 12 12 16 14" />
                                                </svg>
                                                {option.pr_plan?.length || 0} PRs
                                            </span>
                                            <span>
                                                Confidence: {Math.round((option.confidence || 0) * 100)}%
                                            </span>
                                        </div>

                                        {option.pr_plan && option.pr_plan.length > 0 && (
                                            <div className="pr-plan">
                                                <h5>PR Breakdown</h5>
                                                <div className="pr-list">
                                                    {option.pr_plan.map((pr, prIdx) => (
                                                        <div key={prIdx} className="pr-item">
                                                            <span className="pr-order">{pr.order}</span>
                                                            <div className="pr-info">
                                                                <span className="pr-title">{pr.title}</span>
                                                                <span className="pr-type">{pr.type}</span>
                                                            </div>
                                                        </div>
                                                    ))}
                                                </div>
                                            </div>
                                        )}

                                        {(option.assumptions?.length > 0 || option.unknowns?.length > 0) && (
                                            <div className="option-notes">
                                                {option.assumptions?.length > 0 && (
                                                    <div className="notes-section">
                                                        <h5>Assumptions</h5>
                                                        <ul>
                                                            {option.assumptions.map((a, i) => <li key={i}>{a}</li>)}
                                                        </ul>
                                                    </div>
                                                )}
                                                {option.unknowns?.length > 0 && (
                                                    <div className="notes-section">
                                                        <h5>Unknowns</h5>
                                                        <ul>
                                                            {option.unknowns.map((u, i) => <li key={i}>{u}</li>)}
                                                        </ul>
                                                    </div>
                                                )}
                                            </div>
                                        )}

                                        {/* Create PR Button */}
                                        <div className="option-actions">
                                            {prResult && prResult.optionId === option.id ? (
                                                prResult.success ? (
                                                    <a
                                                        href={prResult.pr_url}
                                                        target="_blank"
                                                        rel="noopener noreferrer"
                                                        className="btn-success"
                                                    >
                                                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                                            <polyline points="20 6 9 17 4 12" />
                                                        </svg>
                                                        View PR #{prResult.pr_number}
                                                    </a>
                                                ) : (
                                                    <div className="pr-error">
                                                        <span>❌ {prResult.error}</span>
                                                        <button
                                                            className="btn-secondary"
                                                            onClick={() => handleCreatePR(option.id)}
                                                        >
                                                            Retry
                                                        </button>
                                                    </div>
                                                )
                                            ) : (
                                                <button
                                                    className="btn-primary create-pr-btn"
                                                    onClick={() => handleCreatePR(option.id)}
                                                    disabled={creatingPR === option.id}
                                                >
                                                    {creatingPR === option.id ? (
                                                        <>
                                                            <span className="spinner"></span>
                                                            Creating PR...
                                                        </>
                                                    ) : (
                                                        <>
                                                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                                                <circle cx="18" cy="18" r="3" />
                                                                <circle cx="6" cy="6" r="3" />
                                                                <path d="M13 6h3a2 2 0 0 1 2 2v7" />
                                                                <line x1="6" y1="9" x2="6" y2="21" />
                                                            </svg>
                                                            Create PR
                                                        </>
                                                    )}
                                                </button>
                                            )}

                                            {/* Generate Code Button - show after PR created */}
                                            {prResult && prResult.optionId === option.id && prResult.success && (
                                                <>
                                                    {applyResult && applyResult.optionId === option.id ? (
                                                        applyResult.success ? (
                                                            <span className="apply-success">
                                                                ✅ {applyResult.filesChanged} files updated
                                                            </span>
                                                        ) : (
                                                            <span className="apply-error">
                                                                ❌ {applyResult.error || `${applyResult.filesFailed} files failed`}
                                                            </span>
                                                        )
                                                    ) : (
                                                        <button
                                                            className="btn-secondary generate-code-btn"
                                                            onClick={() => handleApplyCode(option.id)}
                                                            disabled={applyingCode === option.id}
                                                        >
                                                            {applyingCode === option.id ? (
                                                                <>
                                                                    <span className="spinner"></span>
                                                                    Generating Code...
                                                                </>
                                                            ) : (
                                                                <>
                                                                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                                                        <polyline points="16 18 22 12 16 6" />
                                                                        <polyline points="8 6 2 12 8 18" />
                                                                    </svg>
                                                                    Generate Code
                                                                </>
                                                            )}
                                                        </button>
                                                    )}
                                                </>
                                            )}
                                        </div>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}
                </div>
            </div>
        </div>
    )
}

export default RefactorModal
