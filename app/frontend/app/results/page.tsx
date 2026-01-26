"use client";

import { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useSearchStore, DEMO_PAST_CANDIDATES } from "@/lib/store";
import type { Candidate } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  ArrowLeft,
  Video,
  Clock,
  Camera,
  ChevronDown,
  ChevronUp,
  SlidersHorizontal,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { CandidatePopup } from "@/components/popup/candidate-popup";

type SortOption = "similarity" | "time";

export default function ResultsPage() {
  const router = useRouter();
  const {
    query,
    startDateTime,
    endDateTime,
    useCurrentTime,
    selectedCctvIds,
    isSearching,
    realtimeCandidates,
    pastCandidates,
    stopSearch,
  } = useSearchStore();

  const [sortBy, setSortBy] = useState<SortOption>("similarity");
  const [showLowSimilarity, setShowLowSimilarity] = useState(false);
  const [selectedCandidate, setSelectedCandidate] = useState<Candidate | null>(
    null
  );
  const [popupType, setPopupType] = useState<"realtime" | "past">("past");
  const [popupWindow, setPopupWindow] = useState<Window | null>(null);

  const SIMILARITY_THRESHOLD = 0.6;

  // Simulate receiving realtime candidates
  useEffect(() => {
    if (!isSearching) return;

    const cameras = ["cam-001", "cam-002", "cam-003", "cam-007"];
    const cameraNames = ["중앙광장 A", "중앙광장 B", "동문 입구", "어린이 놀이터"];

    const interval = setInterval(() => {
      const store = useSearchStore.getState();
      const randomIndex = Math.floor(Math.random() * cameras.length);
      const newCandidate: Candidate = {
        id: `rt-${Date.now()}`,
        cameraId: cameras[randomIndex],
        cameraName: cameraNames[randomIndex],
        timestampIso: new Date().toISOString(),
        similarity: 0.65 + Math.random() * 0.3,
        thumbnailUrl: "/api/placeholder/120/80",
        clipRange: {
          startIso: new Date().toISOString(),
          endIso: new Date(Date.now() + 5000).toISOString(),
        },
      };
      store.addRealtimeCandidate(newCandidate);
    }, 5000);

    return () => clearInterval(interval);
  }, [isSearching]);

  // Sort candidates
  const sortCandidates = (candidates: Candidate[]) => {
    return [...candidates].sort((a, b) => {
      if (sortBy === "similarity") {
        return b.similarity - a.similarity;
      }
      return (
        new Date(b.timestampIso).getTime() - new Date(a.timestampIso).getTime()
      );
    });
  };

  const highSimilarityCandidates = pastCandidates.filter(
    (c) => c.similarity >= SIMILARITY_THRESHOLD
  );
  const lowSimilarityCandidates = pastCandidates.filter(
    (c) => c.similarity < SIMILARITY_THRESHOLD
  );

  const sortedHighSimilarity = sortCandidates(highSimilarityCandidates);
  const sortedLowSimilarity = sortCandidates(lowSimilarityCandidates);
  const sortedRealtime = sortCandidates(realtimeCandidates);

  // Open candidate in popup
  const openCandidatePopup = useCallback(
    (candidate: Candidate, type: "realtime" | "past") => {
      // Store candidate info for popup
      const candidateData = encodeURIComponent(JSON.stringify(candidate));
      const popupUrl = `/popup?candidate=${candidateData}&type=${type}`;

      // Try to open popup
      const popup = window.open(
        popupUrl,
        `candidate-${candidate.id}`,
        "width=900,height=700,resizable=yes,scrollbars=yes"
      );

      if (popup) {
        setPopupWindow(popup);
      } else {
        // Fallback to modal
        setSelectedCandidate(candidate);
        setPopupType(type);
      }
    },
    []
  );

  const formatTime = (isoString: string) => {
    try {
      return new Date(isoString).toLocaleTimeString("ko-KR", {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      });
    } catch {
      return isoString;
    }
  };

  const formatDateTime = (isoString: string) => {
    if (!isoString) return "미설정";
    try {
      return new Date(isoString).toLocaleString("ko-KR");
    } catch {
      return isoString;
    }
  };

  const handleBack = () => {
    router.push("/");
  };

  const handleStopSearch = () => {
    stopSearch();
    router.push("/");
  };

  return (
    <main className="flex flex-col h-screen w-full bg-background">
      {/* Header */}
      <header className="flex items-center justify-between px-6 py-4 border-b border-border bg-card">
        <div className="flex items-center gap-4">
          <Button
            variant="ghost"
            size="icon"
            onClick={handleBack}
            aria-label="뒤로 가기"
          >
            <ArrowLeft className="w-5 h-5" />
          </Button>
          <div>
            <h1 className="text-lg font-semibold">탐색 결과</h1>
            <p className="text-sm text-muted-foreground line-clamp-1 max-w-md">
              {query || "설명 없음"}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-6">
          {/* Search summary */}
          <div className="flex items-center gap-4 text-sm text-muted-foreground">
            <div className="flex items-center gap-1">
              <Clock className="w-4 h-4" />
              <span>
                {formatDateTime(startDateTime)} ~{" "}
                {useCurrentTime ? "현재" : formatDateTime(endDateTime)}
              </span>
            </div>
            <div className="flex items-center gap-1">
              <Camera className="w-4 h-4" />
              <span>CCTV {selectedCctvIds.length}대</span>
            </div>
          </div>

          {/* Search status */}
          {isSearching ? (
            <Button
              variant="destructive"
              onClick={handleStopSearch}
              className="gap-2"
            >
              <span className="animate-pulse">●</span>
              탐색 종료
            </Button>
          ) : (
            <Button variant="secondary" onClick={handleBack}>
              새 탐색
            </Button>
          )}
        </div>
      </header>

      {/* Content - Left/Right layout */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left: Realtime candidates */}
        <div className="w-1/2 border-r border-border flex flex-col">
          <div className="px-4 py-3 border-b border-border bg-card/50 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Video className="w-4 h-4 text-primary" />
              <h2 className="font-medium">실시간 후보</h2>
              {isSearching && (
                <span className="relative flex h-2 w-2 ml-1">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-primary opacity-75" />
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-primary" />
                </span>
              )}
            </div>
            <span className="text-sm text-muted-foreground">
              {realtimeCandidates.length}건
            </span>
          </div>

          <ScrollArea className="flex-1">
            <div className="p-4 space-y-3">
              {sortedRealtime.length === 0 ? (
                <div className="text-center py-12 text-muted-foreground">
                  {isSearching
                    ? "실시간 후보를 찾는 중..."
                    : "실시간 후보가 없습니다"}
                </div>
              ) : (
                sortedRealtime.map((candidate) => (
                  <CandidateCard
                    key={candidate.id}
                    candidate={candidate}
                    onClick={() => openCandidatePopup(candidate, "realtime")}
                    formatTime={formatTime}
                  />
                ))
              )}
            </div>
          </ScrollArea>
        </div>

        {/* Right: Past candidates */}
        <div className="w-1/2 flex flex-col">
          <div className="px-4 py-3 border-b border-border bg-card/50 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Clock className="w-4 h-4 text-primary" />
              <h2 className="font-medium">과거 후보</h2>
            </div>
            <div className="flex items-center gap-3">
              <span className="text-sm text-muted-foreground">
                {pastCandidates.length}건
              </span>
              <Select
                value={sortBy}
                onValueChange={(v) => setSortBy(v as SortOption)}
              >
                <SelectTrigger className="w-32 h-8" aria-label="정렬 기준">
                  <SlidersHorizontal className="w-3 h-3 mr-1" />
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="similarity">유사도순</SelectItem>
                  <SelectItem value="time">시간순</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>

          <ScrollArea className="flex-1">
            <div className="p-4 space-y-3">
              {/* High similarity candidates */}
              {sortedHighSimilarity.map((candidate) => (
                <CandidateCard
                  key={candidate.id}
                  candidate={candidate}
                  onClick={() => openCandidatePopup(candidate, "past")}
                  formatTime={formatTime}
                />
              ))}

              {/* Low similarity toggle */}
              {sortedLowSimilarity.length > 0 && (
                <div className="pt-2">
                  <button
                    type="button"
                    className="w-full flex items-center justify-center gap-2 py-2 text-sm text-muted-foreground hover:text-foreground transition-colors"
                    onClick={() => setShowLowSimilarity(!showLowSimilarity)}
                    aria-expanded={showLowSimilarity}
                  >
                    {showLowSimilarity ? (
                      <ChevronUp className="w-4 h-4" />
                    ) : (
                      <ChevronDown className="w-4 h-4" />
                    )}
                    낮은 정확도 항목 {sortedLowSimilarity.length}개
                    {showLowSimilarity ? " 접기" : " 펼치기"}
                  </button>

                  {showLowSimilarity && (
                    <div className="space-y-3 mt-3 opacity-70">
                      {sortedLowSimilarity.map((candidate) => (
                        <CandidateCard
                          key={candidate.id}
                          candidate={candidate}
                          onClick={() => openCandidatePopup(candidate, "past")}
                          formatTime={formatTime}
                        />
                      ))}
                    </div>
                  )}
                </div>
              )}

              {pastCandidates.length === 0 && (
                <div className="text-center py-12 text-muted-foreground">
                  과거 후보가 없습니다
                </div>
              )}
            </div>
          </ScrollArea>
        </div>
      </div>

      {/* Fallback modal */}
      {selectedCandidate && (
        <CandidatePopup
          candidate={selectedCandidate}
          type={popupType}
          onClose={() => setSelectedCandidate(null)}
        />
      )}
    </main>
  );
}

