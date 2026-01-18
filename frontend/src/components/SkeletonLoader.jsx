/**
 * Skeleton Loader Component
 * =========================
 * 
 * Provides loading skeleton placeholders for a premium UX.
 * Shows animated placeholder content while data is loading.
 * 
 * Author: Aryan Verma, Shan Truong, Jerry Wu
 * Last Edited: 2026-01-17
 */

import './SkeletonLoader.css'

function SkeletonLoader({ type = 'text', lines = 3 }) {
    if (type === 'message') {
        return (
            <div className="skeleton-message">
                <div className="skeleton-avatar"></div>
                <div className="skeleton-content">
                    {Array(lines).fill(0).map((_, i) => (
                        <div
                            key={i}
                            className="skeleton-line"
                            style={{ width: `${Math.random() * 40 + 60}%` }}
                        ></div>
                    ))}
                </div>
            </div>
        )
    }

    if (type === 'card') {
        return (
            <div className="skeleton-card">
                <div className="skeleton-card-header">
                    <div className="skeleton-icon"></div>
                    <div className="skeleton-title"></div>
                </div>
                <div className="skeleton-card-body">
                    {Array(lines).fill(0).map((_, i) => (
                        <div key={i} className="skeleton-line"></div>
                    ))}
                </div>
            </div>
        )
    }

    // Default: text lines
    return (
        <div className="skeleton-container">
            {Array(lines).fill(0).map((_, i) => (
                <div
                    key={i}
                    className="skeleton-line"
                    style={{ width: i === lines - 1 ? '60%' : '100%' }}
                ></div>
            ))}
        </div>
    )
}

export default SkeletonLoader
