import axios from 'axios'
import { toApiClientError } from '../utils/errors'

const baseURL = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') || 'http://localhost:8000'

export const apiClient = axios.create({
  baseURL,
  timeout: 60000,
  headers: {
    Accept: 'application/json',
  },
})

apiClient.interceptors.response.use(
  (response) => response,
  (error) => Promise.reject(toApiClientError(error)),
)

export function getApiBaseUrl(): string {
  return baseURL
}
