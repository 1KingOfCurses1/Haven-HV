/**
 * API Client with Session Management
 * ===================================
 * 
 * Centralized fetch wrapper that automatically includes:
 * - X-Session-ID header for guest user persistence
 * - credentials: 'include' for auth cookies
 * 
 * The session ID is generated once and stored in localStorage,
 * ensuring profile data persists across page reloads.
 * 
 * Author: Shan Truong
 * Last Edited: 2026-01-18
 */

import { API_BASE_URL } from './config';

// Session ID key in localStorage
const SESSION_ID_KEY = 'haven_session_id';

/**
 * Get or create a stable session ID for guest users.
 * Persists across page reloads via localStorage.
 */
export function getSessionId() {
    let sessionId = localStorage.getItem(SESSION_ID_KEY);
    if (!sessionId) {
        // Generate a UUID-like ID
        sessionId = 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
            const r = Math.random() * 16 | 0;
            const v = c === 'x' ? r : (r & 0x3 | 0x8);
            return v.toString(16);
        });
        localStorage.setItem(SESSION_ID_KEY, sessionId);
        console.log('[API] Created new session ID:', sessionId);
    }
    return sessionId;
}

/**
 * Build headers for API requests.
 * Includes X-Session-ID for guest persistence.
 */
function buildHeaders(customHeaders = {}) {
    const headers = {
        'Content-Type': 'application/json',
        'X-Session-ID': getSessionId(),
        ...customHeaders,
    };
    return headers;
}

/**
 * Fetch wrapper with session management.
 * Automatically includes session ID and credentials.
 * 
 * @param {string} url - API endpoint URL
 * @param {object} options - Fetch options (method, body, headers, etc.)
 * @returns {Promise<Response>} Fetch response
 */
export async function apiFetch(url, options = {}) {
    const mergedOptions = {
        credentials: 'include',
        ...options,
        headers: buildHeaders(options.headers || {}),
    };

    return fetch(url, mergedOptions);
}

/**
 * GET request with session management.
 */
export async function apiGet(url) {
    return apiFetch(url, { method: 'GET' });
}

/**
 * POST request with session management.
 */
export async function apiPost(url, data) {
    return apiFetch(url, {
        method: 'POST',
        body: JSON.stringify(data),
    });
}

/**
 * DELETE request with session management.
 */
export async function apiDelete(url) {
    return apiFetch(url, { method: 'DELETE' });
}

export default {
    fetch: apiFetch,
    get: apiGet,
    post: apiPost,
    delete: apiDelete,
    getSessionId,
};
