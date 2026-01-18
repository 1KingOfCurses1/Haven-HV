/**
 * Vite Configuration
 * ==================
 * 
 * Build tool configuration for the React frontend.
 * Defines plugins, build targets, and dev server behavior.
 * 
 * Author: Aryan Verma, Shan Truong, Jerry Wu
 * Last Edited: 2026-01-17
 */

import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
})
