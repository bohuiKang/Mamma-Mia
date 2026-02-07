"use client";

import { useEffect, useState, useRef } from "react";
import {
    Play,
    Pause,
    Camera,
    Clock,
    Maximize2,
    Minimize2
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface VideoPlayerProps {
    videoUrl?: string; // 영상 소스 URL
    posterUrl?: string; // 영상 로딩 전 표시할 썸네일 이미지 URL
    type: "realtime" | "past"; // 실시간 스트리밍 또는 과거 녹화 영상 구분
    timestampIso: string; // 영상의 기준 타임스탬프 (ISO)
    clipRange?: { // 과거 영상일 경우의 클립 시작/종료 시간
        startIso: string;
        endIso: string;
    };
    className?: string; // 커스텀 스타일 클래스
    isExpanded?: boolean; // 현재 영상이 확장 모드(Wide View)인지 여부
    onToggleExpand?: () => void; // 확장 모드 토글 핸들러
}

/**
 * 전용 비디오 플레이어 컴포넌트
 * 몰입형 배경 블러 효과, 재생/일시정지 토글, 배속 조절 기능을 포함합니다.
 */
export function VideoPlayer({
    videoUrl,
    posterUrl,
    type,
    timestampIso,
    clipRange,
    className,
    isExpanded,
    onToggleExpand
}: VideoPlayerProps) {
    const [isPlaying, setIsPlaying] = useState(false); // 재생 상태
    const [isMuted, setIsMuted] = useState(true); // 음소거 상태
    const [currentTime, setCurrentTime] = useState(0); // 현재 재생 지점 (초)
    const [playbackRate, setPlaybackRate] = useState(1); // 재생 배속
    const videoRef = useRef<HTMLVideoElement>(null);

    // 재생/일시정지 토글 함수 (이벤트 전파 방지 포함)
    const togglePlay = (e?: React.MouseEvent) => {
        if (e) e.stopPropagation();
        setIsPlaying(!isPlaying);
    };

    // 실시간(realtime) 타입일 경우 자동으로 재생 시작
    useEffect(() => {
        if (type === "realtime" && videoUrl) {
            setIsPlaying(true);
        }
    }, [type, videoUrl]);

    // isPlaying 상태에 따른 실제 비디오 엘리먼트 제어
    useEffect(() => {
        if (!videoRef.current) return;

        if (isPlaying) {
            videoRef.current.play().catch(err => {
                console.error("Playback failed:", err);
                setIsPlaying(false);
            });
        } else {
            videoRef.current.pause();
        }
    }, [isPlaying]);

    // 음소거 상태 동기화
    useEffect(() => {
        if (videoRef.current) {
            videoRef.current.muted = isMuted;
        }
    }, [isMuted]);

    // 재생 배속 동기화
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

    // 성능 최적화: 기준 날짜 포맷팅 정보를 메모이제이션하거나 최소한의 연산으로 처리
    const baseDateRef = useRef<{ iso: string; formatted: string } | null>(null);

    const formatTimestamp = (isoString: string, offsetSeconds: number = 0) => {
        if (!isoString) return "--:--:--";

        // 기준 날짜(년-월-일)가 바뀌지 않았다면 캐시된 문자열 사용
        if (!baseDateRef.current || baseDateRef.current.iso !== isoString) {
            const d = new Date(isoString);
            baseDateRef.current = {
                iso: isoString,
                formatted: d.toLocaleDateString("ko-KR", {
                    year: "numeric",
                    month: "2-digit",
                    day: "2-digit",
                })
            };
        }

        try {
            // 시간 계산을 수동으로 하여 toLocaleString 호출 최소화 (성능 최적화)
            const date = new Date(isoString);
            const adjustedDate = new Date(date.getTime() + offsetSeconds * 1000);

            const hh = String(adjustedDate.getHours()).padStart(2, '0');
            const mm = String(adjustedDate.getMinutes()).padStart(2, '0');
            const ss = String(adjustedDate.getSeconds()).padStart(2, '0');

            return `${baseDateRef.current.formatted} ${hh}:${mm}:${ss}`;
        } catch {
            return isoString;
        }
    };

    // 기준 시간으로부터 오프셋(초)이 더해진 실제 시각 계산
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

    // 타임라인 클릭 시 재생 지점 이동
    const handleSeek = (e: React.MouseEvent<HTMLDivElement>) => {
        if (!videoRef.current || !videoUrl) return;
        const rect = e.currentTarget.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const percentage = x / rect.width;
        const seekTime = percentage * videoRef.current.duration;
        videoRef.current.currentTime = seekTime;
        setCurrentTime(seekTime);
    };

    return (
        <div className={cn("relative flex items-center justify-center w-full h-full bg-black group/vplayer overflow-hidden cursor-pointer", className)}
            onClick={togglePlay}
        >
            {/* 1. Immersive 배경 블러 레이어: 영상 비율 외 여백을 현재 장면의 블러 이미지로 채움 */}
            {posterUrl && (
                <div
                    className="absolute inset-0 w-full h-full opacity-50 scale-125 pointer-events-none"
                    style={{
                        backgroundImage: `url(${posterUrl})`,
                        backgroundSize: 'cover',
                        backgroundPosition: 'center',
                        filter: 'blur(40px) brightness(0.4)'
                    }}
                />
            )}

            {/* 비디오 엘리먼트 감싸는 중앙 컨테이너 */}
            <div className="relative max-w-full max-h-full flex items-center justify-center shadow-[0_0_50px_rgba(0,0,0,0.8)] z-10 transition-transform duration-500">
                {videoUrl ? (
                    <video
                        ref={videoRef}
                        src={videoUrl}
                        poster={posterUrl}
                        crossOrigin="anonymous"
                        className="max-w-full max-h-full object-contain block ring-1 ring-white/10"
                        muted={isMuted}
                        playsInline
                        loop
                        onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
                    />
                ) : (
                    <div className="w-full h-full flex items-center justify-center min-w-[320px] min-h-[240px] bg-slate-900/40 backdrop-blur-sm border border-white/5 rounded-2xl">
                        <div className="text-center">
                            <Camera className="w-16 h-16 text-muted-foreground/30 mx-auto mb-2" />
                            <p className="text-sm text-muted-foreground">
                                {type === "realtime" ? "실시간 스트림" : "영상을 불러올 수 없습니다."}
                            </p>
                        </div>
                    </div>
                )}

                {/* 2. 일시정지 시 중앙 피드백 버튼 (Pulsing Effect) */}
                <div
                    className={cn(
                        "absolute inset-0 flex items-center justify-center bg-black/10 transition-all duration-300 pointer-events-none z-30",
                        !isPlaying ? "opacity-100" : "opacity-0 scale-110"
                    )}
                >
                    <div className="relative">
                        {!isPlaying && (
                            <>
                                <div className="absolute inset-0 rounded-full bg-orange-500/20 animate-ping" />
                                <div className="absolute inset-0 rounded-full bg-orange-500/10 animate-pulse scale-125" />
                            </>
                        )}

                        <div className={cn(
                            "w-20 h-20 flex items-center justify-center rounded-full bg-black/40 backdrop-blur-md border border-white/20 text-white transition-all duration-500 shadow-2xl",
                            !isPlaying ? "" : "scale-150 rotate-12 opacity-0"
                        )}>
                            <Play className="w-10 h-10 fill-current ml-1" />
                        </div>
                    </div>
                </div>

                {/* 실시간 뱃지 */}
                {type === "realtime" && (
                    <div className="absolute top-4 left-4 flex items-center gap-2 px-2 py-1 bg-rose-600 text-white rounded text-[10px] font-black z-20 shadow-lg">
                        <span className="animate-pulse">●</span>
                        LIVE
                    </div>
                )}

                {/* 타임스탬프 오버레이: 비디오 재생 시간에 맞춰 동적으로 흐르게 수정 */}
                <div className="absolute top-4 right-4 px-3 py-1.5 bg-black/70 rounded-lg text-sm font-mono text-white z-20 backdrop-blur-md border border-white/20 shadow-xl flex items-center gap-2">
                    <Clock className="w-3.5 h-3.5 text-orange-400" />
                    {formatTimestamp(clipRange?.startIso || timestampIso, currentTime)}
                </div>

                {/* 하단 컨트롤 도구 모음 (Hover 시 노출) */}
                <div
                    className="absolute bottom-0 left-0 right-0 p-4 bg-gradient-to-t from-black/80 to-transparent z-20 opacity-0 group-hover/vplayer:opacity-100 transition-opacity"
                    onClick={(e) => e.stopPropagation()}
                >
                    {/* 재생 진행 바 및 클립 시간 표시 */}
                    <div className="mb-4 group/progress pt-2">
                        <div className="flex justify-between text-[11px] font-black text-white mb-2 px-0.5 tracking-wider items-end">
                            <div className="flex items-center gap-1.5 opacity-80">
                                <Clock className="w-3 h-3 text-orange-400" />
                                <span>{formatWallClockTime(clipRange?.startIso || timestampIso)}</span>
                            </div>
                            {/* 중앙 배지 제거됨 */}
                            <span className="text-white/40 opacity-80">{formatWallClockTime(clipRange?.startIso || timestampIso, videoRef.current?.duration || 0)}</span>
                        </div>

                        <div
                            className="h-2 bg-white/20 rounded-full cursor-pointer relative group/bar transition-all hover:h-3"
                            onClick={handleSeek}
                        >
                            <div className="absolute inset-0 h-full bg-primary/20 rounded-full opacity-0 group-hover/progress:opacity-100 transition-opacity" />
                            <div
                                className="h-full bg-orange-500 transition-all relative z-10 rounded-full shadow-[0_0_10px_rgba(249,115,22,0.5)]"
                                style={{
                                    width: `${videoRef.current?.duration
                                        ? (currentTime / videoRef.current.duration) * 100
                                        : 0
                                        }%`,
                                }}
                            >
                                {/* 재생바 핸들(Knob) 추가: 조작 시 가이드 역할 */}
                                <div className="absolute right-0 top-1/2 -translate-y-1/2 w-4 h-4 rounded-full bg-white border-2 border-orange-500 shadow-xl opacity-0 group-hover/bar:opacity-100 transition-opacity scale-0 group-hover/bar:scale-100" />
                            </div>
                        </div>
                        <div className="flex justify-between text-[11px] text-white/60 mt-2 font-mono tracking-tight font-bold">
                            <span>{formatVideoTime(currentTime)}</span>
                            <span>{formatVideoTime(videoRef.current?.duration || 10)}</span>
                        </div>
                    </div>

                    {/* 재생 조작 및 부가 기능 버튼들 */}
                    <div className="flex items-center justify-between">
                        <div className="flex items-center gap-4">
                            <Button
                                variant="ghost"
                                size="icon"
                                className="text-white hover:text-orange-400 hover:bg-white/10"
                                onClick={togglePlay}
                            >
                                {isPlaying ? (
                                    <Pause className="w-5 h-5 fill-current" />
                                ) : (
                                    <Play className="w-5 h-5 fill-current" />
                                )}
                            </Button>

                            {/* 배속 조절 UI */}
                            <div className="flex items-center bg-white/5 rounded-lg p-0.5 gap-1 border border-white/10 backdrop-blur-sm">
                                {[0.5, 1, 2, 4].map((rate) => (
                                    <button
                                        key={rate}
                                        onClick={() => setPlaybackRate(rate)}
                                        className={cn(
                                            "px-2 py-0.5 text-[9px] font-black rounded transition-all",
                                            playbackRate === rate
                                                ? "bg-orange-500 text-white shadow-lg"
                                                : "text-white/40 hover:text-white"
                                        )}
                                    >
                                        {rate}X
                                    </button>
                                ))}
                            </div>
                        </div>

                        {/* 확대/축소 모드 전환 버튼 */}
                        <div className="flex items-center gap-2">
                            <Button
                                variant="ghost"
                                size="icon"
                                className="text-white/60 hover:text-white hover:bg-white/10"
                                onClick={(e) => {
                                    e.stopPropagation();
                                    onToggleExpand?.();
                                }}
                            >
                                {isExpanded ? (
                                    <Minimize2 className="w-4 h-4" />
                                ) : (
                                    <Maximize2 className="w-4 h-4" />
                                )}
                            </Button>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
}
