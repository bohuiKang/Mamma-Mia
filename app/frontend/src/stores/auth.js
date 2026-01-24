import { defineStore } from 'pinia'
import api from '../services/api'
import axios from 'axios'

export const useAuthStore = defineStore('auth', {
    state: () => ({
        user: JSON.parse(localStorage.getItem('user')) || null,
        token: localStorage.getItem('access_token') || null,
    }),
    getters: {
        isAuthenticated: (state) => !!state.token,
        isAdmin: (state) => state.user?.roles?.split(',').includes('admin'),
        isOperator: (state) => state.user?.roles?.split(',').includes('operator'),
    },
    actions: {
        async login(username, password) {
            try {
                // Point to FastAPI /api/v1/auth/login
                const res = await api.post('/api/v1/auth/login', {
                    username,
                    password
                })
                const { access_token, user } = res
                this.token = access_token
                this.user = user
                localStorage.setItem('access_token', access_token)
                localStorage.setItem('user', JSON.stringify(user))

                // Set default authorization header for axios
                axios.defaults.headers.common['Authorization'] = `Bearer ${access_token}`

                return true
            } catch (err) {
                console.error('Login failed:', err)
                throw err
            }
        },
        logout() {
            this.user = null
            this.token = null
            localStorage.removeItem('access_token')
            localStorage.removeItem('user')
            delete axios.defaults.headers.common['Authorization']
        }
    }
})

// Set initial token if exists
if (localStorage.getItem('access_token')) {
    axios.defaults.headers.common['Authorization'] = `Bearer ${localStorage.getItem('access_token')}`
}
