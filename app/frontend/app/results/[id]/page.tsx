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

type SortOption = "similarity" | "time";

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
        realtimeCandidates,
        pastCandidates,
        currentSearchId,
        stopSearch,
        fetchPastCandidates,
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

    // Simulate receiving realtime candidates
    useEffect(() => {
        if (!isSearching || currentSearchId !== id) return;

        const interval = setInterval(() => {
            const store = useSearchStore.getState();
            const availableCams = store.cameras.filter(c =>
                store.selectedCctvIds.includes(c.id) && c.status === "online"
            );

            const camerasToUse = availableCams.length > 0
                ? availableCams
                : (store.cameras.length > 0 ? store.cameras.filter(c => c.status === "online") : DEMO_CAMERAS);

            if (camerasToUse.length === 0) return;

            const randomIndex = Math.floor(Math.random() * camerasToUse.length);
            const cam = camerasToUse[randomIndex];

            const newCandidate: Candidate = {
                id: `rt-${Date.now()}`,
                cameraId: cam.id,
                cameraName: cam.name,
                timestampIso: new Date().toISOString(),
                similarity: 0.65 + Math.random() * 0.3,
                thumbnailUrl: "/logo_img.png",
                clipRange: {
                    startIso: new Date().toISOString(),
                    endIso: new Date(Date.now() + 5000).toISOString(),
                },
                duration: 5.0
            };
            store.addRealtimeCandidate(newCandidate);
        }, 5000);

        return () => clearInterval(interval);
    }, [isSearching, id, currentSearchId]);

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
                </div>

                {/* Right: Past candidates */}
                <div className="w-1/2 flex flex-col">
                    <div className="px-4 py-3 border-b border-border bg-card/50 flex items-center justify-between">
                        <div className="flex items-center gap-2">
                            <Clock className="w-4 h-4 text-primary" />
                            <h2 className="font-medium">과거 후보</h2>
                        </div>
                        <div className="flex items-center gap-3">
                            {mounted && (
                                <>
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
