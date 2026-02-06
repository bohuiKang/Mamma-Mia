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
  Search,
  Camera,
  Clock,
  MapPin,
  Info,
  Play,
  Maximize2,
  Minimize2,
  ChevronDown,
  ChevronUp,
  Share2,
  Copy,
  Check,
  MessageSquare,
  Smartphone
} from "lucide-react";
import { cn } from "@/lib/utils";
import { VideoPlayer } from "@/components/video/video-player";
import { searchApi } from "@/lib/api";

interface CandidatePopupProps {
  candidate: Candidate;
  type: "realtime" | "past";
  onClose: () => void;
}

/**
 * 후보군 상세 정보 팝업 컴포넌트
 * 메인 영상 플레이어, 메타데이터(CCTV 정보), 유사도 결과 리스트를 포함합니다.
 */
export function CandidatePopup({
  candidate: rootCandidate,
  type,
  onClose,
}: CandidatePopupProps) {
  const { cameras } = useSearchStore();
  const [isExpanded, setIsExpanded] = useState(false); // 영상 확장 모드 상태

  // 현재 메인 플레이어에 표시되고 있는 후보군 데이터
  const [displayedCandidate, setDisplayedCandidate] = useState<Candidate>(rootCandidate);

  // 유사 객체 검색 결과 리스트 및 로딩 상태
  const [similarList, setSimilarList] = useState<Candidate[]>([]);
  const [isLoadingSimilar, setIsLoadingSimilar] = useState(false);

  // 왼쪽 정보창 접힘 상태 (원본 후보 선택 시에만 적용)
  const [isInfoFolded, setIsInfoFolded] = useState(true);

  // 공유/확인요청 관련 상태
  const [isShareOpen, setIsShareOpen] = useState(false);
  const [isCopied, setIsCopied] = useState(false);

  // 지도에 표시할 고유 CCTV 마커 데이터 추출
  const uniqueCctvIds = Array.from(new Set([rootCandidate.cameraId, ...similarList.map(c => c.cameraId)]));
  const markers = uniqueCctvIds.map(id => {
    return cameras.find(c => c.id === id) || DEMO_CAMERAS.find(c => c.id === id);
  }).filter(Boolean);

  // 현재 표시 중인 후보군의 카메라 상세 정보
  const camera = cameras.find((c) => c.id === displayedCandidate.cameraId) || DEMO_CAMERAS.find((c) => c.id === displayedCandidate.cameraId);

  // 컴포넌트 마운트 시 유사 객체 검색 API 호출
  useEffect(() => {
    const fetchSimilar = async () => {
      if (!rootCandidate.dbId) return;

      setIsLoadingSimilar(true);
      try {
        const response: any = await searchApi.getSimilarCandidates(rootCandidate.dbId);
        if (Array.isArray(response)) {
          const API_BASE = process.env.NEXT_PUBLIC_API_BASE || '';

          const mapped: Candidate[] = response.map((item: any) => {
            const firstImage = item.images?.[0];
            const firstClip = item.clips?.[0];

            const thumbnailPath = firstImage?.web_image_path;
            const videoPath = firstClip?.web_clip_path;

            const displayCameraName = item.label || item.cctv?.label || item.cctv_id || "알 수 없는 카메라";
            const actualStartTime = item.seen_at || firstClip?.clip_start_time || item.created_at;

            return {
              id: item.event_uid,
              dbId: item.id,
              cameraId: item.cctv_id,
              cameraName: displayCameraName,
              timestampIso: actualStartTime,
              similarity: item.siglip_score ?? 0,
              thumbnailUrl: thumbnailPath ? (thumbnailPath.startsWith("/storage") ? `${API_BASE}${thumbnailPath}` : thumbnailPath) : "https://placehold.co/400x225?text=No+Thumbnail",
              videoUrl: videoPath ? (videoPath.startsWith("/storage") ? `${API_BASE}${videoPath}` : videoPath) : undefined,
              clipRange: {
                startIso: actualStartTime,
                endIso: firstClip?.clip_end_time || item.seen_at
              },
              duration: firstClip?.duration_sec
            };
          });
          setSimilarList(mapped);
        }
      } catch (error) {
        console.error("Failed to fetch similar candidates:", error);
      } finally {
        setIsLoadingSimilar(false);
      }
    };

    fetchSimilar();
  }, [rootCandidate.dbId]);

  // 링크 복사 핸들러
  const handleCopyLink = () => {
    if (displayedCandidate.videoUrl) {
      navigator.clipboard.writeText(displayedCandidate.videoUrl);
      setIsCopied(true);
      setTimeout(() => setIsCopied(false), 2000);
    }
  };

  // 공유 핸들러 (메신저 등)
  const handleShare = (platform: string) => {
    const shareUrl = displayedCandidate.videoUrl || "";
    const message = `[MIA] 확인 요청 메시지입니다.\n카메라: ${displayedCandidate.cameraName}\n시각: ${new Date(displayedCandidate.timestampIso).toLocaleString()}\n영상 링크: ${shareUrl}`;

    if (platform === 'mattermost') {
      // Mattermost 브라우저/앱 스키마 시도 (실제 연동 시에는 워크스페이스 주소가 필요할 수 있음)
      window.open(`https://mattermost.com`, '_blank'); // 실제 연동 포인트는 나중에 API나 설정을 통해 확장 가능
    } else if (platform === 'kakao') {
      window.open(`https://sharer.kakao.com/talk/friends/picker/link?url=${encodeURIComponent(shareUrl)}`, '_blank');
    }
  };

  return (
    <Dialog open onOpenChange={() => onClose()}>
      <DialogContent
        onInteractOutside={(e) => e.preventDefault()}
        showCloseButton={false} // 커스텀 닫기 버튼 사용을 위해 기본 버튼 제거
        onEscapeKeyDown={(e) => {
          // 확장 모드일 때 ESC 누르면 모드만 해제, 그렇지 않으면 팝업 닫기 방지(동작 제어)
          if (isExpanded) {
            e.preventDefault();
            setIsExpanded(false);
          }
        }}
        className={cn(
          "p-0 bg-slate-950 border-white/10 rounded-[32px] transition-all duration-500 ease-in-out border-none !max-w-none flex flex-col",
          isExpanded ? "w-[98vw] h-[98vh]" : "w-[90vw] h-[90vh]"
        )}
      >
        <DialogHeader className="sr-only">
          <DialogTitle>후보 상세 정보</DialogTitle>
        </DialogHeader>

        <div className="flex flex-1 min-h-0 w-full flex-row overflow-hidden">
          {/* 닫기/축소 다이내믹 버튼: 확장 시에는 축소 기능을 수행 */}
          <Button
            variant="ghost"
            size="icon"
            onClick={isExpanded ? () => setIsExpanded(false) : onClose}
            className="absolute top-6 right-6 z-[60] bg-white/5 hover:bg-white/10 text-white rounded-full backdrop-blur-md border border-white/10"
          >
            <X className="w-5 h-5 transition-transform duration-300" style={{ transform: isExpanded ? 'rotate(180deg)' : 'none' }} />
          </Button>

          <div className={cn(
            "border-white/5 bg-slate-900 shrink-0 w-[360px] h-full border-r transition-all duration-300 flex flex-col relative",
            isExpanded ? "bg-slate-900/80 backdrop-blur-md" : ""
          )}>
            {/* 스크롤 가능한 상단 콘텐츠 영역 */}
            <div className="flex-1 overflow-y-auto custom-scrollbar">
              <div className="p-8 pb-6">
                <div className="mb-6">
                  <div>
                    <h3 className="text-xl font-bold text-white mb-1">
                      {displayedCandidate.cameraName}
                    </h3>
                    <p className="text-sm text-slate-400 font-mono">
                      {displayedCandidate.cameraId}
                    </p>
                    {isExpanded && (
                      <p className="text-xs text-slate-500 mt-2">
                        유사도: <span className="text-orange-500 font-bold">{(displayedCandidate.similarity * 100).toFixed(1)}%</span>
                      </p>
                    )}
                  </div>
                </div>

                {/* 멀티 마커 미니맵 영역 */}
                <div className="mb-6">
                  <p className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-3">
                    카메라 위치
                  </p>
                  <div className="relative bg-slate-950 rounded-[24px] border border-white/5 shadow-inner group/map aspect-square">
                    <img
                      src="/map-background.png"
                      alt="Map"
                      className="absolute inset-0 w-full h-full object-cover opacity-40 grayscale-[0.5] group-hover/map:opacity-60 transition-opacity"
                    />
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

                    {/* 동선 내 모든 CCTV 마커 렌더링 */}
                    {markers.map((m: any) => {
                      const isRootCctv = m.id === rootCandidate.cameraId; // 원본 후보 카메라 여부
                      const isCurrentCctv = m.id === displayedCandidate.cameraId; // 현재 선택된 카메라 여부

                      return (
                        <div
                          key={m.id}
                          className={cn(
                            "absolute -translate-x-1/2 -translate-y-full transition-all duration-500 z-10",
                            isCurrentCctv ? "z-20 scale-110" : "opacity-60 grayscale-[0.3]"
                          )}
                          style={{
                            left: `${m.x_pos}%`,
                            top: `${m.y_pos}%`
                          }}
                        >
                          <div className="relative">
                            {/* 현재 선택된 위치 강조 효과 (Ping) */}
                            {isCurrentCctv && (
                              <div className={cn(
                                "absolute inset-0 rounded-full animate-ping scale-150 transition-colors",
                                isRootCctv ? "bg-orange-500/30" : "bg-primary/30"
                              )} />
                            )}

                            {/* 마커 모양 (SVG): viewBox 확장형으로 잘림 방지 */}
                            <svg viewBox="-8 -8 40 48" className={cn(
                              "w-10 h-12 -ml-2 -mt-2 drop-shadow-lg transition-colors duration-300 overflow-visible",
                              isCurrentCctv ? "drop-shadow-[0_0_15px_rgba(249,115,22,0.6)]" : ""
                            )}>
                              <path
                                d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12z"
                                fill={isRootCctv ? "#f97316" : (isCurrentCctv ? "#5A6CFF" : "#475569")}
                                stroke="#fff"
                                strokeWidth="1.5"
                              />
                              <circle cx="12" cy="11" r="5" fill="#1a1e24" />
                              <circle
                                cx="12"
                                cy="11"
                                r="3"
                                fill={m.status === "online" ? "#22c55e" : "#ef4444"}
                              />
                            </svg>

                            {/* 마커 아래 카메라 이름 라벨 (확장 모드 아닐 때만 노출) */}
                            {isCurrentCctv && !isExpanded && (
                              <div className="absolute top-full left-1/2 -translate-x-1/2 mt-1 whitespace-nowrap px-1.5 py-0.5 bg-slate-900/90 rounded text-[8px] font-bold text-white border border-white/10">
                                {m.label}
                              </div>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* 원본 후보군일 때만 접어서 보여주는 상세 정보 영역 */}
                <div className="mb-6">
                  <div
                    className={cn(
                      "group/fold cursor-pointer flex items-center justify-between py-2 px-1 mb-2 rounded-lg hover:bg-white/5 transition-colors",
                      displayedCandidate.id !== rootCandidate.id && "pointer-events-none"
                    )}
                    onClick={() => displayedCandidate.id === rootCandidate.id && setIsInfoFolded(!isInfoFolded)}
                  >
                    <p className="text-xs font-bold text-slate-500 uppercase tracking-widest">
                      {displayedCandidate.id === rootCandidate.id ? "기본 정보" : "CCTV 정보"}
                    </p>
                    {displayedCandidate.id === rootCandidate.id && (
                      <div className="text-slate-500">
                        {isInfoFolded ? <ChevronDown className="w-4 h-4" /> : <ChevronUp className="w-4 h-4" />}
                      </div>
                    )}
                  </div>

                  <div className={cn(
                    "space-y-1 transition-all duration-300 overflow-hidden",
                    displayedCandidate.id === rootCandidate.id && isInfoFolded ? "max-h-0 opacity-0" : "max-h-[500px] opacity-100"
                  )}>
                    <div className="flex items-center justify-between text-sm py-3 border-b border-white/5">
                      <span className="text-slate-500 font-medium">탐지 시각</span>
                      <span className="text-slate-200 font-mono">
                        {new Date(displayedCandidate.timestampIso).toLocaleString("ko-KR")}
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
                    {/* 과거 데이터일 때만 유사도 수치 표시 */}
                    {type === "past" && (
                      <div className="flex items-center justify-between text-sm py-3 border-b border-white/5">
                        <span className="text-slate-500 font-medium">유사도</span>
                        <span
                          className={cn(
                            "font-medium",
                            displayedCandidate.similarity >= 0.8
                              ? "text-success"
                              : displayedCandidate.similarity >= 0.6
                                ? "text-warning"
                                : "text-muted-foreground"
                          )}
                        >
                          {(displayedCandidate.similarity * 100).toFixed(1)}%
                        </span>
                      </div>
                    )}
                    <div className="flex items-center justify-between text-sm py-3 border-b border-white/5">
                      <span className="text-slate-500 font-medium">좌표</span>
                      <span className="text-slate-200 font-mono text-xs">
                        {camera && camera.x_pos !== undefined && camera.y_pos !== undefined
                          ? `${camera.x_pos.toFixed(1)}%, ${camera.y_pos.toFixed(1)}%`
                          : "N/A"}
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* 고정된 하단 확인요청 (공유) 섹션 */}
            <div className="sticky bottom-0 shrink-0 p-8 pt-6 border-t border-white/10 bg-slate-900/95 backdrop-blur-sm z-20">
              <Button
                onClick={() => setIsShareOpen(true)}
                className="w-full h-14 bg-sky-500 hover:bg-sky-400 text-white font-black rounded-2xl shadow-lg shadow-sky-500/20 transition-all active:scale-[0.98] group flex items-center justify-center gap-2"
              >
                <Share2 className="w-5 h-5 group-hover:rotate-12 transition-transform" />
                확인 요청 (MMS/공유)
              </Button>
              <p className="text-[10px] text-slate-500 mt-3 text-center font-medium leading-relaxed">
                현장 확인이 필요한 경우 영상을 외부로 공유하거나<br />메신저를 통해 확인 요청을 보낼 수 있습니다.
              </p>
            </div>
          </div>

          {/* 비디오 섹션 (중앙 영상 플레이어) */}
          <div className="flex-1 flex flex-col bg-black overflow-hidden relative">
            <div className="absolute inset-0 flex items-center justify-center group/video">
              <VideoPlayer
                key={displayedCandidate.id}
                videoUrl={displayedCandidate.videoUrl}
                posterUrl={displayedCandidate.thumbnailUrl}
                type={type}
                timestampIso={displayedCandidate.timestampIso}
                clipRange={displayedCandidate.clipRange}
                isExpanded={isExpanded}
                onToggleExpand={() => setIsExpanded(!isExpanded)}
              />
            </div>


            {/* 확인요청 / 공유 중앙 팝업 (디자인 변경) */}
            {isShareOpen && (
              <div className="absolute inset-0 z-[70] flex items-center justify-center p-6 bg-slate-950/60 backdrop-blur-sm animate-in fade-in duration-300">
                <div
                  className="w-full max-w-xl bg-slate-100 dark:bg-slate-800 rounded-[40px] p-10 shadow-[0_30px_100px_rgba(0,0,0,0.6)] border border-white/20 animate-in zoom-in-95 duration-300"
                >
                  <div className="space-y-8">
                    <div className="flex items-center justify-between">
                      <div className="space-y-1">
                        <div className="flex items-center gap-2 text-sky-600 dark:text-sky-400">
                          <Share2 className="w-5 h-5" />
                          <h4 className="text-[12px] font-black uppercase tracking-[0.2em]">Share & Confirm</h4>
                        </div>
                        <h3 className="text-3xl font-black text-slate-900 dark:text-white italic tracking-tighter">CONFIRMATION REQUEST</h3>
                      </div>
                      <Button
                        variant="ghost"
                        size="icon"
                        onClick={() => setIsShareOpen(false)}
                        className="bg-slate-200 dark:bg-white/5 hover:bg-slate-300 dark:hover:bg-white/10 rounded-2xl w-12 h-12"
                      >
                        <X className="w-6 h-6 text-slate-900 dark:text-white" />
                      </Button>
                    </div>

                    <div className="space-y-8">
                      {/* 링크 출력 영역 */}
                      <div className="space-y-3">
                        <label className="text-[11px] font-black text-slate-400 dark:text-slate-500 uppercase tracking-widest pl-1">Video Source URL</label>
                        <div className="flex gap-2">
                          <div className="flex-1 bg-white dark:bg-black/40 border border-slate-200 dark:border-white/10 rounded-2xl px-5 py-4 text-slate-600 dark:text-slate-300 font-mono text-xs overflow-hidden shadow-inner">
                            {/* [수정] 사용자가 URL을 클릭하여 즉시 확인할 수 있도록 하이퍼링크 적용 */}
                            {displayedCandidate.videoUrl ? (
                              <a
                                href={displayedCandidate.videoUrl}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="text-sky-600 dark:text-sky-400 hover:underline transition-all block truncate"
                              >
                                {displayedCandidate.videoUrl}
                              </a>
                            ) : (
                              "URL 정보가 없습니다."
                            )}
                          </div>
                          <Button
                            onClick={handleCopyLink}
                            className={cn(
                              "h-auto px-6 rounded-2xl font-black transition-all shadow-lg",
                              isCopied
                                ? "bg-emerald-500 text-white hover:bg-emerald-400"
                                : "bg-slate-900 text-white dark:bg-white dark:text-slate-900 hover:scale-105"
                            )}
                          >
                            {isCopied ? <Check className="w-5 h-5" /> : <Copy className="w-5 h-5" />}
                            <span className="ml-2">{isCopied ? "복사완료" : "복사"}</span>
                          </Button>
                        </div>
                      </div>

                      <div className="h-px bg-slate-200 dark:bg-white/10" />

                      {/* 외부 연동 버튼들 */}
                      <div className="grid grid-cols-3 gap-6">
                        <button
                          onClick={() => handleShare('mattermost')}
                          className="flex flex-col items-center gap-3 group"
                        >
                          <div className="w-16 h-16 rounded-[24px] bg-blue-500/10 dark:bg-blue-500/10 border border-blue-500/20 flex items-center justify-center group-hover:bg-blue-500 group-hover:border-blue-500 transition-all duration-300 group-hover:shadow-[0_10px_30px_rgba(59,130,246,0.3)] group-hover:-translate-y-1">
                            <MessageSquare className="w-7 h-7 text-blue-500 group-hover:text-white transition-colors" />
                          </div>
                          <span className="text-[11px] font-black text-slate-500 dark:text-slate-400 uppercase tracking-wider">Mattermost</span>
                        </button>

                        <button
                          onClick={() => handleShare('kakao')}
                          className="flex flex-col items-center gap-3 group"
                        >
                          <div className="w-16 h-16 rounded-[24px] bg-yellow-500/10 dark:bg-yellow-500/10 border border-yellow-500/20 flex items-center justify-center group-hover:bg-yellow-400 group-hover:border-yellow-400 transition-all duration-300 group-hover:shadow-[0_10px_30px_rgba(250,204,21,0.3)] group-hover:-translate-y-1">
                            <Smartphone className="w-7 h-7 text-yellow-600 dark:text-yellow-500 group-hover:text-amber-950 transition-colors" />
                          </div>
                          <span className="text-[11px] font-black text-slate-500 dark:text-slate-400 uppercase tracking-wider">KakaoTalk</span>
                        </button>

                        <button
                          onClick={() => {
                            if (navigator.share) {
                              navigator.share({
                                title: '[MIA] 확인 요청',
                                text: `${displayedCandidate.cameraName} 영상 확인 요청`,
                                url: displayedCandidate.videoUrl
                              });
                            }
                          }}
                          className="flex flex-col items-center gap-3 group"
                        >
                          <div className="w-16 h-16 rounded-[24px] bg-emerald-500/10 dark:bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center group-hover:bg-emerald-500 group-hover:border-emerald-500 transition-all duration-300 group-hover:shadow-[0_10px_30px_rgba(16,185,129,0.3)] group-hover:-translate-y-1">
                            <Share2 className="w-7 h-7 text-emerald-500 group-hover:text-white transition-colors" />
                          </div>
                          <span className="text-[11px] font-black text-slate-500 dark:text-slate-400 uppercase tracking-wider">Others</span>
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* 과거 후보인 경우에만 유사도 결과 섹션(오른쪽 사이드바) 노출 */}
          {!isExpanded && type === "past" && (
            <div className="w-[320px] bg-slate-900 border-l border-white/5 flex flex-col h-full relative">
              <div className="p-6 border-b border-white/10 bg-slate-900/95 backdrop-blur-sm z-10">
                <h3 className="text-sm font-bold text-white uppercase tracking-widest flex items-center gap-2">
                  <Search className="w-4 h-4 text-orange-500" />
                  유사 객체 탐색 결과
                </h3>
              </div>

              <div className="flex-1 overflow-y-auto p-4 space-y-3 custom-scrollbar">
                {isLoadingSimilar ? (
                  <div className="h-full flex flex-col items-center justify-center space-y-4">
                    <div className="w-8 h-8 border-2 border-orange-500/30 border-t-orange-500 rounded-full animate-spin" />
                    <p className="text-xs text-slate-500 font-medium">유사 객체 분석 중...</p>
                  </div>
                ) : (
                  <>
                    {/* 최상단: 현재 팝업의 기준이 되는 원본 후보 아이템 */}
                    <div
                      onClick={() => setDisplayedCandidate(rootCandidate)}
                      className={cn(
                        "group relative rounded-2xl p-3 cursor-pointer transition-all border",
                        displayedCandidate.id === rootCandidate.id
                          ? "bg-slate-800 border-orange-500/50"
                          : "bg-orange-500/5 border-orange-500/20 hover:bg-orange-500/10 hover:border-orange-500/40"
                      )}
                    >
                      <div className="flex gap-3">
                        <div className="w-20 h-14 bg-black rounded-lg overflow-hidden shrink-0 border border-white/10">
                          <img src={rootCandidate.thumbnailUrl} className="w-full h-full object-cover" alt="" />
                        </div>
                        <div className="flex-1 min-w-0">
                          <p className="text-[10px] font-bold text-orange-500 uppercase mb-1">원본 후보</p>
                          <p className="text-xs font-bold text-white truncate">{rootCandidate.cameraName}</p>
                          <p className="text-[10px] text-slate-500 font-mono">{new Date(rootCandidate.timestampIso).toLocaleTimeString()}</p>
                        </div>
                      </div>
                      <div className="absolute top-2 right-2 flex items-center gap-1 scale-75 origin-right">
                        <span className="w-1.5 h-1.5 rounded-full bg-orange-500 animate-pulse" />
                        <span className="text-[10px] font-black text-orange-500">{(rootCandidate.similarity * 100).toFixed(0)}%</span>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 px-2 py-4">
                      <div className="h-px bg-white/5 flex-1" />
                      <span className="text-[9px] font-bold text-slate-600 uppercase tracking-tighter">타임라인 결과</span>
                      <div className="h-px bg-white/5 flex-1" />
                    </div>

                    {/* 타임라인 결과 리스트: 원본 데이터(dbId 매칭)는 필터링하여 중복 방지 */}
                    {similarList.filter(c => c.dbId !== rootCandidate.dbId).map((c) => (
                      <div
                        key={c.id}
                        onClick={() => setDisplayedCandidate(c)}
                        className={cn(
                          "group relative rounded-2xl p-3 cursor-pointer transition-all border",
                          displayedCandidate.id === c.id
                            ? "bg-slate-800 border-primary/50 shadow-lg scale-[1.02]"
                            : "bg-white/5 border-white/5 hover:bg-white/10 hover:border-white/20"
                        )}
                      >
                        <div className="flex gap-3">
                          <div className="w-20 h-14 bg-black rounded-lg overflow-hidden shrink-0 border border-white/5 group-hover:border-white/20 relative">
                            <img src={c.thumbnailUrl} className="w-full h-full object-cover opacity-80 group-hover:opacity-100" alt="" />
                            <div className="absolute inset-0 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity bg-black/40">
                              <Play className="w-4 h-4 text-white fill-current" />
                            </div>
                          </div>
                          <div className="flex-1 min-w-0">
                            <p className="text-xs font-bold text-white truncate mb-1">{c.cameraName}</p>
                            <div className="flex flex-col gap-0.5">
                              <div className="flex items-center gap-1.5 text-slate-500 font-mono text-[9px]">
                                <Clock className="w-2.5 h-2.5" />
                                <span>{new Date(c.timestampIso).toLocaleTimeString([], { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' })}</span>
                              </div>
                              <div className="flex items-center gap-1.5 text-slate-500 font-mono text-[9px]">
                                <Info className="w-2.5 h-2.5 text-primary/50" />
                                <span>Clip: {c.duration ? `${c.duration.toFixed(1)}s` : "N/A"}</span>
                              </div>
                            </div>
                          </div>
                        </div>
                        <div className="absolute top-3 right-3 flex items-center gap-1 scale-75 origin-right">
                          <span className={cn(
                            "w-1.5 h-1.5 rounded-full animate-pulse",
                            c.similarity >= 0.8 ? "bg-emerald-500" : "bg-primary"
                          )} />
                          <span className={cn(
                            "text-[10px] font-black",
                            c.similarity >= 0.8 ? "text-emerald-500" : "text-primary"
                          )}>
                            {(c.similarity * 100).toFixed(0)}%
                          </span>
                        </div>
                      </div>
                    ))}

                    {similarList.length <= 1 && !isLoadingSimilar && (
                      <div className="py-12 text-center text-slate-500">
                        <Camera className="w-8 h-8 mx-auto mb-2 opacity-20" />
                        <p className="text-[10px] font-medium">유사 객체가 발견되지 않았습니다.</p>
                      </div>
                    )}
                  </>
                )}
              </div>
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
