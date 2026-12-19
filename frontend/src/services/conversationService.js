import api from './api'

const conversationService = {
  async getAll() {
    const response = await api.get('/conversations')
    return response.data
  },

  async getById(id) {
    const response = await api.get(`/conversations/${id}`)
    return response.data
  },

  async create(title) {
    const response = await api.post('/conversations', { title })
    return response.data
  },

  async update(id, title) {
    const response = await api.put(`/conversations/${id}`, { title })
    return response.data
  },

  async remove(id) {
    await api.delete(`/conversations/${id}`)
  },
}

export default conversationService
