/**
 * Main App Component
 * ==================
 * 
 * Central controller for the frontend application. Manages view states,
 * repository context, and global processing status.
 * 
 * Views:
 * - Landing: Initial repo selection/input
 * - Processing: Real-time scan and analysis feedback
 * - Chat: Main Q&A and refactor interface
 * 
 * Author: Aryan Verma, Shan Truong, Jerry Wu
 * Last Edited: 2026-01-18
 */

import { useState, useEffect } from 'react'
import './App.css'
import { AuthProvider, useAuth } from './context/AuthContext'
import LoginPage from './components/LoginPage'
import LandingPage from './components/LandingPage'
import ChatInterface from './components/ChatInterface'
import ProcessingScreen from './components/ProcessingScreen'
import Sidebar from './components/Sidebar'
import api from './config'
import { apiFetch, getSessionId } from './apiClient'

function AppContent() {
  const { user, isAuthenticated, isGuest, loading, logout, exitGuestMode } = useAuth()
  const [currentView, setCurrentView] = useState('landing') // landing, processing, chat
  const [currentRepo, setCurrentRepo] = useState(null)
  const [currentConversation, setCurrentConversation] = useState(null)
  const [processingStatus, setProcessingStatus] = useState(null)
  const [userRepos, setUserRepos] = useState([])
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [conversationRefreshTrigger, setConversationRefreshTrigger] = useState(0)

  // Initialize session ID on app load (for guest persistence)
  useEffect(() => {
    const sessionId = getSessionId()
    console.log('[APP] Session ID initialized:', sessionId)
  }, [])

  // Reset all app state (called on logout to prevent data leakage)
  const resetAppState = () => {
    console.log('[SECURITY] Resetting app state on logout/user change')
    setUserRepos([])
    setCurrentRepo(null)
    setCurrentConversation(null)
    setProcessingStatus(null)
    setCurrentView('landing')
    setConversationRefreshTrigger(0)
  }

  // Wrapped logout that also clears app state
  const handleLogout = async () => {
    resetAppState()  // Clear state FIRST to prevent flashing old data
    await logout()   // Then call the actual logout from AuthContext
  }

  // Handle exiting guest mode with reset
  const handleExitGuestMode = () => {
    resetAppState()
    exitGuestMode()
  }

  // Fetch user's repos when authenticated (or reset when not)
  useEffect(() => {
    if (isAuthenticated && user) {
      fetchUserRepos()
    } else {
      // Reset state when user logs out or isn't authenticated
      resetAppState()
    }
  }, [isAuthenticated, user?.id])  // Use user.id to detect user changes

  const fetchUserRepos = async () => {
    try {
      const response = await apiFetch(api.userRepos)
      if (response.ok) {
        const data = await response.json()
        setUserRepos(data.repositories || [])
      } else if (response.status === 401) {
        // Session expired, reset state
        setUserRepos([])
      }
    } catch (error) {
      console.error('Failed to fetch repos:', error)
    }
  }

  // Show loading spinner briefly while checking auth
  if (loading) {
    return (
      <div className="app loading-screen">
        <div className="spinner-ring">
          <svg viewBox="0 0 50 50">
            <circle cx="25" cy="25" r="20" fill="none" strokeWidth="4" stroke="var(--accent)" />
          </svg>
        </div>
      </div>
    )
  }

  // Show login page if not authenticated AND not a guest
  if (!isAuthenticated && !isGuest) {
    return <LoginPage />
  }

  const handleAnalyze = async (repoUrl) => {
    setCurrentView('processing')
    setProcessingStatus({ status: 'analyzing', progress: 50, message: 'Cloning and analyzing repository... This may take a few minutes.' })

    try {
      // Start repository analysis (now runs synchronously)
      console.log('Starting analysis for:', repoUrl)
      const response = await apiFetch(api.repos, {
        method: 'POST',
        body: JSON.stringify({ url: repoUrl })
      })

      // Handle non-OK responses BEFORE parsing JSON
      if (!response.ok) {
        // Try to extract error message from JSON response
        let errorMessage = 'Failed to analyze repository'
        try {
          const errorData = await response.json()
          errorMessage = errorData.detail || errorData.message || errorMessage
        } catch (jsonError) {
          // If JSON parsing fails, use HTTP status
          if (response.status === 401 || response.status === 403) {
            errorMessage = 'Authentication required. Please sign in.'
          } else if (response.status === 400) {
            errorMessage = 'Invalid repository URL'
          } else if (response.status >= 500) {
            errorMessage = 'Server error. Please try again later.'
          } else {
            errorMessage = `Request failed with status ${response.status}`
          }
        }
        throw new Error(errorMessage)
      }

      // Parse successful response
      const data = await response.json()
      console.log('Response:', data)

      // Ensure we have required fields
      if (!data.id || !data.status) {
        throw new Error('Invalid response from server')
      }

      // Check if analysis is complete (status = ready)
      if (data.status === 'ready') {
        // Fetch full repo details
        const repoRes = await apiFetch(api.repo(data.id))
        if (!repoRes.ok) {
          throw new Error('Failed to fetch repository details')
        }
        const repoData = await repoRes.json()
        setCurrentRepo(repoData)
        setCurrentConversation(null)  // Start with new chat
        setCurrentView('chat')
        // Refresh user repos list
        if (isAuthenticated) {
          fetchUserRepos()
        }
      } else {
        // If not ready, poll for status
        const pollStatus = async () => {
          try {
            const statusRes = await apiFetch(api.repoStatus(data.id))
            if (!statusRes.ok) {
              throw new Error('Failed to fetch repository status')
            }
            const statusData = await statusRes.json()

            setProcessingStatus(statusData)

            if (statusData.status === 'ready') {
              const repoRes = await apiFetch(api.repo(data.id))
              if (!repoRes.ok) {
                throw new Error('Failed to fetch repository details')
              }
              const repoData = await repoRes.json()
              setCurrentRepo(repoData)
              setCurrentConversation(null)
              setCurrentView('chat')
              // Refresh user repos list
              if (isAuthenticated) {
                fetchUserRepos()
              }
            } else if (statusData.status === 'error') {
              throw new Error(statusData.message || 'Repository analysis failed')
            } else {
              // Continue polling
              setTimeout(pollStatus, 1000)
            }
          } catch (err) {
            console.error('Polling error:', err)
            setProcessingStatus({
              status: 'error',
              progress: 0,
              message: err.message || 'Failed to check analysis status'
            })
          }
        }
        pollStatus()
      }
    } catch (error) {
      console.error('Analysis error:', error)

      // Provide user-friendly error messages
      let userMessage = error.message

      // Handle specific error types
      if (error.name === 'TypeError' && error.message.includes('Failed to fetch')) {
        userMessage = 'Network error: Unable to connect to server. Please check your connection and try again.'
      } else if (error.message.includes('NetworkError')) {
        userMessage = 'Network error: Please check your connection and try again.'
      } else if (!error.message || error.message === 'Failed to fetch') {
        userMessage = 'Unable to analyze repository. Please check the URL and try again.'
      }

      setProcessingStatus({
        status: 'error',
        progress: 0,
        message: userMessage
      })
    }
  }

  const handleBack = () => {
    setCurrentView('landing')
    setCurrentRepo(null)
    setCurrentConversation(null)
    setProcessingStatus(null)
  }

  const handleSelectRepo = async (repo) => {
    // Load repo and show chat (with new conversation)
    try {
      const repoRes = await apiFetch(api.repo(repo.id))
      const repoData = await repoRes.json()
      setCurrentRepo(repoData)
      setCurrentConversation(null)  // Start with new chat
      setCurrentView('chat')
    } catch (error) {
      console.error('Failed to load repo:', error)
    }
  }

  const handleSelectConversation = async (conversation, repo) => {
    // Load the repo if needed and show chat with this conversation
    try {
      let repoData = currentRepo
      if (!repoData || repoData.id !== repo.id) {
        const repoRes = await apiFetch(api.repo(repo.id))
        repoData = await repoRes.json()
        setCurrentRepo(repoData)
      }
      setCurrentConversation(conversation)
      setCurrentView('chat')
    } catch (error) {
      console.error('Failed to load conversation:', error)
    }
  }

  const handleNewChat = () => {
    setCurrentConversation(null)  // Clear conversation to start fresh
  }

  const handleNewAnalysis = () => {
    setCurrentView('landing')
    setCurrentRepo(null)
    setCurrentConversation(null)
  }

  const handleConversationCreated = (conversation) => {
    // Refresh the sidebar conversations list
    setConversationRefreshTrigger(prev => prev + 1)
    setCurrentConversation(conversation)
  }

  return (
    <div className={`app ${isAuthenticated ? 'with-sidebar' : ''}`}>
      {/* Sidebar for authenticated users */}
      {isAuthenticated && (
        <Sidebar
          user={user}
          repos={userRepos}
          currentRepo={currentRepo}
          currentConversation={currentConversation}
          onSelectRepo={handleSelectRepo}
          onSelectConversation={handleSelectConversation}
          onNewChat={handleNewChat}
          onNewAnalysis={handleNewAnalysis}
          onLogout={handleLogout}
          isOpen={sidebarOpen}
          onToggle={() => setSidebarOpen(!sidebarOpen)}
          refreshTrigger={conversationRefreshTrigger}
        />
      )}

      {/* Main Content */}
      <div className={`main-content ${isAuthenticated && sidebarOpen ? 'sidebar-open' : ''}`}>
        {/* Guest Mode Banner */}
        {isGuest && currentView === 'landing' && (
          <div className="guest-banner">
            <span>👋 You're in guest mode. </span>
            <button onClick={handleExitGuestMode}>Create an account</button>
            <span> to save your work.</span>
          </div>
        )}

        {/* User Header for Guest */}
        {isGuest && currentView === 'landing' && (
          <div className="user-header">
            <div className="user-info">
              <span className="user-name">Guest</span>
            </div>
            <button className="btn-ghost" onClick={handleExitGuestMode}>
              Sign In
            </button>
          </div>
        )}

        {currentView === 'landing' && (
          <LandingPage onAnalyze={handleAnalyze} />
        )}

        {currentView === 'processing' && (
          <ProcessingScreen
            status={processingStatus}
            onBack={handleBack}
          />
        )}

        {currentView === 'chat' && currentRepo && (
          <ChatInterface
            repo={currentRepo}
            conversation={currentConversation}
            onConversationCreated={handleConversationCreated}
            onBack={handleBack}
          />
        )}
      </div>
    </div>
  )
}

function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  )
}

export default App
