"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";
import type {
  CCTVCamera,
  CircleSelection,
  SearchHistory,
  Candidate,
} from "./types";

export type { Candidate, CCTVCamera, CircleSelection, SearchHistory };

// Demo CCTV cameras (Synced with actual DB records)
export const DEMO_CAMERAS: CCTVCamera[] = [
  { id: "CAM01", label: "정문 입구 CCTV", x_pos: 15.50, y_pos: 45.20, status: "online", location_name: "본관 1층 정문" },
  { id: "CAM02", label: "후문 주차장 CCTV", x_pos: 62.10, y_pos: 12.40, status: "online", location_name: "주장장 B구역" },
  { id: "CAM03", label: "중앙 로비 CCTV", x_pos: 40.00, y_pos: 50.00, status: "online", location_name: "본관 엘리베이터 앞" },
];

export const DEMO_PAST_CANDIDATES: Candidate[] = [];

interface SearchStore {
  query: string;
  startDateTime: string;
  endDateTime: string;
  useCurrentTime: boolean;
  circles: CircleSelection[];
  selectedCctvIds: string[];
  isDrawingMode: boolean;
  isSearching: boolean; // 사용자 인터페이스 상에서 탐색이 가동 중인지 여부
  isExploring: boolean; // 데이터가 실시간으로 수집 중인지 여부 (수집 완료 신호 수신 시 false가 됨)
  currentSearchId: string | null;
  activeHistoryId: string | null; // Tracks which history entry is selected
  realtimeCandidates: Candidate[];
  pastCandidates: Candidate[];
  searchHistory: SearchHistory[];
  favorites: string[];
  cameras: CCTVCamera[];
  manualOverrideIds: string[]; // Set of IDs that were manually clicked to flip their state

  fetchHistory: () => Promise<void>;
  fetchCameras: () => Promise<void>;
  setQuery: (query: string) => void;
  setStartDateTime: (dt: string) => void;
  setEndDateTime: (dt: string) => void;
  setUseCurrentTime: (use: boolean) => void;
  setIsDrawingMode: (mode: boolean) => void;
  addCircle: (circle: CircleSelection) => void;
  removeCircle: (id: string) => void;
  updateCircleRadius: (id: string, radius: number) => void;
  clearCircles: () => void;
  setSelectedCctvIds: (ids: string[]) => void;
  toggleCctvSelection: (id: string) => void;
  selectAllCctv: () => void;
  deselectAllCctv: () => void;
  startSearch: () => Promise<string | void>;
  stopSearch: (searchId?: string) => Promise<void>;
  addRealtimeCandidate: (candidate: Candidate) => void;
  setPastCandidates: (candidates: Candidate[]) => void;
  addPastCandidate: (candidate: Candidate) => void;
  setIsExploring: (isExploring: boolean) => void;
  fetchPastCandidates: (searchId: string) => Promise<void>;
  addToHistory: (entry: SearchHistory) => void;
  restoreFromHistory: (entry: SearchHistory) => void;
  toggleManualOverride: (id: string) => void;
  clearManualOverrides: () => void;
  clearSearchResults: () => void;
  toggleFavorite: (id: string) => void;
  resetStore: () => void;
}

