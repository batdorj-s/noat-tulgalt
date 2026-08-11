import axios from 'axios'

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? '',
  timeout: 30_000,
})

apiClient.interceptors.response.use(
  (res) => res,
  (err) => {
    const detail = err?.response?.data?.detail
    if (detail && typeof detail === 'object') {
      err.message = `${detail.message ?? 'Алдаа гарлаа'}${detail.error_code ? ` (${detail.error_code})` : ''}`
    } else if (detail && typeof detail === 'string') {
      err.message = detail
    } else if (!err.response) {
      err.message = 'Серверт холбогдож чадсангүй. Backend ажиллаж байгаа эсэхийг шалгана уу.'
    }
    return Promise.reject(err)
  },
)

/** Backend URL-ийн зөв эсэхийг шалгах (health) */
export async function checkHealth(): Promise<{ ok: boolean; aiAvailable: boolean }> {
  try {
    const res = await apiClient.get('/health')
    return { ok: res.data?.status === 'ok', aiAvailable: Boolean(res.data?.ai_available) }
  } catch {
    return { ok: false, aiAvailable: false }
  }
}
