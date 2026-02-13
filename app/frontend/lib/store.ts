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

/**
 * 데모용 CCTV 데이터
 * - 실제 DB 데이터가 로드되지 않았을 경우를 대비한 샘플 데이터입니다.
 */
export const DEMO_CAMERAS: CCTVCamera[] = [
  { id: "CAM-001", label: "테스트 카메라 1 (본관 정문)", x_pos: 20.0, y_pos: 30.0, status: "online", location: "본관 1층 정문" },
  { id: "CAM-002", label: "테스트 카메라 2 (주차장 입구)", x_pos: 80.0, y_pos: 40.0, status: "online", location: "주차장 B구역" },
  { id: "CAM-003", label: "중앙 로비 CCTV", x_pos: 40.0, y_pos: 50.0, status: "online", location: "본관 엘리베이터 앞" },
];

/**
 * 한국 시간(KST) 문자열 생성 유틸리티
 * @param offsetHours 현재 시간으로부터의 시간 차 (단위: 시)
 * @returns yyyy-MM-ddThh:mm 형식의 문자열
 */
const getKstDateTime = (offsetHours: number = 0) => {
  const d = new Date();
  d.setHours(d.getHours() + offsetHours);

  const pad = (n: number) => n.toString().padStart(2, '0');
  const year = d.getFullYear();
  const month = pad(d.getMonth() + 1);
  const day = pad(d.getDate());
  const hour = pad(d.getHours());
  const minute = pad(d.getMinutes());

  return `${year}-${month}-${day}T${hour}:${minute}`;
};

/**
 * 검색 세션 및 데이터 관리를 위한 전역 Zustand 스토어
 */
interface SearchStore {
  // --- 상태값 (State) ---
  query: string;               // 사용자 입력 자연어 질의문 (예: "빨간 옷을 입은 사람")
  startDateTime: string;       // 탐색 시작 시각 (ISO 포맷)
  endDateTime: string;         // 탐색 종료 시각 (ISO 포맷)
  useCurrentTime: boolean;     // '현재 시각까지' 실시간 탐색 여부
  circles: CircleSelection[];  // 지도에서 선택한 탐색 영역(원형) 정보
  selectedCctvIds: string[];   // 현재 선택 중인 CCTV들의 ID 목록
  isDrawingMode: boolean;      // 지도 위 드로잉 모드 활성화 여부
  isSearching: boolean;        // 사용자가 탐색 버튼을 눌러 결과 화면으로 진입했는지 여부
  isExploring: boolean;        // 백엔드 분석 엔진이 실제로 가동 중인지 여부
  currentSearchId: string | null;  // 진행 중인 탐색 세션의 UUID
  activeHistoryId: string | null;  // 현재 화면에 복원된 과거 이력의 ID
  realtimeCandidates: Candidate[]; // 실시간으로 수신되고 있는 발견 후보군 리스트
  pastCandidates: Candidate[];     // 과거 데이터 분석 결과물 리스트
  searchHistory: SearchHistory[];  // 사용자의 최근 탐색 기록 목록
  favorites: string[];             // 즐겨찾기(보관함)에 추가된 후보군 ID 리스트
  cameras: CCTVCamera[];           // 시스템에 등록된 전체 CCTV 리스트
  manualOverrideIds: string[];     // 자동 영역 선택 외에 사용자가 수동으로 찍은 카메라 ID
  hasInteractedWithTime: boolean;  // 사용자가 시간 설정을 건드렸는지 여부 (UI 힌트용)
  _shouldClearMapSelection: boolean; // 지도의 선택 상태를 초기화하기 위한 내부 플래그

