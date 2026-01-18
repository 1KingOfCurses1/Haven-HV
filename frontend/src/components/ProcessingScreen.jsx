/**
 * Processing Screen Component
 * ===========================
 * 
 * Provides visual feedback during the repository ingestion pipeline.
 * Displays progress bars and status updates as the backend clones,
 * parses, and analyzes the codebase.
 * 
 * Pipeline Stages:
 * - Cloning: Fetching code from origin
 * - Parsing: AST extraction and entity discovery
 * - Analyzing: Dependency graph construction
 * - Embedding: Vectorizing code for semantic search
 * 
 * Author: Aryan Verma, Shan Truong, Jerry Wu
 * Last Edited: 2026-01-17
 */

import './ProcessingScreen.css'

function ProcessingScreen({ status, onBack }) {
    const steps = [
        { key: 'cloning', label: 'Cloning repository', threshold: 20 },
        { key: 'parsing', label: 'Parsing files', threshold: 50 },
        { key: 'analyzing', label: 'Building dependency graph', threshold: 80 },
        { key: 'embedding', label: 'Generating embeddings', threshold: 95 },
    ]

    const getStepStatus = (threshold) => {
        if (!status) return 'pending'
        if (status.status === 'error') return 'error'
        if (status.progress >= threshold) return 'complete'
        if (status.progress >= threshold - 20) return 'active'
        return 'pending'
    }

    return (
        <div className="processing">
            <div className="processing-content">
                {status?.status === 'error' ? (
                    <div className="processing-error animate-slideUp">
                        <div className="error-icon">❌</div>
                        <h2>Analysis Failed</h2>
                        <p>{status.message}</p>
                        <button className="btn-secondary" onClick={onBack}>
                            Try Again
                        </button>
                    </div>
                ) : (
                    <>
                        <div className="processing-header animate-slideUp">
                            <div className="processing-spinner">
                                <svg className="spinner-ring" viewBox="0 0 50 50">
                                    <circle cx="25" cy="25" r="20" fill="none" strokeWidth="4" />
                                </svg>
                            </div>
                            <h2>Analyzing Repository</h2>
                            <p className="processing-message">{status?.message || 'Preparing...'}</p>
                        </div>

                        <div className="progress-container animate-slideUp">
                            <div className="progress-bar">
                                <div
                                    className="progress-fill"
                                    style={{ width: `${status?.progress || 0}%` }}
                                />
                            </div>
                            <span className="progress-percent">{status?.progress || 0}%</span>
                        </div>

                        <div className="steps-list animate-slideUp">
                            {steps.map((step, index) => (
                                <div
                                    key={step.key}
                                    className={`step ${getStepStatus(step.threshold)}`}
                                >
                                    <div className="step-indicator">
                                        {getStepStatus(step.threshold) === 'complete' && (
                                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3">
                                                <path d="M5 12l5 5L20 7" />
                                            </svg>
                                        )}
                                        {getStepStatus(step.threshold) === 'active' && (
                                            <div className="step-spinner" />
                                        )}
                                    </div>
                                    <span className="step-label">{step.label}</span>
                                </div>
                            ))}
                        </div>

                        <button className="btn-ghost cancel-btn" onClick={onBack}>
                            Cancel
                        </button>
                    </>
                )}
            </div>
        </div>
    )
}

export default ProcessingScreen
