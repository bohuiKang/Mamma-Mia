"use client";

import { useEffect, useState, useRef } from "react";
import {
    Play,
    Pause,
    Camera,
    Clock
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface VideoPlayerProps {
    videoUrl?: string;
    type: "realtime" | "past";
    timestampIso: string;
    clipRange?: {
        startIso: string;
        endIso: string;
    };
    className?: string;
}

export function VideoPlayer({
    videoUrl,
    type,
    timestampIso,
    clipRange,
    className
}: VideoPlayerProps) {
    const [isPlaying, setIsPlaying] = useState(type === "realtime");
    const [isMuted, setIsMuted] = useState(true);
    const [currentTime, setCurrentTime] = useState(0);
    const [playbackRate, setPlaybackRate] = useState(1); // 비디오 배속 상태 (1x, 2x, 4x)
    const videoRef = useRef<HTMLVideoElement>(null);

    // Sync play/pause state
    useEffect(() => {
        if (!videoRef.current || !videoUrl) return;

        const playVideo = async () => {
            try {
                if (isPlaying) {
                    await videoRef.current?.play();
                } else {
                    videoRef.current?.pause();
                }
            } catch (err) {
                console.error("Video playback error:", err);
                setIsPlaying(false);
            }
        };

        playVideo();
    }, [isPlaying, videoUrl]);

    // Sync mute state
    useEffect(() => {
        if (videoRef.current) {
            videoRef.current.muted = isMuted;
        }
    }, [isMuted]);

    // 선택한 배속(playbackRate)에 따라 비디오 속도 동기화
    useEffect(() => {
        if (videoRef.current) {
            videoRef.current.playbackRate = playbackRate;
        }
    }, [playbackRate]);

    const formatVideoTime = (seconds: number) => {
        const mins = Math.floor(seconds / 60);
        const secs = Math.floor(seconds % 60);
        return `${mins}:${secs.toString().padStart(2, "0")}`;
    };

    const formatTimestamp = (isoString: string) => {
        if (!isoString) return "--:--:--";
        try {
            const date = new Date(isoString);
            if (isNaN(date.getTime())) return isoString;
            return date.toLocaleString("ko-KR", {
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

    const formatWallClockTime = (isoString: string, offsetSeconds: number = 0) => {
        try {
            const date = new Date(isoString);
            const adjustedDate = new Date(date.getTime() + offsetSeconds * 1000);
            return adjustedDate.toLocaleTimeString("ko-KR", {
                hour: "2-digit",
                minute: "2-digit",
                second: "2-digit",
                hour12: false,
            });
        } catch {
            return "--:--:--";
        }
    };

    // 프로그레스 바 클릭 시 비디오 시점 이동 (Seek)
    const handleSeek = (e: React.MouseEvent<HTMLDivElement>) => {
        if (!videoRef.current || type !== "past") return;
        const rect = e.currentTarget.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const percentage = x / rect.width;
        const seekTime = percentage * videoRef.current.duration;
        videoRef.current.currentTime = seekTime;
        setCurrentTime(seekTime);
    };

    return (
        <div className={cn("relative flex-1 bg-black flex items-center justify-center", className)}>
            {videoUrl ? (
                <video
                    ref={videoRef}
                    src={videoUrl}
                    className="w-full h-full object-contain"
                    autoPlay
                    muted={isMuted}
                    playsInline
                    loop
                    onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
                    onError={() => console.error("Video play error:", videoUrl)}
                />
            ) : (
                <div className="absolute inset-0 flex items-center justify-center">
                    <div className="text-center">
                        <Camera className="w-16 h-16 text-muted-foreground/30 mx-auto mb-2" />
                        <p className="text-sm text-muted-foreground">
                            {type === "realtime" ? "실시간 스트림" : "영상을 불러올 수 없습니다."}
                        </p>
                    </div>
                </div>
            )}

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
                    : formatTimestamp(timestampIso)}
            </div>

            {/* Video controls */}
            <div className="absolute bottom-0 left-0 right-0 p-4 bg-gradient-to-t from-black/80 to-transparent">
                {/* Progress bar for past clips */}
                {type === "past" && (
                    <div className="mb-3 group/progress">
                        {/* 실제 시간 표시 (Wall Clock Time) */}
                        <div className="flex justify-between text-[10px] font-black text-orange-400/80 mb-1.5 px-0.5 tracking-wider">
                            <div className="flex items-center gap-1">
                                <Clock className="w-2.5 h-2.5" />
                                <span>{formatWallClockTime(clipRange?.startIso || timestampIso)}</span>
                            </div>
                            <div className="text-white bg-orange-500/40 border border-orange-500/30 px-1.5 rounded-sm scale-90 w-[72px] flex justify-center font-mono shadow-sm">
                                {formatWallClockTime(clipRange?.startIso || timestampIso, currentTime)}
                            </div>
                            <span>{formatWallClockTime(clipRange?.startIso || timestampIso, videoRef.current?.duration || 0)}</span>
                        </div>

                        <div
                            className="h-1.5 bg-muted-foreground/30 rounded-full cursor-pointer relative"
                            onClick={handleSeek}
                        >
                            <div className="absolute inset-0 h-full bg-primary/40 rounded-full opacity-0 group-hover/progress:opacity-100 transition-opacity" />
                            <div
                                className="h-full bg-primary transition-all relative z-10"
                                style={{
                                    width: `${videoRef.current?.duration
                                        ? (currentTime / videoRef.current.duration) * 100
                                        : 0
                                        }%`,
                                }}
                            />
                        </div>
                        <div className="flex justify-between text-xs text-muted-foreground mt-1 font-mono">
                            <span>{formatVideoTime(currentTime)}</span>
                            <span>{formatVideoTime(videoRef.current?.duration || 10)}</span>
                        </div>
                    </div>
                )}

                <div className="flex items-center gap-4">
                    <Button
                        variant="ghost"
                        size="icon"
                        className="text-white hover:text-primary hover:bg-white/10"
                        onClick={() => setIsPlaying(!isPlaying)}
                        aria-label={isPlaying ? "일시정지" : "재생"}
                    >
                        {isPlaying ? (
                            <Pause className="w-5 h-5 fill-current" />
                        ) : (
                            <Play className="w-5 h-5 fill-current" />
                        )}
                    </Button>

                    {/* 배속 조절 컨트롤 (과거 영상일 때만 노출) */}
                    {type === "past" && (
                        <div className="flex items-center bg-white/10 rounded-lg p-0.5 gap-1">
                            {[0.5, 1, 2, 4].map((rate) => (
                                <button
                                    key={rate}
                                    onClick={() => setPlaybackRate(rate)}
                                    className={cn(
                                        "px-2 py-1 text-[10px] font-black rounded transition-all",
                                        playbackRate === rate
                                            ? "bg-orange-500 text-white"
                                            : "text-white/60 hover:text-white"
                                    )}
                                >
                                    {rate}X
                                </button>
                            ))}
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
