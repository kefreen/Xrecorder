import axios from 'axios';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export const api = axios.create({
  baseURL: `${API_URL}/api`,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor to add auth token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('access_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Response interceptor for error handling
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      // Token expired or invalid
      localStorage.removeItem('access_token');
      localStorage.removeItem('user');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

// API functions
export const authApi = {
  getGoogleAuthUrl: () =>
    api.get<{ auth_url: string; state: string }>('/auth/google/login'),

  handleCallback: (code: string, state?: string) =>
    api.post('/auth/google/callback', { code, state }),

  getMe: () =>
    api.get('/auth/me'),

  logout: () =>
    api.post('/auth/logout'),

  refreshToken: () =>
    api.post('/auth/refresh'),
};

export const transcriptionApi = {
  list: (params?: { page?: number; page_size?: number; status?: string }) =>
    api.get('/transcriptions', { params }),

  get: (id: string) =>
    api.get(`/transcriptions/${id}`),

  getStatus: (id: string) =>
    api.get(`/transcriptions/${id}/status`),

  delete: (id: string) =>
    api.delete(`/transcriptions/${id}`),

  retry: (id: string) =>
    api.post(`/transcriptions/${id}/retry`),

  regenerateSummary: (id: string, summaryType: string, llmProvider?: string) =>
    api.post(`/transcriptions/${id}/regenerate-summary`, {
      summary_type: summaryType,
      llm_provider: llmProvider,
    }),

  getTranscript: (id: string) =>
    api.get(`/transcriptions/${id}/transcript`),

  getDiarization: (id: string) =>
    api.get(`/transcriptions/${id}/diarization`),

  getSummaries: (id: string) =>
    api.get(`/transcriptions/${id}/summaries`),
};

export const uploadApi = {
  uploadFile: (file: File, language: string = 'pt-BR', onProgress?: (progress: number) => void) => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('language', language);

    return api.post('/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress: (progressEvent) => {
        if (onProgress && progressEvent.total) {
          const progress = Math.round((progressEvent.loaded * 100) / progressEvent.total);
          onProgress(progress);
        }
      },
    });
  },

  uploadFromUrl: (url: string, language: string = 'pt-BR') =>
    api.post('/upload/url', { url, language }),

  getSupportedFormats: () =>
    api.get('/upload/supported-formats'),
};

export const analyticsApi = {
  getDashboard: () =>
    api.get('/analytics/dashboard'),

  getWordCloud: (id: string, maxWords?: number) =>
    api.get(`/analytics/${id}/word-cloud`, { params: { max_words: maxWords } }),

  getSentimentChart: (id: string, intervalSeconds?: number) =>
    api.get(`/analytics/${id}/sentiment-chart`, { params: { interval_seconds: intervalSeconds } }),

  getEngagement: (id: string) =>
    api.get(`/analytics/${id}/engagement`),

  getEntities: (id: string) =>
    api.get(`/analytics/${id}/entities`),

  getAllInsights: (id: string) =>
    api.get(`/analytics/${id}/insights`),
};

export const integrationApi = {
  list: () =>
    api.get('/integrations'),

  get: (id: string) =>
    api.get(`/integrations/${id}`),

  delete: (id: string) =>
    api.delete(`/integrations/${id}`),

  sync: (id: string) =>
    api.post(`/integrations/${id}/sync`),

  // Google Drive
  getGoogleDriveAuthUrl: () =>
    api.get('/integrations/google-drive/auth-url'),

  googleDriveCallback: (code: string, state?: string) =>
    api.post('/integrations/google-drive/callback', { code, state }),

  listDriveFolders: (folderId?: string) =>
    api.get('/integrations/google-drive/folders', { params: { folder_id: folderId } }),

  updateDriveConfig: (config: any) =>
    api.put('/integrations/google-drive/config', config),

  // Salesforce
  getSalesforceAuthUrl: () =>
    api.get('/integrations/salesforce/auth-url'),

  salesforceCallback: (code: string, state?: string) =>
    api.post('/integrations/salesforce/callback', { code, state }),

  testSalesforce: () =>
    api.post('/integrations/salesforce/test'),

  updateSalesforceConfig: (config: any) =>
    api.put('/integrations/salesforce/config', config),

  searchSalesforce: (searchTerm: string, objectTypes?: string[]) =>
    api.post('/integrations/salesforce/search', null, {
      params: { search_term: searchTerm, object_types: objectTypes },
    }),
};

export const adminApi = {
  getDashboard: () =>
    api.get('/admin/dashboard'),

  getMetrics: (days?: number) =>
    api.get('/admin/metrics', { params: { days } }),

  listUsers: (page?: number, pageSize?: number) =>
    api.get('/admin/users', { params: { page, page_size: pageSize } }),

  updateUser: (userId: string, data: any) =>
    api.put(`/admin/users/${userId}`, data),

  deleteUser: (userId: string) =>
    api.delete(`/admin/users/${userId}`),

  getHealth: () =>
    api.get('/admin/health'),

  getConfig: () =>
    api.get('/admin/config'),

  getLLMProviders: () =>
    api.get('/admin/llm-providers'),

  getFailedTranscriptions: (page?: number, pageSize?: number) =>
    api.get('/admin/failed-transcriptions', { params: { page, page_size: pageSize } }),

  retryTranscription: (id: string) =>
    api.post(`/admin/failed-transcriptions/${id}/retry`),
};
