/**
 * API & Environment Configuration
 * ===============================
 * 
 * Provides global configuration for the frontend application,
 * primarily managing the API connection strings across environments.
 * 
 * Environments:
 * - Development (Vite): Proxies to http://localhost:8000
 * - Production (FastAPI): Uses same-origin relative paths
 * 
 * Author: Aryan Verma, Shan Truong, Jerry Wu
 * Last Edited: 2026-01-17
 */

// Use relative URL in production (when served from FastAPI)
// Use localhost:8000 in development (Vite dev server)
export const API_BASE_URL = import.meta.env.PROD ? '' : 'http://localhost:8000';

export const api = {
    repos: `${API_BASE_URL}/api/repos`,
    repo: (id) => `${API_BASE_URL}/api/repos/${id}`,
    repoStatus: (id) => `${API_BASE_URL}/api/repos/${id}/status`,
    questions: (id) => `${API_BASE_URL}/api/repos/${id}/questions`,
    diagram: (id, direction = 'downstream', maxNodes = 50) =>
        `${API_BASE_URL}/api/repos/${id}/diagram?direction=${direction}&max_nodes=${maxNodes}&group_by_module=true`,
    refactor: (id) => `${API_BASE_URL}/api/repos/${id}/refactor`,

    // Auth endpoints - GitHub OAuth
    authGithubLogin: `${API_BASE_URL}/api/auth/login`,
    authLogout: `${API_BASE_URL}/api/auth/logout`,
    authMe: `${API_BASE_URL}/api/auth/me`,

    // Auth endpoints - Google OAuth
    authGoogleLogin: `${API_BASE_URL}/api/auth/google/login`,

    // Auth endpoints - Local (username/password)
    authRegister: `${API_BASE_URL}/api/auth/register`,
    authLogin: `${API_BASE_URL}/api/auth/login`,

    // User data endpoints
    userRepos: `${API_BASE_URL}/api/user/repos`,
    userConversations: (repoId) => `${API_BASE_URL}/api/user/repos/${repoId}/conversations`,

    // PR endpoints
    createPR: (repoId, planId) => `${API_BASE_URL}/api/repos/${repoId}/refactor/${planId}/create-pr`,

    // Code generation endpoints
    applyRefactor: (repoId, planId) => `${API_BASE_URL}/api/repos/${repoId}/refactor/${planId}/apply`,

    // Test endpoints
    runTests: (repoId) => `${API_BASE_URL}/api/repos/${repoId}/test`,
    detectTests: (repoId) => `${API_BASE_URL}/api/repos/${repoId}/test/detect`,

    // Conversation endpoints
    conversations: (repoId) => `${API_BASE_URL}/api/repos/${repoId}/conversations`,
    conversation: (convId) => `${API_BASE_URL}/api/conversations/${convId}`,
    conversationMessages: (convId) => `${API_BASE_URL}/api/conversations/${convId}/messages`,
    archiveConversation: (convId) => `${API_BASE_URL}/api/conversations/${convId}/archive`,

    // Voice endpoints
    voiceBriefing: `${API_BASE_URL}/api/voice/briefing`,
    voiceStatus: `${API_BASE_URL}/api/voice/status`,
};

export default api;