export const useSearchStore = create<SearchStore>()(
  persist(
    (set, get) => ({
      query: "",
      startDateTime: (() => {
        const now = new Date();
        now.setDate(now.getDate() - 1);
        return now.toISOString().slice(0, 16);
      })(),
      endDateTime: new Date().toISOString().slice(0, 16),
      useCurrentTime: true,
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

      fetchCameras: async () => {
        try {
          const { default: api } = await import("@/lib/api");
          const response: any = await api.get("/api/v1/cctv/");
          if (Array.isArray(response)) {
            const mapped: CCTVCamera[] = response.map((item: any) => ({
              id: item.cctv_id,
              db_id: item.id,
              label: item.label || "",
              // Calibrated mapping for MapView zoom 15/16
              // 50% is the center (37.5665, 126.978)
              // Lat (Y): Inverse relation (top is 0%, bottom is 100%)
              lat: 37.5665 + (50 - item.y_pos) * 0.0001,
              // Lng (X): Normal relation (left is 0%, right is 100%)
              lng: 126.978 + (item.x_pos - 50) * 0.00012,
              x_pos: item.x_pos,
              y_pos: item.y_pos,
              status: item.status as any,
              is_active: item.is_active,
            }));
            if (mapped.length > 0) {
              set({ cameras: mapped });
            } else {
              // If DB is empty, use empty array in production, but we can keep DEMO for local dev if needed
              // However, user specifically asked to remove them from production.
              set({ cameras: [] });
            }
          }
        } catch (error) {
          console.error("Failed to fetch cameras:", error);
        }
      },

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
                startAtIso: filters.start_time || "",
                endAtIso: filters.end_time || null,
                selectedCctvIds: filters.cctv_ids || [],
                circles: [],
                createdAt: item.created_at,
              };
            });
            set({ searchHistory: mappedHistory });
          }
        } catch (error) {
          console.error("Failed to fetch search history:", error);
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
      // CCTV 아이디 목록 설정 (온라인 상태인 카메라만 필터링하여 저장)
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
      // 모든 CCTV 선택 (온라인 상태인 것만 골라서 선택)
      selectAllCctv: () => set((state) => ({
        selectedCctvIds: state.cameras.filter((c) => c.status === "online").map((c) => c.id)
      })),
      deselectAllCctv: () => set({ selectedCctvIds: [], manualOverrideIds: [] }),
      toggleManualOverride: (id) => set((state) => ({
        manualOverrideIds: state.manualOverrideIds.includes(id)
          ? state.manualOverrideIds.filter((i) => i !== id)
          : [...state.manualOverrideIds, id],
      })),
      clearManualOverrides: () => set({ manualOverrideIds: [] }),

      startSearch: async () => {
        const state = get();
        try {
          const { default: api } = await import("@/lib/api");

          // 탐색 시작 시 온라인 상태인 카메라만 최종 선별하여 요청 데이터 생성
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
                search_end_time: state.useCurrentTime ? new Date().toISOString().slice(0, 16) : state.endDateTime
              },
              cctv_ids: onlineSelectedCctvIds
            }
          });

          const newId = response.search_id;
          console.log("New Search ID:", newId);

          set({
            isSearching: true,    // 탐색 UI 활성화
            isExploring: true,    // 실시간 수집 상태 시작
            currentSearchId: newId,
            realtimeCandidates: [],
            pastCandidates: [],
          });
          await state.fetchHistory();
          return newId;
        } catch (error) {
          console.error("Back-end search request failed:", error);
          alert("Search request failed.");
        }
      },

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
          console.error("Failed to notify back-end of search stop:", error);
        }

        set({
          isSearching: false,  // 탐색 UI 비활성화
          isExploring: false,  // 수집 상태 종료
          currentSearchId: null,
          query: "", // 탐색 중단 시 프롬프트 초기화
          circles: [],
          selectedCctvIds: [],
          manualOverrideIds: []
        });
      },
      addRealtimeCandidate: (candidate) => set((state) => ({
        // 실시간 후보군 리스트 하단에 새 데이터 추가
        realtimeCandidates: [...state.realtimeCandidates, candidate],
      })),
      setPastCandidates: (candidates) => set({ pastCandidates: candidates }),
      addPastCandidate: (candidate) => set((state) => ({
        // 과거 후보군 리스트 하단에 새 데이터 추가 (정렬은 수집 종료 후 수행)
        pastCandidates: [...state.pastCandidates, candidate],
      })),
      setIsExploring: (isExploring) => set({ isExploring }),
      fetchPastCandidates: async (searchId) => {
        try {
          const { default: api } = await import("@/lib/api");
          const response: any = await api.get(`/api/v1/search/${searchId}/candidates`);
          if (Array.isArray(response)) {
            const API_BASE = process.env.NEXT_PUBLIC_API_BASE || '';

            const mapped: Candidate[] = response.map((item: any) => {
              // CandidateRead 스키마 기반 매핑
              const firstImage = (item.images && item.images.length > 0) ? item.images[0] : null;
              const firstClip = (item.clips && item.clips.length > 0) ? item.clips[0] : null;

              const thumbnailPath = firstImage?.web_image_path;
              const videoPath = firstClip?.web_clip_path;

              const displayCameraName = item.label || item.cctv_id || "알 수 없는 카메라";

              // [사용자 요청 반영] DB의 clip_start_time을 목록에 노출할 시간으로 매칭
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
          console.error("Failed to fetch past candidates:", error);
        }
      },
      addToHistory: (entry) => set((state) => ({
        searchHistory: [entry, ...state.searchHistory].slice(0, 10),
      })),
      // 이력에서 데이터 복원 (복원 시점에 온라인인 카메라만 다시 선택)
      restoreFromHistory: (entry) => set((state) => ({
        query: entry.query,
        startDateTime: entry.startAtIso,
        endDateTime: entry.endAtIso || "",
        useCurrentTime: entry.endAtIso === null,
        selectedCctvIds: entry.selectedCctvIds.filter(id => {
          const cam = state.cameras.find(c => c.id === id);
          return cam ? cam.status === "online" : true; // DB에 없는 카메라는 일단 유지하거나 필요시 제외
        }),
        circles: entry.circles,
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
        startDateTime: (() => {
          const now = new Date();
          now.setDate(now.getDate() - 1);
          return now.toISOString().slice(0, 16);
        })(),
        endDateTime: new Date().toISOString().slice(0, 16),
        useCurrentTime: true,
        circles: [],
        selectedCctvIds: [],
        manualOverrideIds: [],
        isSearching: false,
        currentSearchId: null,
        activeHistoryId: null,
        realtimeCandidates: [],
        pastCandidates: [],
      }),
    }),
    {
      name: "mia-search-store",
      // 새로고침 시에도 유지할 상태값들 설정
      partialize: (state) => ({
        searchHistory: state.searchHistory,
        favorites: state.favorites,
        currentSearchId: state.currentSearchId,
        pastCandidates: state.pastCandidates,
        realtimeCandidates: state.realtimeCandidates,
        // query는 새로고침 시 초기화되도록 제외
        startDateTime: state.startDateTime,
        endDateTime: state.endDateTime,
        selectedCctvIds: state.selectedCctvIds,
        useCurrentTime: state.useCurrentTime,
      }),
    }
  )
);
