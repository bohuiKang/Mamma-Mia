import axios from 'axios';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE || '';

const api = axios.create({
    baseURL: API_BASE_URL,
    headers: {
        'Content-Type': 'application/json',
    },
});

// Request Interceptor: Inject Access Token
api.interceptors.request.use(
    (config) => {
        const token = typeof window !== 'undefined' ? localStorage.getItem('access_token') : null;
        if (token) {
            config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
    },
    (error) => {
        return Promise.reject(error);
    }
);

// Response Interceptor
api.interceptors.response.use(
    (response) => response.data,
    (error) => {
        let message = 'Network Error';
        const detail = error.response?.data?.detail;

        if (typeof detail === 'string') {
            message = detail;
        } else if (Array.isArray(detail)) {
            // FastAPI validation error format: [{msg, loc, type}, ...]
            message = detail.map(d => d.msg).join(', ');
        } else if (typeof detail === 'object' && detail !== null) {
            message = JSON.stringify(detail);
        } else if (error.response?.data?.message) {
            message = error.response.data.message;
        }

        console.error(`[API Error] ${message}`);
        return Promise.reject(error);
    }
);

// Search API methods
export const searchApi = {
    getSimilarCandidates: (candidateId: number | string) =>
        api.get(`/api/v1/search/candidates/similarity/${candidateId}`),
};

export default api;