  // --- 액션 (Actions) ---
  fetchHistory: () => Promise<void>;           // 서버에서 탐색 이력 데이터를 가져옴
  fetchCameras: () => Promise<void>;           // 서버에서 전체 CCTV 목록을 가져옴
  setQuery: (query: string) => void;           // 검색어 업데이트
  setStartDateTime: (dt: string) => void;      // 시작 시간 업데이트
  setEndDateTime: (dt: string) => void;        // 종료 시간 업데이트
  setUseCurrentTime: (use: boolean) => void;   // 실시간 모드 설정
  setIsDrawingMode: (mode: boolean) => void;   // 그리기 모드 전환
  addCircle: (circle: CircleSelection) => void;// 탐색 구역 추가
  removeCircle: (id: string) => void;          // 탐색 구역 제거
  updateCircleRadius: (id: string, radius: number) => void; // 구역 크기 조정
  clearCircles: () => void;                    // 모든 선택 구역 및 카메라 초기화
  setSelectedCctvIds: (ids: string[]) => void; // 선택된 CCTV 목록 일괄 변경
  toggleCctvSelection: (id: string) => void;   // CCTV 개별 선택/해제
  selectAllCctv: () => void;                   // 모든 카메라 선택
  deselectAllCctv: () => void;                 // 모든 카메라 해제
  startSearch: () => Promise<string | void>;   // 분석 시작 요청 (백엔드 API 호출)
  stopSearch: (searchId?: string) => Promise<void>; // 분석 중단 요청
  addRealtimeCandidate: (candidate: Candidate) => void; // 실시간 발견 보고 추가
  setPastCandidates: (candidates: Candidate[]) => void;  // 과거 결과 데이터 설정
  addPastCandidate: (candidate: Candidate) => void;      // 과거 결과 단일 추가
  setIsExploring: (isExploring: boolean) => void;        // 분석 엔진 가동 상태 업데이트
  fetchPastCandidates: (searchId: string) => Promise<void>; // 특정 세션 결과 데이터 로드
  addToHistory: (entry: SearchHistory) => void;          // 탐색 이력 로컬 추가
  restoreFromHistory: (entry: SearchHistory) => void;    // 이력 기반 설정 복원
  toggleManualOverride: (id: string) => void;            // 수동 선택 상태 토글
  setHasInteractedWithTime: (interacted: boolean) => void;
  clearManualOverrides: () => void;
  clearSearchResults: () => void;
  toggleFavorite: (id: string) => void;
  resetStore: () => void;                                // 모든 상태 초기화 (로그아웃 등)
}

/**
 * 스토어 생성 및 영속성 레이어(Persistence) 설정
 */
export const useSearchStore = create<SearchStore>()(
  persist(
    (set, get) => ({
      // 기본 초기 상태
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
      cameras: process.env.NODE_ENV === 'development' ? DEMO_CAMERAS : [],
      manualOverrideIds: [],
      hasInteractedWithTime: false,
      _shouldClearMapSelection: false,

      /**
       * DB에서 CCTV 목록을 실시간으로 가져와 지도에 표시하기 위한 데이터로 변환합니다.
       */
      fetchCameras: async () => {
        try {
          const { default: api } = await import("@/lib/api");
          const response: any = await api.get("/api/v1/cctv/");
          if (Array.isArray(response)) {
            const mapped: CCTVCamera[] = response.map((item: any) => ({
              id: item.cctv_id,
              db_id: item.id,
              label: item.label || "",
              // 백엔드의 x_pos, y_pos(%)를 지도 좌표계로 임시 매핑 (사용 환경에 맞춰 수정 필요)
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

      /**
       * 사용자의 과거 탐색 세션 기록을 서버에서 가져옵니다.
       */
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

      /**
       * 실제 분석 탐색을 시작합니다.
       * - 백엔드 엔드포인트를 호출하여 작업 할당 명령을 내립니다.
       */
      startSearch: async () => {
        const state = get();
        try {
          const { default: api } = await import("@/lib/api");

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

      /**
       * 가동 중인 탐색 세션을 중단합니다.
       */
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

      /**
       * 특정 탐색 세션에서 현재까지 발견된 모든 결과 데이터를 백엔드에서 일괄 조회합니다.
       */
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

      /**
       * 과거 이력을 선택했을 때 화면의 모든 입력값(질의어, 시간, 카메라 등)을 당시 값으로 복원합니다.
       */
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
      name: "mia-search-store",
      /**
       * 로컬 저장소에 저장할 필드들을 명시적으로 지정합니다.
       * - 보안 및 정보 최신성을 위해 sessionStorage를 사용하여 브라우저 종료 시 정리되도록 합니다.
       */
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

