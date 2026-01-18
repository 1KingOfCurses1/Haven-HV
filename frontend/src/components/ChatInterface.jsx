/**
 * Chat Interface Component
 * ========================
 * 
 * The main interaction hub for the AI Staff Engineer. Handles message streaming,
 * context rendering, and integration with specialized tools (Graph, Refactor, Tests).
 * 
 * Features:
 * - Real-time AI chat with repository context
 * - Citation rendering for source code references
 * - Tool integration for visualization and planning
 * 
 * Author: Aryan Verma, Shan Truong, Jerry Wu
 * Last Edited: 2026-01-17
 */

import { useState, useRef, useEffect } from 'react'
import './ChatInterface.css'
import GraphModal from './GraphModal'
import RefactorModal from './RefactorModal'
import TestDashboard from './TestDashboard'
import AudioPlayer from './AudioPlayer'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import api from '../config'

function ChatInterface({ repo, conversation, onConversationCreated, onBack }) {
    const [messages, setMessages] = useState([])
    const [input, setInput] = useState('')
    const [isLoading, setIsLoading] = useState(false)
    const [showGraphModal, setShowGraphModal] = useState(false)
    const [showRefactorModal, setShowRefactorModal] = useState(false)
    const [showTestDashboard, setShowTestDashboard] = useState(false)
    const [currentConversationId, setCurrentConversationId] = useState(null)
    const [activeAudioMessage, setActiveAudioMessage] = useState(null) // ID of message currently showing audio player

    const messagesEndRef = useRef(null)
    const inputRef = useRef(null)

    // Load conversation messages when conversation changes
    useEffect(() => {
        if (conversation?.id) {
            loadConversation(conversation.id)
            setCurrentConversationId(conversation.id)
        } else {
            // New chat - show welcome message
            setMessages([{
                id: '1',
                role: 'assistant',
                content: `👋 Welcome! I've analyzed **${repo.name}**. This repository has ${repo.file_count} files and ${repo.line_count?.toLocaleString() || 'many'} lines of code.\n\nAsk me anything about the codebase!`,
                timestamp: new Date()
            }])
            setCurrentConversationId(null)
        }
    }, [conversation?.id, repo])

    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
    }, [messages])

    useEffect(() => {
        inputRef.current?.focus()
    }, [])

    const loadConversation = async (convId) => {
        try {
            const response = await fetch(api.conversation(convId), {
                credentials: 'include'
            })
            if (response.ok) {
                const data = await response.json()
                // Convert API messages to our format
                const loadedMessages = data.messages.map(m => ({
                    id: m.id,
                    role: m.role,
                    content: m.content,
                    citations: m.metadata?.citations || [],
                    confidence: m.metadata?.confidence || 0,
                    timestamp: new Date(m.created_at)
                }))

                // Add welcome message at start if not present
                if (loadedMessages.length === 0 || loadedMessages[0].role !== 'assistant') {
                    loadedMessages.unshift({
                        id: 'welcome',
                        role: 'assistant',
                        content: `👋 Welcome! I've analyzed **${repo.name}**. This repository has ${repo.file_count} files and ${repo.line_count?.toLocaleString() || 'many'} lines of code.\n\nAsk me anything about the codebase!`,
                        timestamp: new Date(data.created_at)
                    })
                }

                setMessages(loadedMessages)
            }
        } catch (error) {
            console.error('Failed to load conversation:', error)
        }
    }

    const handleSubmit = async (e) => {
        e.preventDefault()
        if (!input.trim() || isLoading) return

        const userMessageContent = input.trim()
        setInput('')
        setIsLoading(true)

        // Optimistically add user message to UI
        const userMessage = {
            id: Date.now().toString(),
            role: 'user',
            content: userMessageContent,
            timestamp: new Date()
        }
        setMessages(prev => [...prev, userMessage])

        try {
            let convId = currentConversationId

            // If no conversation exists, create one with the first message
            if (!convId) {
                const createResponse = await fetch(api.conversations(repo.id), {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    credentials: 'include',
                    body: JSON.stringify({ message: userMessageContent })
                })

                if (createResponse.ok) {
                    const createData = await createResponse.json()
                    convId = createData.id
                    setCurrentConversationId(convId)

                    // Notify parent that a conversation was created
                    if (onConversationCreated) {
                        onConversationCreated({
                            id: convId,
                            repo_id: repo.id,
                            title: createData.title,
                            created_at: createData.created_at
                        })
                    }
                }
            } else {
                // Add user message to existing conversation
                await fetch(api.conversationMessages(convId), {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    credentials: 'include',
                    body: JSON.stringify({
                        role: 'user',
                        content: userMessageContent
                    })
                })
            }

            // Get AI response via the Q&A endpoint
            const qaResponse = await fetch(api.questions(repo.id), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                credentials: 'include',
                body: JSON.stringify({ question: userMessageContent })
            })

            const qaData = await qaResponse.json()
            const assistantContent = qaData.text || qaData.answer || 'I could not find an answer to that question.'

            // Save assistant message to conversation
            if (convId) {
                await fetch(api.conversationMessages(convId), {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    credentials: 'include',
                    body: JSON.stringify({
                        role: 'assistant',
                        content: assistantContent,
                        metadata: {
                            citations: qaData.citations || [],
                            confidence: qaData.confidence || 0
                        }
                    })
                })
            }

            // Add assistant message to UI
            const assistantMessage = {
                id: (Date.now() + 1).toString(),
                role: 'assistant',
                content: assistantContent,
                citations: qaData.citations || [],
                confidence: qaData.confidence || 0,
                timestamp: new Date()
            }

            setMessages(prev => [...prev, assistantMessage])
        } catch (error) {
            console.error('Error:', error)
            const errorMessage = {
                id: (Date.now() + 1).toString(),
                role: 'assistant',
                content: '❌ Sorry, there was an error processing your question. Please try again.',
                timestamp: new Date()
            }
            setMessages(prev => [...prev, errorMessage])
        } finally {
            setIsLoading(false)
            inputRef.current?.focus()
        }
    }

    return (
        <div className="chat">
            {/* Header */}
            <header className="chat-header">
                <div className="header-left">
                    <button className="btn-ghost back-btn" onClick={onBack}>
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M19 12H5M12 19l-7-7 7-7" />
                        </svg>
                    </button>
                    <div className="repo-info">
                        <h1>Haven</h1>
                        <div className="repo-badge">
                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                <path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.87a3.37 3.37 0 0 0-.94-2.61c3.14-.35 6.44-1.54 6.44-7A5.44 5.44 0 0 0 20 4.77 5.07 5.07 0 0 0 19.91 1S18.73.65 16 2.48a13.38 13.38 0 0 0-7 0C6.27.65 5.09 1 5.09 1A5.07 5.07 0 0 0 5 4.77a5.44 5.44 0 0 0-1.5 3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 0 0 9 18.13V22" />
                            </svg>
                            <span>{repo.name}</span>
                        </div>
                    </div>
                </div>
                <div className="header-actions">
                    <button className="btn-secondary" onClick={() => setShowGraphModal(true)}>
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <circle cx="6" cy="6" r="3" />
                            <circle cx="18" cy="18" r="3" />
                            <circle cx="6" cy="18" r="3" />
                            <path d="M8 6h8M6 9v6" />
                            <path d="M15 18h-6" />
                        </svg>
                        Graph
                    </button>
                    <button className="btn-secondary" onClick={() => setShowRefactorModal(true)}>
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z" />
                        </svg>
                        Refactor
                    </button>
                    <button className="btn-secondary" onClick={() => setShowTestDashboard(true)}>
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <polygon points="5 3 19 12 5 21 5 3" />
                        </svg>
                        Tests
                    </button>
                </div>
            </header>

            {/* Messages */}
            <div className="chat-messages">
                <div className="messages-container">
                    {messages.map((message) => (
                        <div key={message.id} className={`message ${message.role}`}>
                            <div className="message-avatar">
                                {message.role === 'user' ? '👤' : '🤖'}
                            </div>
                            <div className="message-content">
                                <div className="message-text">
                                    {message.role === 'assistant' ? (
                                        <ReactMarkdown remarkPlugins={[remarkGfm]}>
                                            {message.content.replace(/\[.*?:.*?\]/g, '')}
                                        </ReactMarkdown>
                                    ) : (
                                        <div dangerouslySetInnerHTML={{
                                            __html: message.content
                                                .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
                                                .replace(/\n/g, '<br/>')
                                        }} />
                                    )}
                                </div>

                                {message.confidence > 0 && (
                                    <div className="message-confidence">
                                        Confidence: {Math.round(message.confidence * 100)}%
                                    </div>
                                )}

                                {message.role === 'assistant' && (
                                    <div className="voice-action-container">
                                        {activeAudioMessage === message.id ? (
                                            <div className="audio-mini-player">
                                                <AudioPlayer
                                                    text={message.content}
                                                    title="Staff Briefing"
                                                    autoPlay={true}
                                                />
                                                <button
                                                    className="btn-close-voice"
                                                    onClick={() => setActiveAudioMessage(null)}
                                                    title="Close Audio"
                                                >
                                                    ✕
                                                </button>
                                            </div>
                                        ) : (
                                            <button
                                                className="voice-briefing-btn"
                                                onClick={() => setActiveAudioMessage(message.id)}
                                            >
                                                <span>🎙️</span>
                                                Listen to Briefing
                                            </button>
                                        )}
                                    </div>
                                )}
                            </div>
                        </div>
                    ))}

                    {isLoading && (
                        <div className="message assistant">
                            <div className="message-avatar">🤖</div>
                            <div className="message-content">
                                <div className="typing-indicator">
                                    <span></span>
                                    <span></span>
                                    <span></span>
                                </div>
                            </div>
                        </div>
                    )}

                    <div ref={messagesEndRef} />
                </div>
            </div>

            {/* Input */}
            <div className="chat-input-container">
                <form onSubmit={handleSubmit} className="chat-form">
                    <input
                        ref={inputRef}
                        type="text"
                        placeholder="Ask a question about the code..."
                        value={input}
                        onChange={(e) => setInput(e.target.value)}
                        disabled={isLoading}
                    />
                    <button
                        type="submit"
                        className="send-btn"
                        disabled={!input.trim() || isLoading}
                    >
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z" />
                        </svg>
                    </button>
                </form>
            </div>

            {/* Modals */}
            {showGraphModal && (
                <GraphModal
                    repoId={repo.id}
                    onClose={() => setShowGraphModal(false)}
                />
            )}

            {showRefactorModal && (
                <RefactorModal
                    repoId={repo.id}
                    onClose={() => setShowRefactorModal(false)}
                />
            )}

            {showTestDashboard && (
                <TestDashboard
                    repoId={repo.id}
                    onClose={() => setShowTestDashboard(false)}
                />
            )}
        </div>
    )
}

export default ChatInterface
