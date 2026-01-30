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
  Camera,
  Clock,
  MapPin,
  Info,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { VideoPlayer } from "@/components/video/video-player";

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
  const { favorites, toggleFavorite, cameras } = useSearchStore();
  const isFavorite = favorites.includes(candidate.id);
  const camera = cameras.find((c) => c.id === candidate.cameraId) || DEMO_CAMERAS.find((c) => c.id === candidate.cameraId);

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
    // Re-search functionality
    alert(`후보(${candidate.id})를 기반으로 재검색을 시작합니다.`);
  };

  return (
    <Dialog open onOpenChange={() => onClose()}>
      <DialogContent className="max-w-5xl p-0 h-[80vh] overflow-hidden bg-slate-950 border-white/10 rounded-[32px]">
        <DialogHeader className="sr-only">
          <DialogTitle>후보 상세 정보</DialogTitle>
        </DialogHeader>

        <div className="flex h-full">
          {/* Left: Metadata/Context */}
          <div className="w-80 border-r border-white/5 bg-slate-900/50 p-6 flex flex-col">
            <div className="flex justify-between items-start mb-6">
              <div>
                <h3 className="text-xl font-bold text-white mb-1">
                  {candidate.cameraName}
                </h3>
                <p className="text-sm text-slate-400 font-mono">
                  {candidate.cameraId}
                </p>
              </div>
              <Button
                variant="ghost"
                size="icon"
                onClick={onClose}
                className="text-slate-400 hover:text-white hover:bg-white/5"
              >
                <X className="w-5 h-5" />
              </Button>
            </div>

            {/* Location Mini-map */}
            <div className="mb-6">
              <p className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-3">
                카메라 위치
              </p>
              <div className="relative aspect-square bg-slate-950 rounded-[24px] border border-white/5 shadow-inner group/map">
                <img
                  src="/map-background.png"
                  alt="Map"
                  className="absolute inset-0 w-full h-full object-cover opacity-40 grayscale-[0.5] group-hover/map:opacity-60 transition-opacity"
                />
                {/* Grid overlay for texture */}
                <div
                  className="absolute inset-0 opacity-10 pointer-events-none"
                  style={{
                    backgroundImage: `
                      linear-gradient(rgba(249, 115, 22, 0.2) 1px, transparent 1px),
                      linear-gradient(90deg, rgba(249, 115, 22, 0.2) 1px, transparent 1px)
                    `,
                    backgroundSize: "20px 20px",
                  }}
                />
                <div
                  className="absolute -translate-x-1/2 -translate-y-full transition-all duration-500"
                  style={{
                    left: camera?.x_pos !== undefined ? `${camera.x_pos}%` : "50%",
                    top: camera?.y_pos !== undefined ? `${camera.y_pos}%` : "50%"
                  }}
                >
                  <div className="relative">
                    <div className="absolute inset-0 bg-primary/20 rounded-full animate-ping scale-150" />
                    <svg viewBox="0 0 24 32" className="w-8 h-10 drop-shadow-[0_0_15px_rgba(90,108,255,0.6)]">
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
                        fill={camera?.status === "online" ? "#22c55e" : "#ef4444"}
                      />
                    </svg>
                  </div>
                </div>
                <div className="absolute bottom-3 left-3 right-3 px-3 py-1.5 bg-black/80 backdrop-blur-md rounded-xl text-[10px] text-center font-mono border border-white/5 text-slate-400">
                  {camera && camera.x_pos !== undefined && camera.y_pos !== undefined
                    ? `${camera.x_pos.toFixed(1)}%, ${camera.y_pos.toFixed(1)}%`
                    : "위치 정보 없음"}
                </div>
              </div>
            </div>

            <div className="flex-1 space-y-4">
              <div className="flex items-center justify-between text-sm py-3 border-b border-white/5">
                <span className="text-slate-500 font-medium">탐지 시각</span>
                <span className="text-slate-200 font-mono">
                  {new Date(candidate.timestampIso).toLocaleString("ko-KR")}
                </span>
              </div>
              <div className="flex items-center justify-between text-sm py-3 border-b border-white/5">
                <span className="text-slate-500 font-medium">운영 상태</span>
                <span
                  className={cn(
                    "flex items-center gap-1.5 font-bold",
                    camera?.status === "online"
                      ? "text-emerald-400"
                      : "text-rose-400"
                  )}
                >
                  <span className="w-2 h-2 rounded-full bg-current animate-pulse" />
                  {camera?.status === "online" ? "운영 중" : "점검 중"}
                </span>
              </div>
              <div className="flex items-center justify-between text-sm py-3 border-b border-white/5">
                <span className="text-slate-500 font-medium">유사도</span>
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
            <VideoPlayer
              videoUrl={candidate.videoUrl}
              type={type}
              timestampIso={candidate.timestampIso}
              clipRange={candidate.clipRange}
            />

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

            {/* Meta/Action Section */}
            <div className="p-4 border-t border-border bg-card">
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-4 py-3">
                  <div className="flex items-center gap-2 text-sm">
                    <Clock className="w-4 h-4 text-muted-foreground" />
                    <span>{new Date(candidate.timestampIso).toLocaleString("ko-KR")}</span>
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

                {/* 하단 액션 버튼 영역 (상단 정보와 정렬 맞춤) */}
                <div className="flex gap-2">
                  <Button
                    variant={isFavorite ? "default" : "outline"}
                    onClick={handleFavorite}
                    className={cn(
                      "rounded-xl h-12 px-4 font-bold transition-all",
                      isFavorite
                        ? "bg-orange-500 text-white hover:bg-orange-600 shadow-lg shadow-orange-500/20 border-none"
                        : "bg-white/5 border-white/10 text-slate-300 hover:bg-white/10"
                    )}
                  >
                    <Star
                      className={cn("w-4 h-4 mr-2", isFavorite && "fill-current")}
                    />
                    {isFavorite ? "등록됨" : "관심 등록"}
                  </Button>
                  <Button
                    variant="default"
                    onClick={handleReSearch}
                    className="rounded-xl h-12 px-6 font-black bg-orange-500 hover:bg-orange-600 text-white shadow-lg shadow-orange-500/20 border-none transition-all"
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
