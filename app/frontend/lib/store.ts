"use client";

import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";
import type {
  CCTVCamera,
  CircleSelection,
  SearchHistory,
  Candidate,
} from "./types";

export type { Candidate, CCTVCamera, CircleSelection, SearchHistory };

// 데모용 CCTV 데이터 (DB 데이터가 없을 경우를 대비한 샘플)
export const DEMO_CAMERAS: CCTVCamera[] = [
  { id: "CAM01", label: "정문 입구 CCTV", x_pos: 15.50, y_pos: 45.20, status: "online", location: "본관 1층 정문" },
  { id: "CAM02", label: "후문 주차장 CCTV", x_pos: 62.10, y_pos: 12.40, status: "online", location: "주장장 B구역" },
  { id: "CAM03", label: "중앙 로비 CCTV", x_pos: 40.00, y_pos: 50.00, status: "online", location: "본관 엘리베이터 앞" },
];

// Helper to get KST date string (yyyy-MM-ddThh:mm)
// Helper to get KST date string (yyyy-MM-ddThh:mm)
const getKstDateTime = (offsetHours: number = 0) => {
  const d = new Date();
  // 사용자의 현재 로컬 시간(KST)을 기준으로 오프셋을 적용합니다.
  d.setHours(d.getHours() + offsetHours);

  const pad = (n: number) => n.toString().padStart(2, '0');
  const year = d.getFullYear();
  const month = pad(d.getMonth() + 1);
  const day = pad(d.getDate());
  const hour = pad(d.getHours());
  const minute = pad(d.getMinutes());

  return `${year}-${month}-${day}T${hour}:${minute}`;
};



export const DEMO_PAST_CANDIDATES: Candidate[] = [];

// 검색 세션 관리를 위한 Zustand 스토어 인터페이스
interface SearchStore {
  // --- 상태값 (State) ---
  query: string;               // 사용자 입력 검색어 (프롬프트)
  startDateTime: string;       // 탐색 시작 일시 (yyyy-MM-ddThh:mm)
  endDateTime: string;         // 탐색 종료 일시
  useCurrentTime: boolean;    // 실시간 추적 모드 활성화 여부
  circles: CircleSelection[];  // 지도상에 그려진 영역 지정 원 목록
  selectedCctvIds: string[];   // 현재 선택된 CCTV ID 목록
  isDrawingMode: boolean;      // 지도 영역 그리기 모드 활성 여부
  isSearching: boolean;        // 현재 사용자가 탐색 세션을 가동 중인지 여부 (UI 제어용)
  isExploring: boolean;        // 백엔드에서 실시간 분석이 진행 중인지 여부
  currentSearchId: string | null;  // 현재 진행 중인 탐색 세션의 고유 아이디
  activeHistoryId: string | null;  // 현재 복원하여 보고 있는 과거 이력 아이디
  realtimeCandidates: Candidate[]; // 실시간 수집 중인 발견 후보군
  pastCandidates: Candidate[];     // 과거 데이터 기반 분석 결과 후보군
  searchHistory: SearchHistory[];  // 탐색 이력 목록
  favorites: string[];             // 즐겨찾기(보관함) 등록된 후보 아이디 목록
  cameras: CCTVCamera[];           // 데이터베이스에서 불러온 CCTV 목록
  manualOverrideIds: string[];     // 사용자가 수동으로 선택/해제한 카메라 아이디
  hasInteractedWithTime: boolean;  // 탐색 시간 설정과 상호작용했는지 여부
  _shouldClearMapSelection: boolean; // [내부용] CLEAR 버튼 클릭 시 지도의 선택 상태를 강제 해제하기 위한 플래그


