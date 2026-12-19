import api from './api'

const healthService = {
  async checkHealth() {
    const response = await api.get('/health')
    return response.data
  },
}

export default healthService
