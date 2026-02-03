"use client";

import { useState, useEffect, useCallback, use } from "react";
import { useRouter } from "next/navigation";
import { useSearchStore, DEMO_CAMERAS } from "@/lib/store";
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

type SortOption = "similarity" | "newest" | "oldest";

interface PageProps {
    params: Promise<{ id: string }>;
}

export default function ResultsPage({ params }: PageProps) {
    const router = useRouter();
    // Next.js 15부터 params는 Promise로 제공되므로 use() 훅을 사용하여 unwrapping합니다.
    const { id } = use(params);

    const {
        query,
        startDateTime,
        endDateTime,
        useCurrentTime,
        selectedCctvIds,
        isSearching,
        isExploring,
        realtimeCandidates,
        pastCandidates,
        currentSearchId,
        stopSearch,
        fetchPastCandidates,
        addRealtimeCandidate,
        addPastCandidate,
        setIsExploring,
    } = useSearchStore();

    // Fetch candidates based on the ID from URL
    useEffect(() => {
        if (id) {
            fetchPastCandidates(id);
        }
    }, [id, fetchPastCandidates]);

    const [mounted, setMounted] = useState(false);
    const [sortBy, setSortBy] = useState<SortOption>("similarity");
    const [showLowSimilarity, setShowLowSimilarity] = useState(false);
    const [selectedCandidate, setSelectedCandidate] = useState<Candidate | null>(
        null
    );
    const [popupType, setPopupType] = useState<"realtime" | "past">("past");
    const [popupWindow, setPopupWindow] = useState<Window | null>(null);

    useEffect(() => {
        setMounted(true);
    }, []);

    const SIMILARITY_THRESHOLD = 0.6;

    // [실시간 웹소켓 통신 설정 및 자동 재연결]
    useEffect(() => {
        if (!id) return;

        let socket: WebSocket | null = null;
        let reconnectTimeout: NodeJS.Timeout;
        let reconnectAttempts = 0;
        const maxReconnectDelay = 30000; // 최대 재연결 대기 시간 30초

        const connect = () => {
            const API_BASE = process.env.NEXT_PUBLIC_API_BASE || '';
            let wsUrl = '';

            // 보안 피드백 반영: URL 경로에 id를 포함하여 해당 세션의 데이터만 수신
            if (API_BASE) {
                wsUrl = API_BASE.replace(/^http/, 'ws') + `/api/v1/search/ws/${id}`;
            } else {
                const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
                wsUrl = `${protocol}//${window.location.host}/api/v1/search/ws/${id}`;
            }

            console.log(`Connecting to WebSocket: ${wsUrl}`);
            socket = new WebSocket(wsUrl);

            socket.onmessage = (event) => {
                const data = JSON.parse(event.data);
                if (data.search_id !== id) return;

                if (data.type === 'new_candidate') {
                    const item = data.candidate;
                    const API_STORAGE_BASE = process.env.NEXT_PUBLIC_API_BASE || '';

                    const mappedCandidate: Candidate = {
                        id: item.id,
                        dbId: item.dbId,
                        cameraId: item.cameraId,
                        cameraName: item.cameraName || item.cameraId,
                        timestampIso: item.seen_at,
                        similarity: item.similarity ?? 0,
                        thumbnailUrl: item.thumbnailUrl ? (item.thumbnailUrl.startsWith('/storage') ? `${API_STORAGE_BASE}${item.thumbnailUrl}` : item.thumbnailUrl) : "/api/placeholder/120/80",
                        videoUrl: item.videoUrl ? (item.videoUrl.startsWith('/storage') ? `${API_STORAGE_BASE}${item.videoUrl}` : item.videoUrl) : undefined,
                        clipRange: { startIso: item.seen_at, endIso: item.seen_at },
                        duration: item.duration
                    };

                    if (data.priority === 1) {
                        addRealtimeCandidate(mappedCandidate);
                    } else {
                        addPastCandidate(mappedCandidate);
                    }
                } else if (data.type === 'search_complete') {
                    console.log("실시간 수집 및 탐색 종료 신호 수신");
                    setIsExploring(false);
                    setSortBy("similarity");
                }
            };

            socket.onopen = () => {
                console.log("WebSocket connected");
                reconnectAttempts = 0; // 연결 성공 시 재시도 횟수 초기화
            };

            socket.onclose = () => {
                console.log("WebSocket disconnected");
                // 지수 백오프 전략을 사용한 재연결 (1초, 2초, 4초... 최대 30초)
                const delay = Math.min(1000 * Math.pow(2, reconnectAttempts), maxReconnectDelay);
                console.log(`Attempting reconnect in ${delay}ms...`);
                reconnectTimeout = setTimeout(() => {
                    reconnectAttempts++;
                    connect();
                }, delay);
            };

            socket.onerror = (error) => {
                console.error("WebSocket error:", error);
                socket?.close();
            };
        };

        connect();

        return () => {
            if (socket) {
                socket.onclose = null; // 언마운트 시 자동 재연결 방지
                socket.close();
            }
            clearTimeout(reconnectTimeout);
        };
    }, [id, addRealtimeCandidate, addPastCandidate, setIsExploring]);

    // Sort candidates logic
    const sortCandidates = (candidates: Candidate[]) => {
        // 탐색(exploring) 중일 때는 정렬하지 않고 들어온 순서대로(하단에 추가) 유지
        if (isExploring) return candidates;

        return [...candidates].sort((a, b) => {
            if (sortBy === "similarity") {
                return b.similarity - a.similarity;
            }
            if (sortBy === "newest") {
                return new Date(b.timestampIso).getTime() - new Date(a.timestampIso).getTime();
            }
            if (sortBy === "oldest") {
                return new Date(a.timestampIso).getTime() - new Date(b.timestampIso).getTime();
            }
            return 0;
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
            setSelectedCandidate(candidate);
            setPopupType(type);
        },
        []
    );

    const formatTime = (isoString: string) => {
        if (!isoString) return "--:--:--";
        try {
            const date = new Date(isoString);
            if (isNaN(date.getTime())) return isoString;

            const now = new Date();
            const isToday = date.toDateString() === now.toDateString();

            const timeStr = date.toLocaleTimeString("ko-KR", {
                hour: "2-digit",
                minute: "2-digit",
                second: "2-digit",
                hour12: false,
            });

            if (isToday) return timeStr;
            return `${date.getMonth() + 1}/${date.getDate()} ${timeStr}`;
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
    const handleStopSearch = () => {
        stopSearch();
        router.push("/");
    };

    return (
        <main className="flex flex-col h-screen w-full bg-background">
            {/* Header */}
            <header className="flex items-center justify-between px-6 py-4 border-b border-border bg-card">
                <div className="flex items-center gap-4">
                    <div>
                        <h1 className="text-lg font-semibold">탐색 결과 {id && <span className="text-xs text-muted-foreground ml-2 font-mono">#{id.slice(0, 8)}</span>}</h1>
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
                                {mounted ? (
                                    <>
                                        {formatDateTime(startDateTime)} ~{" "}
                                        {useCurrentTime ? "현재" : formatDateTime(endDateTime)}
                                    </>
                                ) : (
                                    "로딩 중..."
                                )}
                            </span>
                        </div>
                        <div className="flex items-center gap-1">
                            <Camera className="w-4 h-4" />
                            <span>CCTV {selectedCctvIds.length}대</span>
                        </div>
                    </div>

                    {/* Search status */}
                    {isSearching && currentSearchId === id ? (
                        <Button
                            variant="destructive"
                            onClick={handleStopSearch}
                            className="gap-2"
                        >
                            <span className="animate-pulse">●</span>
                            탐색 종료
                        </Button>
                    ) : (
                        <Button variant="secondary" onClick={() => router.push("/")}>
                            새 탐색
                        </Button>
                    )}
                </div>
            </header>

            {/* Content - Left/Right layout */}
            < div className="flex flex-1 overflow-hidden" >
                {/* Left: Realtime candidates */}
                < div className="w-1/2 border-r border-border flex flex-col" >
                    <div className="px-4 py-3 border-b border-border bg-card/50 flex items-center justify-between">
                        <div className="flex items-center gap-2">
                            <Video className="w-4 h-4 text-primary" />
                            <h2 className="font-medium">실시간 후보</h2>
                            {isSearching && currentSearchId === id && (
                                <span className="relative flex h-2 w-2 ml-1">
                                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-primary opacity-75" />
                                    <span className="relative inline-flex rounded-full h-2 w-2 bg-primary" />
                                </span>
                            )}
                        </div>
                        <span className="text-sm text-muted-foreground">
                            {sortedRealtime.length}건
                        </span>
                    </div>

                    <ScrollArea className="flex-1">
                        <div className="p-4 space-y-3">
                            {sortedRealtime.length === 0 ? (
                                <div className="text-center py-12 text-muted-foreground">
                                    {isSearching && currentSearchId === id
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
                                        mounted={mounted}
                                    />
                                ))
                            )}
                        </div>
                    </ScrollArea>
                </div >

                {/* Right: Past candidates */}
                < div className="w-1/2 flex flex-col" >
                    <div className="px-4 py-3 border-b border-border bg-card/50 flex items-center justify-between">
                        <div className="flex items-center gap-2">
                            <Clock className="w-4 h-4 text-primary" />
                            <h2 className="font-medium">과거 후보</h2>
                        </div>
                        <div className="flex items-center gap-3">
                            {mounted && (
                                <>
                                    <span className="text-sm text-muted-foreground mr-1">
                                        {pastCandidates.length}건
                                    </span>
                                    {isExploring ? (
                                        <div className="flex items-center gap-2 px-3 py-1 bg-muted rounded-md border border-border">
                                            <div className="w-3 h-3 border-2 border-primary border-t-transparent rounded-full animate-spin" />
                                            <span className="text-[11px] font-bold text-muted-foreground uppercase tracking-widest">수집 중</span>
                                        </div>
                                    ) : (
                                        <Select
                                            value={sortBy}
                                            onValueChange={(v) => setSortBy(v as SortOption)}
                                        >
                                            <SelectTrigger className="w-36 h-8" aria-label="정렬 기준">
                                                <SlidersHorizontal className="w-3 h-3 mr-1" />
                                                <SelectValue placeholder="정렬 방식" />
                                            </SelectTrigger>
                                            <SelectContent>
                                                <SelectItem value="similarity">정확도순</SelectItem>
                                                <SelectItem value="newest">최신순</SelectItem>
                                                <SelectItem value="oldest">과거순</SelectItem>
                                            </SelectContent>
                                        </Select>
                                    )}
                                </>
                            )}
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
                                    mounted={mounted}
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
                                                    mounted={mounted}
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
                </div >
            </div >

            {/* Fallback modal */}
            {
                selectedCandidate && (
                    <CandidatePopup
                        candidate={selectedCandidate}
                        type={popupType}
                        onClose={() => setSelectedCandidate(null)}
                    />
                )
            }
        </main >
    );
}

// Candidate card component
function CandidateCard({
    candidate,
    onClick,
    formatTime,
    mounted,
}: {
    candidate: Candidate;
    onClick: () => void;
    formatTime: (iso: string) => string;
    mounted: boolean;
}) {
    const sim = candidate.similarity ?? 0;
    const similarityPercent = (sim * 100).toFixed(0);
    const isHighSimilarity = sim >= 0.8;

    return (
        <button
            type="button"
            className="w-full flex gap-4 p-4 bg-card hover:bg-card/80 border border-border rounded-xl transition-all text-left group shadow-sm hover:shadow-md"
            onClick={onClick}
            aria-label={`후보 상세보기: ${candidate.cameraName}, 유사도 ${similarityPercent}%`}
        >
            {/* Thumbnail - Even larger size */}
            <div className="relative w-56 h-32 bg-muted rounded-lg overflow-hidden flex-shrink-0 shadow-inner">
                {candidate.thumbnailUrl ? (
                    <img
                        src={candidate.thumbnailUrl}
                        alt={candidate.cameraName}
                        className="w-full h-full object-cover transition-transform group-hover:scale-105"
                        onError={(e) => {
                            (e.target as HTMLImageElement).src = "/api/placeholder/224/128";
                            (e.target as HTMLImageElement).onerror = null;
                        }}
                    />
                ) : (
                    <div className="absolute inset-0 flex items-center justify-center text-muted-foreground">
                        <Camera className="w-8 h-8 opacity-20" />
                    </div>
                )}
                {/* Similarity badge */}
                <div
                    className={cn(
                        "absolute top-2 right-2 px-2 py-0.5 rounded-md text-[10px] font-black uppercase tracking-tighter shadow-sm",
                        isHighSimilarity
                            ? "bg-emerald-500 text-white"
                            : candidate.similarity >= 0.6
                                ? "bg-amber-500 text-white"
                                : "bg-slate-500 text-white"
                    )}
                >
                    {similarityPercent}%
                </div>
            </div>

            {/* Info */}
            <div className="flex-1 min-w-0 flex flex-col justify-center">
                <p className="font-bold text-foreground group-hover:text-orange-500 transition-colors truncate text-sm">
                    {candidate.cameraName}
                </p>
                <div className="mt-2 space-y-1">
                    <div className="flex items-center gap-1.5 text-xs text-muted-foreground font-medium">
                        <Clock className="w-3 h-3 text-orange-500/50" />
                        <span>{mounted ? formatTime(candidate.timestampIso) : "--:--:--"}</span>
                    </div>
                    <div className="flex flex-col gap-0.5">
                        <p className="text-[10px] text-muted-foreground flex items-center gap-1">
                            <span className="font-black text-orange-500/30">ID:</span> {candidate.cameraId}
                        </p>
                        {candidate.duration !== undefined && (
                            <p className="text-[10px] text-muted-foreground flex items-center gap-1">
                                <span className="font-black text-blue-500/30">Duration:</span> {candidate.duration.toFixed(1)}s
                            </p>
                        )}
                    </div>
                </div>
            </div>
        </button>
    );
}