  // --- 액션 (Actions) ---
  fetchHistory: () => Promise<void>;           // 외부 API로부터 탐색 이력 로드
  fetchCameras: () => Promise<void>;           // 외부 API로부터 CCTV 목록 로드
  setQuery: (query: string) => void;           // 검색어 업데이트
  setStartDateTime: (dt: string) => void;     // 시작 시간 업데이트
  setEndDateTime: (dt: string) => void;       // 종료 시간 업데이트
  setUseCurrentTime: (use: boolean) => void;  // 실시간 모드 토글
  setIsDrawingMode: (mode: boolean) => void;  // 그리기 모드 토글
  addCircle: (circle: CircleSelection) => void;// 탐색 구역 추가
  removeCircle: (id: string) => void;          // 탐색 구역 제거
  updateCircleRadius: (id: string, radius: number) => void; // 구역 크기 조절
  clearCircles: () => void;                    // 모든 구역 초기화
  setSelectedCctvIds: (ids: string[]) => void; // 선택된 CCTV 목록 일괄 업데이트
  toggleCctvSelection: (id: string) => void;   // 특정 CCTV 선택 상태 반전
  selectAllCctv: () => void;                   // 모든 온라인 CCTV 선택
  deselectAllCctv: () => void;                 // 모든 CCTV 선택 해제
  startSearch: () => Promise<string | void>;   // 백엔드에 탐색 시작 요청 전송
  stopSearch: (searchId?: string) => Promise<void>; // 탐색 세션 중단 요청
  addRealtimeCandidate: (candidate: Candidate) => void; // 실시간 결과 추가
  setPastCandidates: (candidates: Candidate[]) => void;  // 과거 결과 일괄 설정
  addPastCandidate: (candidate: Candidate) => void;      // 과거 결과 단일 추가
  setIsExploring: (isExploring: boolean) => void;        // 실시간 분석 상태 설정
  fetchPastCandidates: (searchId: string) => Promise<void>; // 특정 세션의 결과 로드
  addToHistory: (entry: SearchHistory) => void;          // 탐색 이력 추가
  restoreFromHistory: (entry: SearchHistory) => void;    // 특정 이력으로 설정 복원
  toggleManualOverride: (id: string) => void;            // 수동 오버라이드 상태 반전
  setHasInteractedWithTime: (interacted: boolean) => void; // 시간 상호작용 상태 설정
  clearManualOverrides: () => void;                      // 수동 오버라이드 초기화

  clearSearchResults: () => void;                        // 현재 결과 목록 비우기
  toggleFavorite: (id: string) => void;                  // 즐겨찾기 상태 반전
  resetStore: () => void;                                // 스토어 모든 상태 초기화
}

