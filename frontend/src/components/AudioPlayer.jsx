/**
 * Audio Player Component
 * ======================
 * 
 * Custom audio player for voice briefings with a sleek, minimal design.
 * Integrates with the ElevenLabs voice API endpoint.
 * 
 * Features:
 * - Play/pause controls
 * - Progress bar
 * - Loading state
 * - Error handling
 * 
 * Author: Aryan Verma, Shan Truong, Jerry Wu
 * Last Edited: 2026-01-17
 */

import { useState, useRef, useEffect } from 'react'
import './AudioPlayer.css'
import api from '../config'

function AudioPlayer({ text, title = 'Briefing', autoPlay = false }) {
    const audioRef = useRef(null)
    const [isLoading, setIsLoading] = useState(false)
    const [isPlaying, setIsPlaying] = useState(false)
    const [progress, setProgress] = useState(0)
    const [duration, setDuration] = useState(0)
    const [error, setError] = useState(null)
    const [audioUrl, setAudioUrl] = useState(null)

    // Generate audio on first play
    const generateAudio = async () => {
        if (audioUrl || isLoading) return

        setIsLoading(true)
        setError(null)

        try {
            const response = await fetch(api.voiceBriefing, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ text })
            })

            if (!response.ok) {
                let errorMessage = 'Failed to generate audio';
                try {
                    const errorData = await response.json();
                    errorMessage = errorData.error || errorData.detail || errorMessage;
                } catch (e) {
                    // If response is not JSON, use status text
                    errorMessage = `${response.status} ${response.statusText}`;
                }
                throw new Error(errorMessage);
            }

            const blob = await response.blob()
            const url = URL.createObjectURL(blob)
            setAudioUrl(url)

            // Auto-play once loaded
            if (autoPlay && audioRef.current) {
                audioRef.current.play()
                setIsPlaying(true)
            }
        } catch (err) {
            setError(err.message)
        } finally {
            setIsLoading(false)
        }
    }

    const togglePlay = async () => {
        if (!audioUrl) {
            await generateAudio()
            return
        }

        if (audioRef.current) {
            if (isPlaying) {
                audioRef.current.pause()
            } else {
                audioRef.current.play()
            }
            setIsPlaying(!isPlaying)
        }
    }

    const handleTimeUpdate = () => {
        const audio = audioRef.current
        if (audio && audio.duration) {
            setProgress((audio.currentTime / audio.duration) * 100)
        }
    }

    const handleLoadedMetadata = () => {
        if (audioRef.current) {
            setDuration(audioRef.current.duration)
        }
    }

    const handleSeek = (e) => {
        const rect = e.currentTarget.getBoundingClientRect()
        const percent = (e.clientX - rect.left) / rect.width
        if (audioRef.current && audioRef.current.duration) {
            audioRef.current.currentTime = percent * audioRef.current.duration
        }
    }

    const formatTime = (seconds) => {
        if (!seconds || isNaN(seconds)) return '0:00'
        const mins = Math.floor(seconds / 60)
        const secs = Math.floor(seconds % 60)
        return `${mins}:${secs.toString().padStart(2, '0')}`
    }

    // Cleanup URL on unmount
    useEffect(() => {
        return () => {
            if (audioUrl) {
                URL.revokeObjectURL(audioUrl)
            }
        }
    }, [audioUrl])

    if (error) {
        return (
            <div className="audio-player audio-player-error">
                <span className="audio-icon">🔇</span>
                <div className="audio-info">
                    <span className="audio-title">{title}</span>
                    <span className="audio-error">{error}</span>
                </div>
            </div>
        )
    }

    return (
        <div className="audio-player">
            {audioUrl && (
                <audio
                    ref={audioRef}
                    src={audioUrl}
                    onTimeUpdate={handleTimeUpdate}
                    onLoadedMetadata={handleLoadedMetadata}
                    onEnded={() => setIsPlaying(false)}
                    onPlay={() => setIsPlaying(true)}
                    onPause={() => setIsPlaying(false)}
                />
            )}

            <button
                className={`play-button ${isLoading ? 'loading' : ''}`}
                onClick={togglePlay}
                disabled={isLoading}
                aria-label={isPlaying ? 'Pause' : 'Play'}
            >
                {isLoading ? (
                    <span className="spinner">⏳</span>
                ) : isPlaying ? (
                    <span>⏸️</span>
                ) : (
                    <span>▶️</span>
                )}
            </button>

            <div className="audio-info">
                <div className="audio-header">
                    <span className="audio-title">{title}</span>
                    {duration > 0 && (
                        <span className="audio-duration">
                            {formatTime(audioRef.current?.currentTime || 0)} / {formatTime(duration)}
                        </span>
                    )}
                </div>
                <div className="progress-bar" onClick={handleSeek}>
                    <div
                        className="progress-fill"
                        style={{ width: `${progress}%` }}
                    ></div>
                </div>
            </div>
        </div>
    )
}

export default AudioPlayer
