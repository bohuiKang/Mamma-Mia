'use client';

import React, { useEffect, useState, use, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import {
    Search,
    Filter,
    ArrowUpDown,
    StopCircle,
    Camera,
    Clock,
    Video,
    AlertCircle,
    ChevronDown,
    LayoutGrid,
    RefreshCw,
    Activity,
    History
} from 'lucide-react';
import { useSearchStore, Candidate } from '@/lib/store';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import { CandidatePopup } from '@/components/popup/candidate-popup';
import { RealtimeNotification } from '@/components/ui/realtime-notification';

export default function ResultsPage({ params }: { params: Promise<{ id: string }> }) {
    const { id } = use(params);
    const router = useRouter();

    const {
        realtimeCandidates,
        pastCandidates,
        isExploring,
        addRealtimeCandidate,
        addPastCandidate,
        setIsExploring,
        stopSearch,
        fetchPastCandidates
    } = useSearchStore();

    const [mounted, setMounted] = useState(false);
    const [sortBy, setSortBy] = useState<'latest' | 'oldest' | 'accuracy'>('latest');
    const [selectedCandidate, setSelectedCandidate] = useState<Candidate | null>(null);
    const [popupType, setPopupType] = useState<'realtime' | 'past' | null>(null);
    const [notification, setNotification] = useState<string | null>(null);

    // [이슈 해결] 클로저 문제 해결을 위한 Ref 도입
    const isExploringRef = React.useRef(isExploring);
    useEffect(() => {
        isExploringRef.current = isExploring;
    }, [isExploring]);

    useEffect(() => {
        setMounted(true);
        // [수정 1] id와 mounted가 확정되었을 때만 API 호출
        if (id && mounted) {
            fetchPastCandidates(id);
        }
    }, [id, mounted, fetchPastCandidates]);

    useEffect(() => {
        // [수정 2] id가 없거나 마운트 전에는 소켓을 열지 않음
        if (!mounted || !id) return;

        let socket: WebSocket | null = null;
        let reconnectTimeout: NodeJS.Timeout | null = null;
        let connectTimer: NodeJS.Timeout | null = null;

        const connect = () => {
            // [지연 연결] 백엔드 세션 준비 대기
            connectTimer = setTimeout(() => {
                const API_BASE = process.env.NEXT_PUBLIC_API_BASE || '';
                let wsUrl = '';
                if (API_BASE) {
                    wsUrl = API_BASE.replace(/^http/, 'ws') + `/api/v1/search/ws/${id}`;
                } else {
                    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
                    wsUrl = `${protocol}//${window.location.host}/api/v1/search/ws/${id}`;
                }

                console.log("[WebSocket] Connecting to:", wsUrl);
                socket = new WebSocket(wsUrl);

                socket.onmessage = (event) => {
                    const data = JSON.parse(event.data);
                    if (data.type === 'new_candidate') {
                        const item = data.candidate;
                        const API_BASE = process.env.NEXT_PUBLIC_API_BASE || '';

                        const mappedCandidate: Candidate = {
                            ...item,
                            timestampIso: item.clip_start_time || item.seen_at || item.created_at,
                            thumbnailUrl: item.thumbnailUrl?.startsWith('/storage') ? `${API_BASE}${item.thumbnailUrl}` : (item.thumbnailUrl || "https://placehold.co/560x315?text=Processing"),
                            videoUrl: item.videoUrl?.startsWith('/storage') ? `${API_BASE}${item.videoUrl}` : item.videoUrl,
                            clipRange: {
                                startIso: item.clip_start_time || item.seen_at,
                                endIso: item.clip_end_time || item.seen_at
                            }
                        };

                        if (data.priority === 1) {
                            addRealtimeCandidate(mappedCandidate);
                            setNotification(`${mappedCandidate.cameraName}에서 새로운 후보가 발견되었습니다!`);
                        }
                        else addPastCandidate(mappedCandidate);
                    } else if (data.type === 'search_complete') {
                        setIsExploring(false);
                    }
                };

                socket.onerror = (err) => console.error("[WebSocket] Error occurred", err);

                socket.onclose = () => {
                    // [해결] Ref를 사용하여 최신 상태 확인 (구식 클로저 현상 방지)
                    if (isExploringRef.current) {
                        console.log("[WebSocket] Closed unexpectedly. Reconnecting in 3s...");
                        reconnectTimeout = setTimeout(connect, 3000);
                    } else {
                        console.log("[WebSocket] Closed normally.");
                    }
                };
            }, 300);
        };

        connect();

        return () => {
            // [수정 3] 모든 타이머와 소켓 핸들러를 확실히 정리 (Strict Mode 대응)
            if (connectTimer) clearTimeout(connectTimer);
            if (reconnectTimeout) clearTimeout(reconnectTimeout);
            if (socket) {
                console.log("[WebSocket] Cleaning up connection...");
                socket.onclose = null; // 재연결 방지 루프 차단
                socket.close();
            }
        };
    }, [id, mounted, addRealtimeCandidate, addPastCandidate, setIsExploring]);

    const sortCandidates = (candidates: Candidate[]) => {
        const sorted = [...candidates];
        if (sortBy === 'latest') {
            // 최신순: 최신 영상이 왼쪽(첫 번째)에 오도록 오름차순 정렬
            return sorted.sort((a, b) => (a.timestampIso || "").localeCompare(b.timestampIso || ""));
        }
        if (sortBy === 'oldest') {
            // 과거순: 과거 영상이 왼쪽(첫 번째)에 오도록 내림차순 정렬
            return sorted.sort((a, b) => (b.timestampIso || "").localeCompare(a.timestampIso || ""));
        }
        if (sortBy === 'accuracy') {
            return sorted.sort((a, b) => b.similarity - a.similarity);
        }
        return sorted;
    };

    const handleOpenPopup = (candidate: Candidate, type: 'realtime' | 'past') => {
        setSelectedCandidate(candidate);
        setPopupType(type);
    };

    const formatTime = (iso: string) => {
        if (!iso) return "--:--:--";
        return new Date(iso).toLocaleTimeString('ko-KR', { hour12: false });
    };

    // [이슈 해결] useCallback을 사용하여 알림 컴포넌트의 불필요한 리렌더링/초기화 방지
    const handleCloseNotification = useCallback(() => {
        setNotification(null);
    }, []);

    if (!mounted) return null;

    return (
        <div className="min-h-screen bg-[#020617] text-slate-200 relative overflow-x-hidden">
            {/* 공통 실시간 알림 컴포넌트 적용 */}
            <RealtimeNotification
                message={notification}
                onClose={handleCloseNotification}
            />

            {/* Header */}
            <header className="sticky top-0 z-40 w-full border-b border-white/5 bg-slate-950/80 backdrop-blur-md">
                <div className="flex items-center justify-between px-10 pt-10 pb-6">
                    <div className="flex items-center gap-6">
                        <div className="flex items-center gap-3">
                            <div className="w-10 h-10 rounded-xl bg-primary/20 flex items-center justify-center border border-primary/20">
                                <Search className="w-5 h-5 text-primary" />
                            </div>
                            <div>
                                <h1 className="text-lg font-black tracking-tight text-white leading-none">
                                    탐색 결과
                                </h1>
                                <p className="text-[10px] font-bold text-slate-500 mt-1 uppercase tracking-wider">Session #{id?.slice(0, 8)}</p>
                            </div>
                        </div>

                        {isExploring && (
                            <div className="flex items-center gap-2 px-3 py-1.5 bg-emerald-500/10 border border-emerald-500/20 rounded-full">
                                <span className="relative flex h-2 w-2">
                                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-500 opacity-75"></span>
                                    <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
                                </span>
                                <p className="text-[10px] font-black text-emerald-500 uppercase tracking-widest">Active Analysis</p>
                            </div>
                        )}
                    </div>

                    <div className="flex items-center gap-4">
                        <div className="hidden md:flex flex-col items-end mr-4">
                            <p className="text-[10px] font-bold text-slate-500 uppercase tracking-widest leading-none mb-1">Status</p>
                            <p className="text-sm font-black text-white">{isExploring ? '탐색 진행 중' : '탐색 완료'}</p>
                        </div>
                        <Button
                            size="sm"
                            className={cn(
                                "h-10 px-6 font-black !bg-[#FF0000] hover:!bg-[#FF3333] text-white border-none rounded-xl transition-all duration-200 hover:scale-105 active:scale-95 shadow-lg",
                                isExploring && "animate-pulse"
                            )}
                            title={isExploring ? "진행 중인 탐색을 중단하고 홈으로 돌아갑니다." : "탐색 결과 확인을 마치고 홈으로 돌아갑니다."}
                            onClick={async () => {
                                try {
                                    // 탐색 중이라면 중단 API 호출
                                    if (isExploring) {
                                        await stopSearch(id);
                                    }
                                    // 확실한 상태 초기화 후 홈으로 이동
                                    const { resetStore } = useSearchStore.getState();
                                    resetStore();
                                    router.push('/');
                                } catch (error) {
                                    console.error("탐색 종료 중 오류 발생:", error);
                                    router.push('/'); // 오류가 나더라도 홈으로는 이동
                                }
                            }}
                        >
                            <StopCircle className="w-4 h-4 mr-2" />
                            {isExploring ? "탐색 중지" : "탐색 종료"}
                        </Button>
                    </div>
                </div>
            </header>

            <main className="p-8 max-w-[1700px] mx-auto grid grid-cols-1 lg:grid-cols-12 gap-10">
                {/* 실시간 사이드바 (3 col) */}
                <aside className="lg:col-span-3 space-y-6">
                    <div className="flex items-center justify-between px-2">
                        <div className="flex items-center gap-2 text-primary">
                            <Activity className="w-4 h-4" />
                            <h2 className="font-black text-xs tracking-[0.2em] uppercase">Real-time</h2>
                        </div>
                        <span className="bg-slate-900 text-slate-400 px-2 py-0.5 rounded-md text-[10px] font-black border border-white/5">
                            {realtimeCandidates.length} Detected
                        </span>
                    </div>

                    <div className="space-y-4 max-h-[calc(100vh-12rem)] overflow-y-auto pr-2 custom-scrollbar">
                        {realtimeCandidates.length === 0 ? (
                            <div className="flex flex-col items-center justify-center p-12 bg-slate-900/40 rounded-[2rem] border border-white/5 border-dashed">
                                <RefreshCw className="w-8 h-8 text-slate-700 animate-spin mb-4" />
                                <p className="text-[10px] text-slate-500 font-black text-center uppercase tracking-widest">Awaiting Initial Detection...</p>
                            </div>
                        ) : (
                            sortCandidates(realtimeCandidates).map((c) => (
                                <CandidateCard key={c.id} candidate={c} onClick={() => handleOpenPopup(c, 'realtime')} formatTime={formatTime} />
                            ))
                        )}
                    </div>
                </aside>

                {/* 메인 결과 영역 (9 col) */}
                <section className="lg:col-span-9 space-y-8">
                    <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 bg-slate-900/30 p-6 rounded-[2rem] border border-white/5">
                        <div className="space-y-1">
                            <div className="flex items-center gap-2 text-slate-400 mb-2">
                                <History className="w-4 h-4" />
                                <h2 className="font-bold text-xs uppercase tracking-widest">History Log</h2>
                            </div>
                            <h3 className="text-3xl font-black text-white tracking-tight">과거 후보군 분석 목록</h3>
                        </div>

                        <div className="flex items-center gap-4">
                            <div className="flex p-1 bg-slate-950 rounded-xl border border-white/10">
                                <Button
                                    variant="ghost"
                                    size="sm"
                                    onClick={() => setSortBy('latest')}
                                    className={cn("h-9 px-4 text-[10px] font-black uppercase tracking-widest rounded-lg", sortBy === 'latest' && "bg-slate-800 text-white shadow-lg")}
                                >
                                    최신순
                                </Button>
                                <Button
                                    variant="ghost"
                                    size="sm"
                                    onClick={() => setSortBy('oldest')}
                                    className={cn("h-9 px-4 text-[10px] font-black uppercase tracking-widest rounded-lg", sortBy === 'oldest' && "bg-slate-800 text-white shadow-lg")}
                                >
                                    과거순
                                </Button>
                                <Button
                                    variant="ghost"
                                    size="sm"
                                    onClick={() => setSortBy('accuracy')}
                                    className={cn("h-9 px-4 text-[10px] font-black uppercase tracking-widest rounded-lg", sortBy === 'accuracy' && "bg-slate-800 text-white shadow-lg")}
                                >
                                    정확도순
                                </Button>
                            </div>
                        </div>
                    </div>

                    {pastCandidates.length === 0 ? (
                        <div className="flex flex-col items-center justify-center p-24 bg-slate-900/10 rounded-[3rem] border border-white/5 border-dashed h-[50vh]">
                            <LayoutGrid className="w-12 h-12 text-slate-800 mb-6" />
                            <p className="text-sm font-bold text-slate-500">분석된 보관용 데이터가 아직 없습니다.</p>
                        </div>
                    ) : (
                        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
                            {sortCandidates(pastCandidates).map((c) => (
                                <CandidateCard key={c.id} candidate={c} onClick={() => handleOpenPopup(c, 'past')} formatTime={formatTime} showSimilarity />
                            ))}
                        </div>
                    )}
                </section>
            </main>

            {selectedCandidate && popupType && (
                <CandidatePopup
                    candidate={selectedCandidate}
                    type={popupType}
                    onClose={() => setSelectedCandidate(null)}
                />
            )}
        </div>
    );
}

function CandidateCard({
    candidate,
    onClick,
    formatTime,
    showSimilarity = false,
}: {
    candidate: Candidate;
    onClick: () => void;
    formatTime: (iso: string) => string;
    showSimilarity?: boolean;
}) {
    const sim = candidate.similarity ?? 0;
    const similarityPercent = (sim * 100).toFixed(0);

    return (
        <button
            type="button"
            className="group relative flex flex-col w-full bg-[#1e293b]/40 hover:bg-[#1e293b]/80 border border-white/5 rounded-[1.5rem] transition-all duration-300 overflow-hidden text-left hover:scale-[1.02] hover:-translate-y-1 shadow-2xl"
            onClick={onClick}
        >
            {/* 썸네일 영역 - 크기 확대 조치 */}
            <div className="relative aspect-video w-full overflow-hidden">
                {candidate.thumbnailUrl ? (
                    <img
                        src={candidate.thumbnailUrl}
                        alt={candidate.cameraName}
                        className="w-full h-full object-cover transition-transform duration-700 group-hover:scale-110"
                        onError={(e) => {
                            (e.target as HTMLImageElement).src = `https://placehold.co/600x400?text=${encodeURIComponent(candidate.cameraName)}`;
                            (e.target as HTMLImageElement).onerror = null;
                        }}
                    />
                ) : (
                    <div className="absolute inset-0 flex items-center justify-center bg-slate-900">
                        <Camera className="w-8 h-8 text-slate-800" />
                    </div>
                )}

                {/* 오버레이 효과 */}
                <div className="absolute inset-0 bg-gradient-to-t from-slate-950/80 via-transparent to-transparent opacity-60" />

                {/* 유사도 배지 */}
                {showSimilarity && (
                    <div className={cn(
                        "absolute top-3 right-3 px-3 py-1 rounded-full text-[10px] font-black text-white shadow-lg backdrop-blur-md",
                        sim >= 0.8 ? "bg-emerald-500/80" : sim >= 0.6 ? "bg-orange-500/80" : "bg-slate-500/80"
                    )}>
                        {similarityPercent}% MATCH
                    </div>
                )}

                {/* 시간 정보 배지 */}
                <div className="absolute bottom-3 left-3 px-2 py-1 bg-black/40 backdrop-blur-md rounded-lg flex items-center gap-1.5 border border-white/10">
                    <Clock className="w-3 h-3 text-primary" />
                    <span className="text-[10px] font-black text-white">{formatTime(candidate.timestampIso)}</span>
                </div>
            </div>

            {/* 정보 영역 */}
            <div className="p-5 space-y-3">
                <div className="flex justify-between items-start gap-2">
                    <h4 className="flex-1 font-black text-base text-white truncate group-hover:text-primary transition-colors italic">
                        {candidate.cameraName}
                    </h4>
                    <Video className="w-4 h-4 text-slate-600 group-hover:text-primary transition-colors" />
                </div>

                <div className="flex items-center justify-between pt-2 border-t border-white/5">
                    <div className="flex flex-col">
                        <span className="text-[9px] font-black text-slate-500 uppercase tracking-widest">Source ID</span>
                        <span className="text-xs font-mono text-slate-300">#{candidate.cameraId}</span>
                    </div>
                    {/* [복구] 영상 길이 정보 표시 */}
                    {candidate.duration !== undefined && (
                        <div className="flex flex-col items-end">
                            <span className="text-[9px] font-black text-slate-500 uppercase tracking-widest">Duration</span>
                            <span className="text-xs font-bold text-primary">{Math.round(candidate.duration)}s</span>
                        </div>
                    )}
                </div>
            </div>
        </button>
    );
}
