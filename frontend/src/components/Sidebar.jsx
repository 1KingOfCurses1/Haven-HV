/**
 * Sidebar Component
 * =================
 * 
 * Global navigation and session management component. Allows users to
 * switch between repositories and manage their chat histories.
 * 
 * Functions:
 * - Repository switching
 * - Conversation management (list, select, delete)
 * - User profile / Logout controls
 * - Layout toggling (expand/collapse)
 * 
 * Author: Aryan Verma, Shan Truong, Jerry Wu
 * Last Edited: 2026-01-18
 */

import { useState, useEffect } from 'react'
import './Sidebar.css'
import api from '../config'
import { apiFetch } from '../apiClient'

function Sidebar({
    user,
    repos,
    currentRepo,
    currentConversation,
    onSelectRepo,
    onSelectConversation,
    onNewChat,
    onNewAnalysis,
    onLogout,
    isOpen,
    onToggle,
    refreshTrigger  // Increment this to refresh conversations
}) {
    const [expandedRepos, setExpandedRepos] = useState({})
    const [conversations, setConversations] = useState({})  // { repoId: [conversations] }
    const [loadingConvs, setLoadingConvs] = useState({})

    // Expand current repo by default
    useEffect(() => {
        if (currentRepo) {
            setExpandedRepos(prev => ({ ...prev, [currentRepo.id]: true }))
        }
    }, [currentRepo])

    // Fetch conversations when a repo is expanded
    useEffect(() => {
        Object.keys(expandedRepos).forEach(repoId => {
            if (expandedRepos[repoId] && !conversations[repoId] && !loadingConvs[repoId]) {
                fetchConversations(repoId)
            }
        })
    }, [expandedRepos])

    // Refresh conversations when trigger changes
    useEffect(() => {
        if (currentRepo && refreshTrigger > 0) {
            fetchConversations(currentRepo.id)
        }
    }, [refreshTrigger])

    const fetchConversations = async (repoId) => {
        setLoadingConvs(prev => ({ ...prev, [repoId]: true }))
        try {
            const response = await apiFetch(api.conversations(repoId))
            if (response.ok) {
                const data = await response.json()
                setConversations(prev => ({
                    ...prev,
                    [repoId]: data.conversations || []
                }))
            }
        } catch (error) {
            console.error('Failed to fetch conversations:', error)
        } finally {
            setLoadingConvs(prev => ({ ...prev, [repoId]: false }))
        }
    }

    const toggleRepoExpand = (repoId) => {
        setExpandedRepos(prev => ({
            ...prev,
            [repoId]: !prev[repoId]
        }))
    }

    const handleSelectRepo = (repo) => {
        onSelectRepo(repo)
        onNewChat()  // Start a new chat when selecting a repo
    }

    const handleDeleteConversation = async (e, convId, repoId) => {
        e.stopPropagation()
        if (!window.confirm('Are you sure you want to delete this conversation?')) return

        try {
            const response = await fetch(api.conversation(convId), {
                method: 'DELETE',
                credentials: 'include'
            })
            if (response.ok) {
                // Remove from local state
                setConversations(prev => ({
                    ...prev,
                    [repoId]: prev[repoId].filter(c => c.id !== convId)
                }))
                // If the deleted conversation was the active one, start a new chat
                if (currentConversation?.id === convId) {
                    onNewChat()
                }
            }
        } catch (error) {
            console.error('Failed to delete conversation:', error)
        }
    }

    const handleArchiveConversation = async (e, convId, repoId) => {
        e.stopPropagation()
        try {
            const response = await fetch(api.archiveConversation(convId), {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ is_archived: true }),
                credentials: 'include'
            })
            if (response.ok) {
                // Remove from local state (since we filter out archived by default)
                setConversations(prev => ({
                    ...prev,
                    [repoId]: prev[repoId].filter(c => c.id !== convId)
                }))
                // If the archived conversation was the active one, start a new chat
                if (currentConversation?.id === convId) {
                    onNewChat()
                }
            }
        } catch (error) {
            console.error('Failed to archive conversation:', error)
        }
    }

    return (
        <>
            {/* Toggle button when sidebar is closed */}
            {!isOpen && (
                <button className="btn-icon sidebar-toggle-btn closed" onClick={onToggle} aria-label="Open sidebar">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
                        <line x1="3" y1="12" x2="21" y2="12"></line>
                        <line x1="3" y1="7" x2="21" y2="7"></line>
                        <line x1="3" y1="17" x2="21" y2="17"></line>
                    </svg>
                </button>
            )}

            <aside className={`sidebar ${isOpen ? 'open' : 'closed'}`}>
                {/* Header */}
                <div className="sidebar-header">
                    <h1 className="sidebar-logo">Haven</h1>
                    <button className="sidebar-toggle" onClick={onToggle} aria-label="Close sidebar">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <polyline points="15 18 9 12 15 6"></polyline>
                        </svg>
                    </button>
                </div>

                {/* New Analysis Button */}
                <button className="btn-new-analysis" onClick={onNewAnalysis}>
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                        <path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.87a3.37 3.37 0 0 0-.94-2.61c3.14-.35 6.44-1.54 6.44-7A5.44 5.44 0 0 0 20 4.77 5.07 5.07 0 0 0 19.91 1S18.73.65 16 2.48a13.38 13.38 0 0 0-7 0C6.27.65 5.09 1 5.09 1A5.07 5.07 0 0 0 5 4.77a5.44 5.44 0 0 0-1.5 3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 0 0 9 18.13V22" />
                    </svg>
                    Analyze New Repo
                </button>

                {/* Repositories Section */}
                <div className="sidebar-section">
                    <div className="section-header">
                        <span>YOUR REPOSITORIES</span>
                        <button className="btn-refresh" title="Refresh">
                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                <polyline points="23 4 23 10 17 10"></polyline>
                                <path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"></path>
                            </svg>
                        </button>
                    </div>

                    <div className="repos-list">
                        {repos.length === 0 ? (
                            <div className="empty-state">
                                <p>No repositories analyzed yet</p>
                            </div>
                        ) : (
                            repos.map(repo => (
                                <div
                                    key={repo.id}
                                    className={`repo-item ${currentRepo?.id === repo.id ? 'active' : ''}`}
                                >
                                    <div
                                        className="repo-header"
                                        onClick={() => toggleRepoExpand(repo.id)}
                                    >
                                        <svg
                                            className={`expand-icon ${expandedRepos[repo.id] ? 'expanded' : ''}`}
                                            width="12"
                                            height="12"
                                            viewBox="0 0 24 24"
                                            fill="none"
                                            stroke="currentColor"
                                            strokeWidth="2"
                                        >
                                            <polyline points="9 18 15 12 9 6"></polyline>
                                        </svg>
                                        <svg className="repo-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                            <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"></path>
                                        </svg>
                                        <span className="repo-name">{repo.name}</span>
                                        <span className="repo-file-count">{repo.file_count || 0} files</span>
                                    </div>

                                    {expandedRepos[repo.id] && (
                                        <div className="repo-content">
                                            <button
                                                className="btn-new-chat"
                                                onClick={() => handleSelectRepo(repo)}
                                            >
                                                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                                    <line x1="12" y1="5" x2="12" y2="19"></line>
                                                    <line x1="5" y1="12" x2="19" y2="12"></line>
                                                </svg>
                                                New Chat
                                            </button>

                                            {/* Conversations List */}
                                            {loadingConvs[repo.id] ? (
                                                <div className="loading-conversations">Loading...</div>
                                            ) : conversations[repo.id]?.length > 0 ? (
                                                <div className="conversations-list">
                                                    {conversations[repo.id].map(conv => (
                                                        <button
                                                            key={conv.id}
                                                            className={`conversation-item ${currentConversation?.id === conv.id ? 'active' : ''}`}
                                                            onClick={() => onSelectConversation(conv, repo)}
                                                            title={conv.title}
                                                        >
                                                            <span className="conversation-title">{conv.title}</span>
                                                            <div className="conversation-actions">
                                                                <button
                                                                    className="btn-action"
                                                                    onClick={(e) => handleArchiveConversation(e, conv.id, repo.id)}
                                                                    title="Archive Chat"
                                                                >
                                                                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                                                        <polyline points="21 8 21 21 3 21 3 8"></polyline>
                                                                        <rect x="1" y="3" width="22" height="5"></rect>
                                                                        <line x1="10" y1="12" x2="14" y2="12"></line>
                                                                    </svg>
                                                                </button>
                                                                <button
                                                                    className="btn-action delete"
                                                                    onClick={(e) => handleDeleteConversation(e, conv.id, repo.id)}
                                                                    title="Delete Chat"
                                                                >
                                                                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                                                        <polyline points="3 6 5 6 21 6"></polyline>
                                                                        <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
                                                                    </svg>
                                                                </button>
                                                            </div>
                                                        </button>
                                                    ))}
                                                </div>
                                            ) : (
                                                <div className="no-conversations">
                                                    No conversations yet
                                                </div>
                                            )}
                                        </div>
                                    )}
                                </div>
                            ))
                        )}
                    </div>
                </div>

                {/* User Section */}
                <div className="sidebar-footer">
                    <div className="user-section">
                        {user?.avatar_url ? (
                            <img src={user.avatar_url} alt={user.username} className="user-avatar" />
                        ) : (
                            <div className="user-avatar-placeholder">
                                {user?.username?.charAt(0)?.toUpperCase() || 'U'}
                            </div>
                        )}
                        <span className="user-name">{user?.username || 'User'}</span>
                        <button className="btn-settings" title="Settings">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                <polyline points="6 9 12 15 18 9"></polyline>
                            </svg>
                        </button>
                    </div>
                    <button className="btn-logout" onClick={onLogout}>
                        Sign Out
                    </button>
                </div>
            </aside>
        </>
    )
}

export default Sidebar
