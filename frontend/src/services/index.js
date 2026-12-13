import api from './api';

export const authService = {
  getSetupStatus: () => api.get('/auth/setup-status').then((r) => r.data),
  registerAdmin: (data) => api.post('/auth/register-admin', data).then((r) => r.data),
  login: (data) => api.post('/auth/login', data).then((r) => r.data),
  logout: () => api.post('/auth/logout').then((r) => r.data),
  me: () => api.get('/auth/me').then((r) => r.data),
};

export const staffService = {
  list: (params) => api.get('/staff', { params }).then((r) => r.data),
  create: (data) => api.post('/staff', data).then((r) => r.data),
  update: (id, data) => api.put(`/staff/${id}`, data).then((r) => r.data),
  setStatus: (id, is_active) => api.patch(`/staff/${id}/status`, { is_active }).then((r) => r.data),
};

export const foodService = {
  getCategories: () => api.get('/foods/categories').then((r) => r.data),
  createCategory: (data) => api.post('/foods/categories', data).then((r) => r.data),
  list: (params) => api.get('/foods', { params }).then((r) => r.data),
  create: (data) => api.post('/foods', data).then((r) => r.data),
  update: (id, data) => api.put(`/foods/${id}`, data).then((r) => r.data),
  remove: (id) => api.delete(`/foods/${id}`).then((r) => r.data),
  history: (id) => api.get(`/foods/${id}/history`).then((r) => r.data),
};

export const recordService = {
  list: (params) => api.get('/records', { params }).then((r) => r.data),
  create: (data) => api.post('/records', data).then((r) => r.data),
  update: (id, data) => api.put(`/records/${id}`, data).then((r) => r.data),
  daily: (business_date) => api.get('/records/daily', { params: { business_date } }).then((r) => r.data),
  monthly: (year) => api.get('/records/monthly', { params: { year } }).then((r) => r.data),
  yearly: () => api.get('/records/yearly').then((r) => r.data),
};

export const excelService = {
  downloadTemplate: () => api.get('/import/template', { responseType: 'blob' }),
  upload: (file, dryRun = true) => {
    const form = new FormData();
    form.append('file', file);
    return api.post(`/import/excel?dry_run=${dryRun}`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }).then((r) => r.data);
  },
  history: () => api.get('/import/history').then((r) => r.data),
  downloadRejected: (importId) => api.get(`/import/history/${importId}/rejected`, { responseType: 'blob' }),
  exportRecords: (params) => api.get('/export/excel', { params, responseType: 'blob' }),
};

export const analyticsService = {
  overview: (params) => api.get('/analytics/overview', { params }).then((r) => r.data),
  daily: (params) => api.get('/analytics/daily', { params }).then((r) => r.data),
  monthly: (params) => api.get('/analytics/monthly', { params }).then((r) => r.data),
  yearly: (params) => api.get('/analytics/yearly', { params }).then((r) => r.data),
  weekend: (params) => api.get('/analytics/weekend', { params }).then((r) => r.data),
  wastage: (params) => api.get('/analytics/wastage', { params }).then((r) => r.data),
  foodPerformance: (params) => api.get('/analytics/food-performance', { params }).then((r) => r.data),
};

export const mlService = {
  train: (source = 'hotel_specific') => api.post('/ml/train', { source }, { timeout: 120000 }).then((r) => r.data),
  models: () => api.get('/ml/models').then((r) => r.data),
  performance: () => api.get('/ml/model-performance').then((r) => r.data),
  predict: (payload) => api.post('/ml/predict', payload).then((r) => r.data),
  predictions: (params) => api.get('/ml/predictions', { params }).then((r) => r.data),
};

export const recommendationService = {
  generate: (payload) => api.post('/recommendations/generate', payload).then((r) => r.data),
  list: (params) => api.get('/recommendations', { params }).then((r) => r.data),
  approve: (id, payload) => api.patch(`/recommendations/${id}/approve`, payload).then((r) => r.data),
  reject: (id, reason) => api.patch(`/recommendations/${id}/reject`, { reason }).then((r) => r.data),
};

export const reportService = {
  preview: (params) => api.get('/reports/preview', { params }).then((r) => r.data),
  exportFile: (params) => api.get('/reports/export', { params, responseType: 'blob' }),
};

export const settingsService = {
  get: () => api.get('/settings').then((r) => r.data),
  update: (data) => api.put('/settings', data).then((r) => r.data),
  auditLogs: (params) => api.get('/settings/audit-logs', { params }).then((r) => r.data),
};

