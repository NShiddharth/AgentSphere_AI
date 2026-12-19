export function extractApiError(error, fallbackMessage = 'Something went wrong. Please try again.') {
  if (!error) {
    return fallbackMessage
  }

  const responseData = error.response?.data

  if (typeof responseData === 'string' && responseData.trim()) {
    return responseData
  }

  if (responseData && typeof responseData === 'object') {
    if (typeof responseData.error === 'string' && responseData.error.trim()) {
      return responseData.error
    }
    if (typeof responseData.message === 'string' && responseData.message.trim()) {
      return responseData.message
    }
  }

  if (!error.response && error.request) {
    return 'Unable to reach the AgentSphere backend at http://localhost:8080. Please check that the Spring Boot server is running.'
  }

  if (typeof error.message === 'string' && error.message.trim()) {
    return error.message
  }

  return fallbackMessage
}

export function isUnauthorizedError(error) {
  return error?.response?.status === 401
}
