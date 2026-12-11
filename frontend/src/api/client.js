import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 20000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('cw_access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  const activeTheatreId = localStorage.getItem('cw_admin_theatre_id');
  if (activeTheatreId && !config.headers['X-Theatre-ID']) {
    config.headers['X-Theatre-ID'] = activeTheatreId;
  }
  const slug = localStorage.getItem('cw_theatre_slug');
  if (slug && !config.headers['X-Theatre-Slug']) {
    config.headers['X-Theatre-Slug'] = slug;
  }
  return config;
});

let refreshingPromise = null;

api.interceptors.response.use(
  (res) => res,
  async (error) => {
    const original = error.config;
    if (error.response?.status === 401 && !original._retry && !original.url?.includes('/auth/')) {
      const refreshToken = localStorage.getItem('cw_refresh_token');
      if (refreshToken) {
        original._retry = true;
        try {
          if (!refreshingPromise) {
            refreshingPromise = axios
              .post(`${API_BASE_URL}/auth/refresh`, { refresh_token: refreshToken })
              .finally(() => {
                refreshingPromise = null;
              });
          }
          const resp = await refreshingPromise;
          localStorage.setItem('cw_access_token', resp.data.access_token);
          localStorage.setItem('cw_refresh_token', resp.data.refresh_token);
          original.headers.Authorization = `Bearer ${resp.data.access_token}`;
          return api(original);
        } catch (_refreshErr) {
          localStorage.removeItem('cw_access_token');
          localStorage.removeItem('cw_refresh_token');
          localStorage.removeItem('cw_user');
        }
      }
    }
    return Promise.reject(error);
  }
);

export function getErrorMessage(err, fallback = 'Something went wrong. Please try again.') {
  const detail = err?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map((d) => d.msg).join(', ');
  return err?.message || fallback;
}

export default api;
