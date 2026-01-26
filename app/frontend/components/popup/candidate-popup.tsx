"use client";

import { useEffect, useState, useRef } from "react";
import type { Candidate } from "@/lib/types";
import { useSearchStore, DEMO_CAMERAS } from "@/lib/store";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  X,
  Star,
  Search,
  Play,
  Pause,
  Volume2,
  VolumeX,
  Maximize2,
  Camera,
  Clock,
  MapPin,
  Info,
} from "lucide-react";
import { cn } from "@/lib/utils";

interface CandidatePopupProps {
  candidate: Candidate;
  type: "realtime" | "past";
  onClose: () => void;
}

export function CandidatePopup({
  candidate,
  type,
  onClose,
}: CandidatePopupProps) {
  const { favorites, toggleFavorite } = useSearchStore();
  const [isPlaying, setIsPlaying] = useState(type === "realtime");
  const [isMuted, setIsMuted] = useState(true);
  const [currentTime, setCurrentTime] = useState(0);
  const videoRef = useRef<HTMLVideoElement>(null);

  const isFavorite = favorites.includes(candidate.id);
  const camera = DEMO_CAMERAS.find((c) => c.id === candidate.cameraId);

  // Simulate video playback time
  useEffect(() => {
    if (!isPlaying) return;

    const interval = setInterval(() => {
      setCurrentTime((t) => {
        if (type === "past" && t >= 10) {
          return 0; // Loop for past clips
        }
        return t + 0.1;
      });
    }, 100);

    return () => clearInterval(interval);
  }, [isPlaying, type]);

  const formatTimestamp = (isoString: string) => {
    try {
      return new Date(isoString).toLocaleString("ko-KR", {
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      });
    } catch {
      return isoString;
    }
  };

  const handleFavorite = () => {
    toggleFavorite(candidate.id);
    // Notify parent window if in popup
    if (window.opener) {
      window.opener.postMessage(
        {
          type: "favorite_toggle",
          candidateId: candidate.id,
        },
        "*"
      );
    }
  };

  const handleReSearch = () => {
    // Could implement re-search functionality
    console.log("[v0] Re-search from candidate:", candidate);
  };

  return (
    <Dialog open onOpenChange={onClose}>
      <DialogContent className="max-w-4xl max-h-[90vh] overflow-hidden p-0 bg-background border-border">
        <DialogHeader className="sr-only">
          <DialogTitle>후보 상세 정보</DialogTitle>
        </DialogHeader>

        <div className="flex flex-col h-full">
          {/* Header */}
          <div className="flex items-center justify-between px-4 py-3 border-b border-border bg-card">
            <div className="flex items-center gap-3">
              <Camera className="w-5 h-5 text-primary" />
              <div>
                <h2 className="font-semibold">{candidate.cameraName}</h2>
                <p className="text-xs text-muted-foreground">
                  {candidate.cameraId}
                </p>
              </div>
              {type === "realtime" && (
                <span className="px-2 py-0.5 bg-destructive text-destructive-foreground text-xs font-medium rounded">
                  LIVE
                </span>
              )}
            </div>
            <Button
              variant="ghost"
              size="icon"
              onClick={onClose}
              aria-label="닫기"
            >
              <X className="w-5 h-5" />
            </Button>
          </div>

          {/* Content */}
          <div className="flex flex-1 overflow-hidden">
            {/* Left: Map */}
            <div className="w-1/3 border-r border-border p-4">
              <h3 className="text-sm font-medium mb-3 flex items-center gap-2">
                <MapPin className="w-4 h-4" />
                카메라 위치
              </h3>
              {/* Mini map */}
              <div className="relative aspect-square bg-[#1a1e24] rounded-lg overflow-hidden">
                {/* Grid */}
                <div
                  className="absolute inset-0 opacity-20"
                  style={{
                    backgroundImage: `
                      linear-gradient(rgba(90, 108, 255, 0.3) 1px, transparent 1px),
                      linear-gradient(90deg, rgba(90, 108, 255, 0.3) 1px, transparent 1px)
                    `,
                    backgroundSize: "20px 20px",
                  }}
                />
                {/* Marker */}
                <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-full">
                  <svg viewBox="0 0 24 32" className="w-8 h-10">
                    <path
                      d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12z"
                      fill="#5A6CFF"
                      stroke="#fff"
                      strokeWidth="1.5"
                    />
                    <circle cx="12" cy="11" r="5" fill="#1a1e24" />
                    <circle
                      cx="12"
                      cy="11"
                      r="3"
                      fill={
                        camera?.status === "online" ? "#22c55e" : "#ef4444"
                      }
                    />
                  </svg>
                </div>
                {/* Location label */}
                <div className="absolute bottom-2 left-2 right-2 px-2 py-1 bg-card/90 rounded text-xs text-center">
                  {camera
                    ? `${camera.lat.toFixed(4)}, ${camera.lng.toFixed(4)}`
                    : "위치 정보 없음"}
                </div>
              </div>

              {/* Camera info */}
              <div className="mt-4 space-y-2">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-muted-foreground">상태</span>
                  <span
                    className={cn(
                      "flex items-center gap-1",
                      camera?.status === "online"
                        ? "text-success"
                        : "text-destructive"
                    )}
                  >
                    <span className="w-2 h-2 rounded-full bg-current" />
                    {camera?.status === "online" ? "온라인" : "오프라인"}
                  </span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-muted-foreground">유사도</span>
                  <span
                    className={cn(
                      "font-medium",
                      candidate.similarity >= 0.8
                        ? "text-success"
                        : candidate.similarity >= 0.6
                          ? "text-warning"
                          : "text-muted-foreground"
                    )}
                  >
                    {(candidate.similarity * 100).toFixed(1)}%
                  </span>
                </div>
              </div>
            </div>

            {/* Right: Video/Stream */}
            <div className="flex-1 flex flex-col">
              {/* Video player */}
              <div className="relative flex-1 bg-black flex items-center justify-center">
                {/* Placeholder video */}
                <div className="absolute inset-0 flex items-center justify-center">
                  <div className="text-center">
                    <Camera className="w-16 h-16 text-muted-foreground/30 mx-auto mb-2" />
                    <p className="text-sm text-muted-foreground">
                      {type === "realtime"
                        ? "실시간 스트림"
                        : "클립 재생 (5-10초 루프)"}
                    </p>
                  </div>
                </div>

                {/* Live indicator */}
                {type === "realtime" && (
                  <div className="absolute top-4 left-4 flex items-center gap-2 px-2 py-1 bg-destructive text-destructive-foreground rounded text-sm font-medium">
                    <span className="animate-pulse">●</span>
                    LIVE
                  </div>
                )}

                {/* Timestamp overlay */}
                <div className="absolute top-4 right-4 px-2 py-1 bg-black/60 rounded text-sm font-mono text-foreground">
                  {type === "realtime"
                    ? new Date().toLocaleTimeString("ko-KR")
                    : formatTimestamp(candidate.timestampIso)}
                </div>

                {/* Video controls */}
                <div className="absolute bottom-0 left-0 right-0 p-4 bg-gradient-to-t from-black/80 to-transparent">
                  {/* Progress bar for past clips */}
                  {type === "past" && (
                    <div className="mb-3">
                      <div className="h-1 bg-muted-foreground/30 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-primary transition-all"
                          style={{ width: `${(currentTime / 10) * 100}%` }}
                        />
                      </div>
                      <div className="flex justify-between text-xs text-muted-foreground mt-1">
                        <span>{currentTime.toFixed(1)}s</span>
                        <span>10.0s</span>
                      </div>
                    </div>
                  )}

                  <div className="flex items-center gap-2">
                    <Button
                      variant="ghost"
                      size="icon"
                      className="text-foreground hover:text-primary"
                      onClick={() => setIsPlaying(!isPlaying)}
                      aria-label={isPlaying ? "일시정지" : "재생"}
                    >
                      {isPlaying ? (
                        <Pause className="w-5 h-5" />
                      ) : (
                        <Play className="w-5 h-5" />
                      )}
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="text-foreground hover:text-primary"
                      onClick={() => setIsMuted(!isMuted)}
                      aria-label={isMuted ? "음소거 해제" : "음소거"}
                    >
                      {isMuted ? (
                        <VolumeX className="w-5 h-5" />
                      ) : (
                        <Volume2 className="w-5 h-5" />
                      )}
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="text-foreground hover:text-primary ml-auto"
                      aria-label="전체화면"
                    >
                      <Maximize2 className="w-5 h-5" />
                    </Button>
                  </div>
                </div>
              </div>

              {/* Thumbnail strip for realtime */}
              {type === "realtime" && (
                <div className="p-3 border-t border-border bg-card">
                  <p className="text-xs text-muted-foreground mb-2">
                    최근 탐지 프레임
                  </p>
                  <div className="flex gap-2 overflow-x-auto">
                    {[...Array(5)].map((_, i) => (
                      <div
                        key={i}
                        className="w-20 h-14 bg-muted rounded flex-shrink-0 flex items-center justify-center"
                      >
                        <Camera className="w-4 h-4 text-muted-foreground" />
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Meta info */}
              <div className="p-4 border-t border-border bg-card">
                <div className="flex items-center gap-4 mb-3">
                  <div className="flex items-center gap-2 text-sm">
                    <Clock className="w-4 h-4 text-muted-foreground" />
                    <span>{formatTimestamp(candidate.timestampIso)}</span>
                  </div>
                  <div className="flex items-center gap-2 text-sm">
                    <Info className="w-4 h-4 text-muted-foreground" />
                    <span>
                      유사도:{" "}
                      <span className="font-medium">
                        {(candidate.similarity * 100).toFixed(1)}%
                      </span>
                    </span>
                  </div>
                </div>

                {/* Action buttons */}
                <div className="flex gap-2">
                  <Button
                    variant={isFavorite ? "default" : "outline"}
                    onClick={handleFavorite}
                    className={cn(
                      "flex-1",
                      isFavorite && "bg-primary text-primary-foreground"
                    )}
                  >
                    <Star
                      className={cn("w-4 h-4 mr-2", isFavorite && "fill-current")}
                    />
                    {isFavorite ? "관심 등록됨" : "관심 등록"}
                  </Button>
                  <Button
                    variant="outline"
                    onClick={handleReSearch}
                    className="flex-1 bg-transparent"
                  >
                    <Search className="w-4 h-4 mr-2" />
                    재검색
                  </Button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
