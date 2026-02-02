"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";
import type {
  CCTVCamera,
  CircleSelection,
  SearchHistory,
  Candidate,
} from "./types";

// Demo CCTV cameras (Synced with actual DB records)
export const DEMO_CAMERAS: CCTVCamera[] = [
  { id: "CAM01", name: "정문 입구 CCTV", x_pos: 15.50, y_pos: 45.20, status: "online", location_name: "본관 1층 정문" },
  { id: "CAM02", name: "후문 주차장 CCTV", x_pos: 62.10, y_pos: 12.40, status: "online", location_name: "주장장 B구역" },
  { id: "CAM03", name: "중앙 로비 CCTV", x_pos: 40.00, y_pos: 50.00, status: "online", location_name: "본관 엘리베이터 앞" },
];

export const DEMO_PAST_CANDIDATES: Candidate[] = [
  {
    id: "past-001",
    cameraId: "CAM01",
    cameraName: "정문 입구 CCTV",
    timestampIso: "2026-01-23T14:32:15",
    similarity: 0.92,
    thumbnailUrl: "/api/placeholder/120/80",
    clipRange: { startIso: "2026-01-23T14:32:10", endIso: "2026-01-23T14:32:20" },
  },
  {
    id: "past-002",
    cameraId: "CAM03",
    cameraName: "중앙 로비 CCTV",
    timestampIso: "2026-01-23T14:28:45",
    similarity: 0.87,
    thumbnailUrl: "/api/placeholder/120/80",
    clipRange: { startIso: "2026-01-23T14:28:40", endIso: "2026-01-23T14:28:50" },
  },
  {
    id: "past-003",
    cameraId: "CAM02",
    cameraName: "후문 주차장 CCTV",
    timestampIso: "2026-01-23T14:25:30",
    similarity: 0.78,
    thumbnailUrl: "/api/placeholder/120/80",
    clipRange: { startIso: "2026-01-23T14:25:25", endIso: "2026-01-23T14:25:35" },
  },
];

interface SearchStore {
  query: string;
  startDateTime: string;
  endDateTime: string;
  useCurrentTime: boolean;
  circles: CircleSelection[];
  selectedCctvIds: string[];
  isDrawingMode: boolean;
  isSearching: boolean;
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
  stopSearch: () => void;
  addRealtimeCandidate: (candidate: Candidate) => void;
  setPastCandidates: (candidates: Candidate[]) => void;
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
      currentSearchId: null,
      activeHistoryId: null,
      realtimeCandidates: [],
      pastCandidates: [],
      searchHistory: [],
      favorites: [],
      cameras: DEMO_CAMERAS,
      manualOverrideIds: [],

      fetchCameras: async () => {
        try {
          const { default: api } = await import("@/lib/api");
          const response: any = await api.get("/api/v1/cctv/");
          if (Array.isArray(response)) {
            const mapped: CCTVCamera[] = response.map((item: any) => ({
              id: item.cctv_id,
              db_id: item.id,
              name: item.name,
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
            // Only update if we actually got results to prevent blanking during load
            if (mapped.length > 0) {
              set({ cameras: mapped });
            } else {
              // If DB is empty, use DEMO for visual check or keep empty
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
                query: item.prompt,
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
              time_range: {
                start_time: state.startDateTime,
                end_time: state.useCurrentTime ? new Date().toISOString() : state.endDateTime
              },
              cctv_ids: onlineSelectedCctvIds
            }
          });

          const newId = response.search_id;
          console.log("New Search ID:", newId);

          set({
            isSearching: true,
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

      stopSearch: async () => {
        const state = get();
        try {
          const { default: api } = await import("@/lib/api");
          if (state.currentSearchId) {
            await api.post("/api/v1/search/stop", {
              search_id: state.currentSearchId
            });
          }
        } catch (error) {
          console.error("Failed to notify back-end of search stop:", error);
        }

        set({
          isSearching: false,
          currentSearchId: null,
          query: "", // 탐색 중단 시 프롬프트 초기화
          circles: [],
          selectedCctvIds: [],
          manualOverrideIds: []
        });
      },
      addRealtimeCandidate: (candidate) => set((state) => ({
        realtimeCandidates: [candidate, ...state.realtimeCandidates],
      })),
      setPastCandidates: (candidates) => set({ pastCandidates: candidates }),
      fetchPastCandidates: async (searchId) => {
        try {
          const { default: api } = await import("@/lib/api");
          const response: any = await api.get(`/api/v1/search/candidates/${searchId}`);
          if (Array.isArray(response)) {
            // Use the API base URL from env or default
            const API_BASE = process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8000';

            const mapped: Candidate[] = response.map((item: any) => {
              const thumbnailPath = (item.images && item.images.length > 0) ? item.images[0].image_path : null;
              const videoPath = (item.clips && item.clips.length > 0) ? item.clips[0].clip_path : null;

              // DB의 label 값이 item.cctv.name으로 매핑되어 내려옴
              const displayCameraName = item.cctv?.name || item.cctv_id || "알 수 없는 카메라";

              return {
                id: item.candidate_uuid || `past-${item.id}`,
                dbId: item.id,
                cameraId: item.cctv_id,
                cameraName: displayCameraName,
                timestampIso: item.seen_at,
                similarity: item.top_score ?? 0,
                thumbnailUrl: thumbnailPath ? (thumbnailPath.startsWith("/storage") ? `${API_BASE}${thumbnailPath}` : thumbnailPath) : "/api/placeholder/120/80",
                videoUrl: videoPath ? (videoPath.startsWith("/storage") ? `${API_BASE}${videoPath}` : videoPath) : undefined,
                clipRange: (item.clips && item.clips.length > 0) ? {
                  startIso: item.clips[0].clip_start_time || item.seen_at,
                  endIso: item.clips[0].clip_end_time || item.seen_at
                } : { startIso: item.seen_at, endIso: item.seen_at },
                duration: item.clips?.[0]?.duration_sec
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