// Zustand 스토어 생성 및 영속성(Persist) 설정
export const useSearchStore = create<SearchStore>()(
  persist(
    (set, get) => ({
      // 초기 기본값 설정
      query: "",
      startDateTime: getKstDateTime(-12),
      endDateTime: getKstDateTime(0),
      useCurrentTime: false,


      circles: [],
      selectedCctvIds: [],
      isDrawingMode: false,
      isSearching: false,
      isExploring: false,
      currentSearchId: null,
      activeHistoryId: null,
      realtimeCandidates: [],
      pastCandidates: [],
      searchHistory: [],
      favorites: [],
      // 개발 환경일 때만 데모 데이터 사용
      cameras: process.env.NODE_ENV === 'development' ? DEMO_CAMERAS : [],
      manualOverrideIds: [],
      hasInteractedWithTime: false,
      _shouldClearMapSelection: false,

      // 서버로부터 최신 CCTV 목록을 가져와 매핑
      fetchCameras: async () => {
        try {
          const { default: api } = await import("@/lib/api");
          const response: any = await api.get("/api/v1/cctv/");
          if (Array.isArray(response)) {
            const mapped: CCTVCamera[] = response.map((item: any) => ({
              id: item.cctv_id,
              db_id: item.id,
              label: item.label || "",
              // 지도(MapView)상의 이미지 좌표 계산 루틴
              lat: 37.5665 + (50 - item.y_pos) * 0.0001,
              lng: 126.978 + (item.x_pos - 50) * 0.00012,
              x_pos: item.x_pos,
              y_pos: item.y_pos,
              location: item.location,
              status: item.status as any,
              cctv_url: item.cctv_url,
              is_active: item.is_active,
            }));
            if (mapped.length > 0) {
              set({ cameras: mapped });
            } else if (process.env.NODE_ENV === 'development') {
              // API 데이터가 비어있어도 개발 환경이라면 데모 데이터 유지 (초기화 방지)
              set({ cameras: DEMO_CAMERAS });
            } else {
              set({ cameras: [] });
            }
          }
        } catch (error) {
          console.error("CCTV 목록 로드 실패:", error);
          if (process.env.NODE_ENV === 'development') {
            set({ cameras: DEMO_CAMERAS });
          }
        }
      },

      // 과거 탐색 이력을 API를 통해 로드
      fetchHistory: async () => {
        try {
          const { default: api } = await import("@/lib/api");
          const response: any = await api.get("/api/v1/search/history");
          if (Array.isArray(response)) {
            const mappedHistory: SearchHistory[] = response.map((item: any) => {
              const filters = item.filters ? (typeof item.filters === 'string' ? JSON.parse(item.filters) : item.filters) : {};
              return {
                id: item.search_id,
                query: item.raw_text || item.prompt,
                startAtIso: filters.start_time ? filters.start_time.slice(0, 16) : "",
                endAtIso: filters.end_time ? filters.end_time.slice(0, 16) : null,
                selectedCctvIds: filters.cctv_ids || [],
                circles: [],
                createdAt: item.created_at,
              };
            });
            set({ searchHistory: mappedHistory });
          }
        } catch (error) {
          console.error("탐색 이력 로드 실패:", error);
        }
      },

      setQuery: (query) => set({ query, activeHistoryId: null }),
      setStartDateTime: (dt) => set({ startDateTime: dt }),
      setEndDateTime: (dt) => set({ endDateTime: dt }),
      setUseCurrentTime: (use) => set({ useCurrentTime: use }),
      setIsDrawingMode: (mode) => set({ isDrawingMode: mode, activeHistoryId: null }),
      addCircle: (circle) => set(() => ({ circles: [circle] })),
      removeCircle: (id) => set((state) => ({ circles: state.circles.filter((c) => c.id !== id) })),
      updateCircleRadius: (id, radius) => set((state) => ({
        circles: state.circles.map((c) => c.id === id ? { ...c, radius } : c),
      })),
      clearCircles: () => set({ circles: [], selectedCctvIds: [], manualOverrideIds: [], activeHistoryId: null }),

      setSelectedCctvIds: (ids) => set((state) => ({
        selectedCctvIds: ids.filter(id => {
          const cam = state.cameras.find(c => c.id === id);
          return cam ? cam.status === "online" : true;
        })
      })),
      toggleCctvSelection: (id) => set((state) => ({
        selectedCctvIds: state.selectedCctvIds.includes(id)
          ? state.selectedCctvIds.filter((i) => i !== id)
          : [...state.selectedCctvIds, id],
      })),
      selectAllCctv: () => set((state) => ({
        selectedCctvIds: state.cameras.filter((c) => c.status === "online").map((c) => c.id)
      })),
      deselectAllCctv: () => set({
        selectedCctvIds: [],
        manualOverrideIds: [],
        circles: [],
        _shouldClearMapSelection: false
      }),
      toggleManualOverride: (id) => set((state) => ({
        manualOverrideIds: state.manualOverrideIds.includes(id)
          ? state.manualOverrideIds.filter((i) => i !== id)
          : [...state.manualOverrideIds, id],
      })),
      setHasInteractedWithTime: (interacted) => set({ hasInteractedWithTime: interacted }),
      clearManualOverrides: () => set({ manualOverrideIds: [] }),


      // 백엔드에 새 탐색 세션 시작을 요청
      startSearch: async () => {
        const state = get();
        try {
          const { default: api } = await import("@/lib/api");

          // 실제 요청 보내기 전 온라인 상태인 카메라만 필터링 (최종 검증)
          const onlineSelectedCctvIds = state.selectedCctvIds.filter(id => {
            const cam = state.cameras.find(c => c.id === id);
            return cam?.status === "online";
          });

          if (onlineSelectedCctvIds.length === 0) {
            alert("선택된 CCTV 중 온라인 상태인 카메라가 없습니다.");
            return;
          }

          const response: any = await api.post("/api/v1/search/start", {
            search_id: `search-${Date.now()}`,
            search_params: {
              raw_text: state.query,
              request_time: new Date().toISOString(),
              time_range: {
                search_start_time: state.startDateTime,
                search_end_time: state.useCurrentTime
                  ? new Date(new Date().getTime() + (9 * 60 * 60 * 1000)).toISOString().slice(0, 16)
                  : state.endDateTime
              },
              cctv_ids: onlineSelectedCctvIds
            }
          });

          const newId = response.search_id;
          console.log("새 탐색 세션 ID:", newId);

          set({
            isSearching: true,
            isExploring: true,
            currentSearchId: newId,
            realtimeCandidates: [],
            pastCandidates: [],
          });
          await state.fetchHistory();
          return newId;
        } catch (error) {
          console.error("탐색 시작 요청 실패:", error);
          alert("탐색 시작 요청 중 오류가 발생했습니다.");
        }
      },

      // 탐색 세션 중단 요청 및 관련 상태 초기화
      stopSearch: async (searchId?: string) => {
        const state = get();
        const targetId = searchId || state.currentSearchId;
        try {
          const { default: api } = await import("@/lib/api");
          if (targetId) {
            await api.post("/api/v1/search/stop", {
              search_id: targetId
            });
          }
        } catch (error) {
          console.error("탐색 중단 요청 실패:", error);
        }

        set({
          isSearching: false,
          isExploring: false,
          currentSearchId: null,
          query: "",
          circles: [],
          selectedCctvIds: [],
          manualOverrideIds: []
        });
      },

      addRealtimeCandidate: (candidate) => set((state) => ({
        realtimeCandidates: [...state.realtimeCandidates, candidate],
      })),

      setPastCandidates: (candidates) => set({ pastCandidates: candidates }),

      addPastCandidate: (candidate) => set((state) => ({
        pastCandidates: [...state.pastCandidates, candidate],
      })),

      setIsExploring: (isExploring) => set({ isExploring }),

      // 실시간 통신 외에, 특정 세션의 모든 DB 후보 데이터를 일괄 조회
      fetchPastCandidates: async (searchId) => {
        try {
          const { default: api } = await import("@/lib/api");
          const response: any = await api.get(`/api/v1/search/${searchId}/candidates`);
          if (Array.isArray(response)) {
            const API_BASE = process.env.NEXT_PUBLIC_API_BASE || '';

            const mapped: Candidate[] = response.map((item: any) => {
              const firstImage = (item.images && item.images.length > 0) ? item.images[0] : null;
              const firstClip = (item.clips && item.clips.length > 0) ? item.clips[0] : null;

              const thumbnailPath = firstImage?.web_image_path;
              const videoPath = firstClip?.web_clip_path;

              // 백엔드 스키마와 프론트엔드 타입 간의 필드 명칭 조정
              const displayCameraName = item.label || item.cctv_id || "알 수 없는 카메라";
              const actualTime = firstClip?.clip_start_time || item.seen_at;

              return {
                id: item.event_uid,
                dbId: item.id,
                cameraId: item.cctv_id,
                cameraName: displayCameraName,
                timestampIso: actualTime,
                similarity: item.siglip_score ?? 0,
                thumbnailUrl: thumbnailPath ? (thumbnailPath.startsWith("/storage") ? `${API_BASE}${thumbnailPath}` : thumbnailPath) : "https://placehold.co/400x225?text=No+Thumbnail",
                videoUrl: videoPath ? (videoPath.startsWith("/storage") ? `${API_BASE}${videoPath}` : videoPath) : undefined,
                clipRange: {
                  startIso: actualTime,
                  endIso: firstClip?.clip_end_time || item.seen_at
                },
                duration: firstClip?.duration_sec
              };
            });
            set({ pastCandidates: mapped });
          }
        } catch (error) {
          console.error("과거 후보군 로드 실패:", error);
        }
      },

      addToHistory: (entry) => set((state) => ({
        searchHistory: [entry, ...state.searchHistory].slice(0, 10),
      })),

      // 과거 이력을 선택했을 때 해당 시점의 모든 설정을 화면으로 복원
      restoreFromHistory: (entry) => set((state) => ({
        query: entry.query,
        startDateTime: entry.startAtIso,
        endDateTime: entry.endAtIso || "",
        useCurrentTime: entry.endAtIso === null,
        circles: entry.circles || [],
        manualOverrideIds: entry.selectedCctvIds || [],
        selectedCctvIds: entry.selectedCctvIds || [],
        hasInteractedWithTime: true,
        activeHistoryId: entry.id,

      })),

      toggleFavorite: (candidateId: string) => set((state) => ({
        favorites: state.favorites.includes(candidateId)
          ? state.favorites.filter((id) => id !== candidateId)
          : [...state.favorites, candidateId],
      })),

      clearSearchResults: () => set({ realtimeCandidates: [], pastCandidates: [] }),

      resetStore: () => set({
        query: "",
        startDateTime: getKstDateTime(-12),
        endDateTime: getKstDateTime(0),
        useCurrentTime: false,
        circles: [],
        selectedCctvIds: [],
        manualOverrideIds: [],
        hasInteractedWithTime: false,
        _shouldClearMapSelection: false,

        isSearching: false,
        currentSearchId: null,
        activeHistoryId: null,
        realtimeCandidates: [],
        pastCandidates: [],
      }),
    }),
    {
      name: "mia-search-store-v6",




      // 브라우저 로컬 저장소에 저장될 상태 범위 정의 (새로고침 시 유지)
      // 세선 스토리지를 사용하여 브라우저 종료 시 탐색 상태 초기화 (리뷰 반영)
      partialize: (state) => ({
        searchHistory: state.searchHistory,
        favorites: state.favorites,
        currentSearchId: state.currentSearchId,
        pastCandidates: state.pastCandidates,
        realtimeCandidates: state.realtimeCandidates,
        selectedCctvIds: state.selectedCctvIds,
        isSearching: state.isSearching,
        isExploring: state.isExploring,
        query: state.query,
        startDateTime: state.startDateTime,
        endDateTime: state.endDateTime,
        useCurrentTime: state.useCurrentTime,
      }),
      storage: createJSONStorage(() => sessionStorage),
    }
  )
);

