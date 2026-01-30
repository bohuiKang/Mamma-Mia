"use client";

import { useEffect, useState, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import type { Candidate } from "@/lib/types";
import { useSearchStore, DEMO_CAMERAS } from "@/lib/store";
import { Button } from "@/components/ui/button";
import {
  Camera,
  Clock,
  MapPin,
  Info,
  X,
  CheckCircle2,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { VideoPlayer } from "@/components/video/video-player";

export default function PopupPage() {
  return (
    <Suspense fallback={<div className="flex items-center justify-center h-screen bg-background"><p className="text-muted-foreground">후보 정보를 불러오는 중...</p></div>}>
      <PopupContent />
    </Suspense>
  );
}

function PopupContent() {
  const searchParams = useSearchParams();
  const { cameras, fetchCameras } = useSearchStore();

  useEffect(() => {
    fetchCameras();
  }, [fetchCameras]);

  const [candidate, setCandidate] = useState<Candidate | null>(null);
  const [type, setType] = useState<"realtime" | "past">("past");

  useEffect(() => {
    const candidateParam = searchParams.get("candidate");
    const typeParam = searchParams.get("type");

    if (candidateParam) {
      try {
        const parsed = JSON.parse(decodeURIComponent(candidateParam));
        setCandidate(parsed);
        setType((typeParam as "realtime" | "past") || "past");
      } catch {
        console.error("[v0] Failed to parse candidate data");
      }
    }
  }, [searchParams]);

  if (!candidate) {
    return (
      <div className="flex items-center justify-center h-screen bg-background">
        <p className="text-muted-foreground">후보 정보를 불러오는 중...</p>
      </div>
    );
  }

  const camera = cameras.find((c) => c.id === candidate.cameraId) || DEMO_CAMERAS.find((c) => c.id === candidate.cameraId);

  const handleSelect = () => {
    alert("선택되었습니다. 이미지 유사도 분석을 실행합니다.");
  };

  const handleClose = () => {
    window.close();
  };

  return (
    <main className="flex flex-col h-screen bg-background">
      {/* Header */}
      <header className="flex items-center justify-between px-4 py-3 border-b border-border bg-card">
        <div className="flex items-center gap-3">
          <Camera className="w-5 h-5 text-primary" />
          <div>
            <h1 className="font-semibold">{candidate.cameraName}</h1>
            <p className="text-xs text-muted-foreground">{candidate.cameraId}</p>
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
          onClick={handleClose}
          aria-label="닫기"
        >
          <X className="w-5 h-5" />
        </Button>
      </header>

      {/* Content */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left: Map */}
        <div className="w-72 border-r border-border p-4 flex-shrink-0">
          <h2 className="text-sm font-medium mb-3 flex items-center gap-2">
            <MapPin className="w-4 h-4" />
            카메라 위치
          </h2>
          {/* Mini map */}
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
                  (candidate.similarity ?? 0) >= 0.8
                    ? "text-success"
                    : (candidate.similarity ?? 0) >= 0.6
                      ? "text-warning"
                      : "text-muted-foreground"
                )}
              >
                {((candidate.similarity ?? 0) * 100).toFixed(1)}%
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
                {[...Array(6)].map((_, i) => (
                  <div
                    key={i}
                    className="w-24 h-16 bg-muted rounded flex-shrink-0 flex items-center justify-center"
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
                      {((candidate.similarity ?? 0) * 100).toFixed(1)}%
                    </span>
                  </span>
                </div>
              </div>

              {/* 정보 및 선택 버튼 영역 (수평 정렬) */}
              <div className="flex justify-end">
                <Button
                  variant="default"
                  onClick={handleSelect}
                  className="px-8 h-12 rounded-xl font-black bg-orange-500 hover:bg-orange-600 text-white shadow-lg shadow-orange-500/20 border-none transition-all"
                >
                  <CheckCircle2 className="w-4 h-4 mr-2" />
                  선택
                </Button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </main>
  );
}
