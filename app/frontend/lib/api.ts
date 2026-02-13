import axios from 'axios';

// 환경 변수에서 API 베이스 URL을 가져옵니다. (기본값은 빈 문자열로, 동일 도메인 요청 대응)
const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE || '';

/**
 * Axios 인스턴스 설정
 * - 모든 API 요청의 기본 설정을 관리합니다.
 */
const api = axios.create({
    baseURL: API_BASE_URL,
    headers: {
        'Content-Type': 'application/json',
    },
});

/**
 * 요청 인터셉터 (Request Interceptor)
 * - 로컬 스토리지에서 access_token을 조회하여 매 요청 헤더에 삽입합니다.
 */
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

/**
 * 응답 인터셉터 (Response Interceptor)
 * - 백엔드 응답 구조(FastAPI)에서 데이터부(data)만 추출하거나, 통일된 에러 처리를 수행합니다.
 */
api.interceptors.response.use(
    (response) => response.data,
    (error) => {
        let message = '네트워크 오류가 발생했습니다.';
        const detail = error.response?.data?.detail;

        // FastAPI에서 전달하는 상세 에러 메시지(detail) 파싱 로직
        if (typeof detail === 'string') {
            message = detail;
        } else if (Array.isArray(detail)) {
            // Pydantic 유효성 검사 에러 처리 (검증 실패 항목들을 콤마로 연결)
            message = detail.map(d => d.msg).join(', ');
        } else if (typeof detail === 'object' && detail !== null) {
            message = JSON.stringify(detail);
        } else if (error.response?.data?.message) {
            message = error.response.data.message;
        }

        console.error(`[API Error] ${message}`);
        // 상위 컴포넌트에서 에러 처리를 할 수 있도록 에러를 그대로 위로 던집니다.
        return Promise.reject(error);
    }
);

/**
 * 검색 관련 API 모듈
 */
export const searchApi = {
    // 특정 후보군과 유사한 동선 정보를 조회하는 API (백엔드 벡터 검색 호출)
    getSimilarCandidates: (candidateId: number | string) =>
        api.get(`/api/v1/search/candidates/similarity/${candidateId}`),
};

export default api;

