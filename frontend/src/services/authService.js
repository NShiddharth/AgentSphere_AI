import api from './api'

const authService = {
  async register(userData) {
    const response = await api.post('/auth/register', userData)
    return response.data
  },

  async login(credentials) {
    const response = await api.post('/auth/login', credentials)

    const { accessToken, user } = response.data

    localStorage.setItem('accessToken', accessToken)
    localStorage.setItem('user', JSON.stringify(user))

    return response.data
  },

  async getCurrentUser() {
    const response = await api.get('/auth/me')
    return response.data
  },

  logout() {
    localStorage.removeItem('accessToken')
    localStorage.removeItem('user')
  },
}

export default authService
