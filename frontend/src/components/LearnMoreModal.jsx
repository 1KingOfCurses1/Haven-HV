/**
 * Learn More Modal Component
 * ==========================
 * 
 * Provides an overview of the application's core features and value proposition.
 * 
 * Author: Aryan Verma, Shan Truong, Jerry Wu
 * Last Edited: 2026-01-18
 */

import './LearnMoreModal.css'

function LearnMoreModal({ onClose }) {
    return (
        <div className="modal-overlay animate-fadeIn" onClick={onClose}>
            <div className="modal learn-more-modal animate-slideUp" onClick={(e) => e.stopPropagation()}>
                <div className="modal-header">
                    <h2>About Haven</h2>
                    <button className="modal-close" onClick={onClose} aria-label="Close">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M18 6L6 18M6 6l12 12" />
                        </svg>
                    </button>
                </div>

                <div className="modal-content">
                    <section className="learn-section">
                        <h3>Your AI Staff Engineer</h3>
                        <p>
                            Haven is an advanced repository analysis tool that acts as an AI staff engineer,
                            helping you navigate, understand, and refine complex codebases with ease.
                        </p>
                    </section>

                    <div className="features-grid">
                        <div className="learn-feature">
                            <div className="feature-icon">🔍</div>
                            <div className="feature-info">
                                <h4>Deep Analysis</h4>
                                <p>We scan and index your repository to understand its structure and logic.</p>
                            </div>
                        </div>
                        <div className="learn-feature">
                            <div className="feature-icon">💬</div>
                            <div className="feature-info">
                                <h4>Contextual Q&A</h4>
                                <p>Ask specific questions about logic, auth flows, or architectural patterns.</p>
                            </div>
                        </div>
                        <div className="learn-feature">
                            <div className="feature-icon">📊</div>
                            <div className="feature-info">
                                <h4>Visual Insights</h4>
                                <p>Generate interactive dependency graphs to see how components connect.</p>
                            </div>
                        </div>
                        <div className="learn-feature">
                            <div className="feature-icon">🛠️</div>
                            <div className="feature-info">
                                <h4>Smart Refactoring</h4>
                                <p>Get AI-powered refactor plans with risk assessments and step-by-step guides.</p>
                            </div>
                        </div>
                    </div>

                    <div className="modal-footer">
                        <button className="btn-primary-landing" style={{ width: '100%', justifyContent: 'center' }} onClick={onClose}>
                            Let's Get Started
                        </button>
                    </div>
                </div>
            </div>
        </div>
    )
}

export default LearnMoreModal
