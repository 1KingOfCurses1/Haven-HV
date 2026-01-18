/**
 * Test Dashboard Component
 * ========================
 * 
 * Quality assurance interface for the repo tool. Automated test
 * discovery and execution monitoring.
 * 
 * Features:
 * - Automatic testing framework detection (Pytest, Vitest, Go Test)
 * - Real-time test suite execution feedback
 * - Failure log capture and display
 * 
 * Author: Aryan Verma, Shan Truong, Jerry Wu
 * Last Edited: 2026-01-17
 */

import { useState, useEffect } from 'react'
import './TestDashboard.css'
import api from '../config'

function TestDashboard({ repoId, onClose }) {
    const [loading, setLoading] = useState(false)
    const [detecting, setDetecting] = useState(true)
    const [framework, setFramework] = useState(null)
    const [result, setResult] = useState(null)
    const [error, setError] = useState(null)

    useEffect(() => {
        detectFramework()
    }, [repoId])

    const detectFramework = async () => {
        setDetecting(true)
        try {
            const response = await fetch(api.detectTests(repoId), {
                credentials: 'include'
            })
            const data = await response.json()
            setFramework(data)
        } catch (err) {
            setError('Failed to detect test framework')
        } finally {
            setDetecting(false)
        }
    }

    const runTests = async () => {
        setLoading(true)
        setResult(null)
        setError(null)

        try {
            const response = await fetch(api.runTests(repoId), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                credentials: 'include',
                body: JSON.stringify({ timeout_seconds: 300 })
            })
            const data = await response.json()
            setResult(data)
        } catch (err) {
            setError(err.message)
        } finally {
            setLoading(false)
        }
    }

    return (
        <div className="modal-overlay" onClick={onClose}>
            <div className="modal test-dashboard" onClick={(e) => e.stopPropagation()}>
                <div className="modal-header">
                    <h2>Test Runner</h2>
                    <button className="modal-close" onClick={onClose}>
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M18 6L6 18M6 6l12 12" />
                        </svg>
                    </button>
                </div>

                <div className="modal-content">
                    {detecting ? (
                        <div className="test-detecting">
                            <span className="spinner"></span>
                            <p>Detecting test framework...</p>
                        </div>
                    ) : !framework?.detected ? (
                        <div className="test-not-found">
                            <div className="icon">🔍</div>
                            <h3>No Tests Detected</h3>
                            <p>Could not find a known test framework in this repository.</p>
                            <p className="hint">Supported: pytest, npm test, vitest, jest, go test, cargo test</p>
                        </div>
                    ) : (
                        <>
                            <div className="test-info">
                                <div className="framework-badge">
                                    <span className="label">Framework:</span>
                                    <span className="value">{framework.framework}</span>
                                </div>
                                <div className="command-preview">
                                    <span className="label">Command:</span>
                                    <code>{framework.command.join(' ')}</code>
                                </div>
                            </div>

                            <button
                                className="btn-primary run-tests-btn"
                                onClick={runTests}
                                disabled={loading}
                            >
                                {loading ? (
                                    <>
                                        <span className="spinner"></span>
                                        Running Tests...
                                    </>
                                ) : (
                                    <>
                                        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                            <polygon points="5 3 19 12 5 21 5 3" />
                                        </svg>
                                        Run Tests
                                    </>
                                )}
                            </button>

                            {error && (
                                <div className="test-error">
                                    <p>❌ {error}</p>
                                </div>
                            )}

                            {result && (
                                <div className={`test-result ${result.success ? 'success' : 'failure'}`}>
                                    <div className="result-header">
                                        <span className="result-icon">
                                            {result.success ? '✅' : '❌'}
                                        </span>
                                        <span className="result-status">
                                            {result.success ? 'Tests Passed' : 'Tests Failed'}
                                        </span>
                                        <span className="result-duration">
                                            {(result.duration_ms / 1000).toFixed(2)}s
                                        </span>
                                    </div>

                                    <div className="result-stats">
                                        <div className="stat passed">
                                            <span className="count">{result.tests_passed}</span>
                                            <span className="label">Passed</span>
                                        </div>
                                        <div className="stat failed">
                                            <span className="count">{result.tests_failed}</span>
                                            <span className="label">Failed</span>
                                        </div>
                                        <div className="stat skipped">
                                            <span className="count">{result.tests_skipped}</span>
                                            <span className="label">Skipped</span>
                                        </div>
                                    </div>

                                    <div className="result-output">
                                        <h4>Output</h4>
                                        <pre>{result.stdout || result.stderr || 'No output'}</pre>
                                    </div>
                                </div>
                            )}
                        </>
                    )}
                </div>
            </div>
        </div>
    )
}

export default TestDashboard
