/**
 * Graph Modal Component
 * =====================
 * 
 * Visualization tool for repository dependencies. Uses Mermaid.js to
 * render structural diagrams of the codebase.
 * 
 * Features:
 * - Dynamic Mermaid diagram rendering
 * - Directional control (Top-Down, Left-Right)
 * - Automatic module grouping visualization
 * 
 * Author: Aryan Verma, Shan Truong, Jerry Wu
 * Last Edited: 2026-01-17
 */

import { useState, useEffect } from 'react'
import './GraphModal.css'
import api from '../config'

function GraphModal({ repoId, onClose }) {
    const [diagram, setDiagram] = useState(null)
    const [loading, setLoading] = useState(true)
    const [error, setError] = useState(null)
    const [direction, setDirection] = useState('TD')
    const [zoom, setZoom] = useState(1)
    const [isDragging, setIsDragging] = useState(false)
    const [dragPos, setDragPos] = useState({ x: 0, y: 0, left: 0, top: 0 })

    useEffect(() => {
        setZoom(1); // Reset magnification when switching views
        fetchDiagram()
    }, [repoId, direction])

    const fetchDiagram = async () => {
        setLoading(true);
        setError(null);

        try {
            const response = await fetch(api.diagram(repoId, direction));
            if (!response.ok) throw new Error('Failed to load diagram');

            const data = await response.json();
            setDiagram(data);

            // Re-render mermaid diagram
            if (window.mermaid) {
                window.mermaid.initialize({
                    startOnLoad: false,
                    theme: 'dark',
                    flowchart: { useMaxWidth: false, htmlLabels: true },
                    securityLevel: 'loose',
                });

                setTimeout(async () => {
                    const element = document.getElementById('mermaid-diagram-container');
                    if (element && data.mermaid) {
                        try {
                            element.innerHTML = `<pre class="mermaid">${data.mermaid}</pre>`;
                            await window.mermaid.run({
                                nodes: [element.querySelector('.mermaid')]
                            });
                        } catch (err) {
                            console.error("Mermaid render error:", err);
                        }
                    }
                }, 50);
            }
        } catch (err) {
            setError(err.message);
        } finally {
            setLoading(false);
        }
    };

    // Apply zoom to the SVG itself
    useEffect(() => {
        const svg = document.querySelector('.diagram-container .mermaid-scroll-viewer svg');
        if (svg) {
            svg.style.transform = `scale(${zoom})`;
            svg.style.transformOrigin = 'top center';
            svg.style.transition = 'transform 0.2s ease-out';
        }
    }, [zoom, diagram]);

    const handleCopy = () => {
        if (diagram?.mermaid) {
            navigator.clipboard.writeText(diagram.mermaid);
        }
    };

    const handleZoomIn = () => setZoom(prev => Math.min(prev + 0.2, 3));
    const handleZoomOut = () => setZoom(prev => Math.max(prev - 0.2, 0.4));
    const handleResetZoom = () => {
        setZoom(1);
        const container = document.getElementById('mermaid-diagram-container');
        if (container) {
            container.scrollTo({ top: 0, left: 0, behavior: 'smooth' });
        }
    };

    // Robust Panning Logic
    const handleMouseDown = (e) => {
        const container = e.currentTarget;
        setIsDragging(true);
        setDragPos({
            x: e.clientX,
            y: e.clientY,
            left: container.scrollLeft,
            top: container.scrollTop
        });
    };

    const handleMouseMove = (e) => {
        if (!isDragging) return;
        const container = e.currentTarget;

        const dx = e.clientX - dragPos.x;
        const dy = e.clientY - dragPos.y;

        container.scrollLeft = dragPos.left - dx;
        container.scrollTop = dragPos.top - dy;
    };

    const handleMouseUp = () => setIsDragging(false);

    return (
        <div className="modal-overlay" onClick={onClose}>
            <div className="modal" onClick={(e) => e.stopPropagation()}>
                <div className="modal-header">
                    <h2>Dependency Graph</h2>
                    <button className="modal-close" onClick={onClose}>
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M18 6L6 18M6 6l12 12" />
                        </svg>
                    </button>
                </div>

                <div className="modal-controls">
                    <div className="control-group">
                        <span>Direction</span>
                        <select value={direction} onChange={(e) => setDirection(e.target.value)}>
                            <option value="TD">Top → Down</option>
                            <option value="LR">Left → Right</option>
                            <option value="BT">Bottom → Top</option>
                            <option value="RL">Right → Left</option>
                        </select>
                    </div>

                    <div className="control-group zoom-group">
                        <span>Magnify</span>
                        <div className="zoom-actions">
                            <button className="zoom-btn" onClick={handleZoomOut} title="Zoom Out">-</button>
                            <span className="zoom-level">{Math.round(zoom * 100)}%</span>
                            <button className="zoom-btn" onClick={handleZoomIn} title="Zoom In">+</button>
                            <button className="btn-secondary btn-xs" onClick={handleResetZoom}>Reset</button>
                        </div>
                    </div>

                    <div style={{ flex: 1 }}></div>

                    <button className="btn-secondary" onClick={handleCopy}>
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                            <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                        </svg>
                        Copy Mermaid
                    </button>
                </div>

                <div className="modal-content">
                    {loading && (
                        <div className="loading-state">
                            <div className="spinner-ring">
                                <svg viewBox="0 0 50 50">
                                    <circle cx="25" cy="25" r="20" fill="none" strokeWidth="4" />
                                </svg>
                            </div>
                            <p>Loading graph...</p>
                        </div>
                    )}

                    {error && (
                        <div className="error-state">
                            <p>❌ {error}</p>
                            <button className="btn-secondary" onClick={fetchDiagram}>
                                Try Again
                            </button>
                        </div>
                    )}

                    {!loading && !error && (
                        <div className="diagram-container">
                            <div
                                id="mermaid-diagram-container"
                                className={`mermaid-scroll-viewer ${isDragging ? 'dragging' : ''}`}
                                onMouseDown={handleMouseDown}
                                onMouseMove={handleMouseMove}
                                onMouseUp={handleMouseUp}
                                onMouseLeave={handleMouseUp}
                            >
                                {/* Mermaid renders here */}
                            </div>
                            {diagram && (
                                <div className="diagram-stats">
                                    <span>{diagram.node_count} nodes</span>
                                    <span>•</span>
                                    <span>{diagram.edge_count} edges</span>
                                </div>
                            )}
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}

export default GraphModal;