// Candidate card component
function CandidateCard({
  candidate,
  onClick,
  formatTime,
}: {
  candidate: Candidate;
  onClick: () => void;
  formatTime: (iso: string) => string;
}) {
  const similarityPercent = (candidate.similarity * 100).toFixed(0);
  const isHighSimilarity = candidate.similarity >= 0.8;

  return (
    <button
      type="button"
      className="w-full flex gap-3 p-3 bg-card hover:bg-card/80 border border-border rounded-lg transition-colors text-left group"
      onClick={onClick}
      aria-label={`후보 상세보기: ${candidate.cameraName}, 유사도 ${similarityPercent}%`}
    >
      {/* Thumbnail */}
      <div className="relative w-24 h-16 bg-muted rounded overflow-hidden flex-shrink-0">
        <div className="absolute inset-0 flex items-center justify-center text-muted-foreground">
          <Camera className="w-6 h-6" />
        </div>
        {/* Similarity badge */}
        <div
          className={cn(
            "absolute top-1 right-1 px-1.5 py-0.5 rounded text-xs font-medium",
            isHighSimilarity
              ? "bg-success text-primary-foreground"
              : candidate.similarity >= 0.6
                ? "bg-warning text-primary-foreground"
                : "bg-muted-foreground text-primary-foreground"
          )}
        >
          {similarityPercent}%
        </div>
      </div>

      {/* Info */}
      <div className="flex-1 min-w-0">
        <p className="font-medium text-foreground group-hover:text-primary transition-colors truncate">
          {candidate.cameraName}
        </p>
        <p className="text-xs text-muted-foreground mt-1">
          {formatTime(candidate.timestampIso)}
        </p>
        <p className="text-xs text-muted-foreground">
          ID: {candidate.cameraId}
        </p>
      </div>
    </button>
  );
}
