import api from './api'

const messageService = {
  async getByConversation(conversationId) {
    const response = await api.get(
      `/conversations/${conversationId}/messages`,
    )
    return response.data
  },

  async send(conversationId, content) {
    const response = await api.post(
      `/conversations/${conversationId}/messages`,
      { content },
    )
    return response.data
  },

  async ask(conversationId, question, documentId, topK = 5) {
    const response = await api.post(
      `/conversations/${conversationId}/ask`,
      {
        question,
        documentId,
        topK,
      },
    )
    return response.data
  },
}

export default messageService