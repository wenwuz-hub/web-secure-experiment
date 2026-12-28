import { defineStore } from 'pinia'
import http from '../api/http'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    user: null,
    session: null,
    initialized: false,
  }),
  getters: {
    isLoggedIn: (state) => !!state.user,
    isAdmin: (state) => state.user?.role === 'admin',
  },
  actions: {
    async fetchMe() {
      try {
        const res = await http.get('/auth/me')
        this.user = res.user
        this.session = res.session
      } catch {
        this.user = null
        this.session = null
      } finally {
        this.initialized = true
      }
    },
    async login(username, password) {
      const res = await http.post('/auth/login', { username, password })
      this.user = res.user
      await this.fetchMe()
      return res
    },
    async register(payload) {
      return http.post('/auth/register', payload)
    },
    async logout() {
      try {
        await http.post('/auth/logout')
      } finally {
        this.user = null
        this.session = null
      }
    },
  },
})
