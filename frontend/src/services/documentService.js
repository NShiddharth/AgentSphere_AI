import api from './api'

const documentService = {
  async getAll() {
    const response = await api.get('/documents')
    return response.data
  },

  async upload(file) {
    const formData = new FormData()
    formData.append('file', file)

    const response = await api.post('/documents/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })

    return response.data
  },
}

export default documentService