// CCTV Camera types
export interface CCTVCamera {
  id: string; // This might be the logical ID "C-001" or the DB ID. The frontend seems to use string IDs.
  db_id?: number; // DB primary key
  label: string;
  lat?: number; // Keeping for backward compatibility if needed, but we use x/y now
  lng?: number;
  x_pos?: number; // 0-100 percentage
  y_pos?: number; // 0-100 percentage
  location_name?: string;
  stream_url?: string;
  status: "online" | "offline" | "maintenance";
  is_active?: boolean;
}

// Circle selection for area
export interface CircleSelection {
  id: string;
  center: { lat: number; lng: number };
  radius: number; // meters
}

// Search payload
export interface SearchPayload {
  query: string;
  startAtIso: string;
  endAtIso: string | null;
  selectedCctvIds: string[];
  similarityThreshold?: number;
}

// Candidate types
export interface Candidate {
  id: string; // candidate_uuid
  dbId?: number; // DB numeric ID
  cameraId: string;
  cameraName: string;
  timestampIso: string;
  similarity: number;
  thumbnailUrl: string;
  clipRange: {
    startIso: string;
    endIso: string;
  };
  duration?: number;
  videoUrl?: string;
}

// Search history
export interface SearchHistory {
  id: string;
  query: string;
  startAtIso: string;
  endAtIso: string | null;
  selectedCctvIds: string[];
  circles: CircleSelection[];
  createdAt: string;
}

// Search state
export interface SearchState {
  isSearching: boolean;
  currentSearchId: string | null;
  realtimeCandidates: Candidate[];
  pastCandidates: Candidate[];
}

// WebSocket message types
export interface RealtimeCandidateMessage {
  type: "realtime_candidate";
  data: Candidate;
}
