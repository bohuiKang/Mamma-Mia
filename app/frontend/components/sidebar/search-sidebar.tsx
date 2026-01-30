"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useSearchStore, DEMO_CAMERAS } from "@/lib/store";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import {
  Search,
  Circle,
  History,
  Camera,
  ChevronDown,
  ChevronUp,
  ChevronLeft,
  ChevronRight,
  X,
  Clock,
  MapPin,
} from "lucide-react";
import { cn } from "@/lib/utils";
import Image from "next/image";

interface SearchSidebarProps {
  isCollapsed?: boolean;
  onToggleCollapse?: () => void;
}

export function SearchSidebar({ isCollapsed = false, onToggleCollapse }: SearchSidebarProps) {
  const router = useRouter();
  const [isHistoryExpanded, setIsHistoryExpanded] = useState(true);
  const [isCameraListExpanded, setIsCameraListExpanded] = useState(false);

  const {
    query,
    setQuery,
    startDateTime,
    setStartDateTime,
    endDateTime,
    setEndDateTime,
    useCurrentTime,
    setUseCurrentTime,
    isDrawingMode,
    setIsDrawingMode,
    circles,
    clearCircles,
    selectedCctvIds,
    selectAllCctv,
    deselectAllCctv,
    isSearching,
    startSearch,
    stopSearch,
    searchHistory,
    restoreFromHistory,
    fetchHistory,
  } = useSearchStore();

  useEffect(() => {
    fetchHistory();
  }, [fetchHistory]);

  const handleStartSearch = async () => {
    if (!query.trim()) {
      alert("탐색 대상 설명을 입력해주세요.");
      return;
    }
    if (!startDateTime) {
      alert("시작 시간을 선택해주세요.");
      return;
    }
    if (selectedCctvIds.length === 0) {
      alert("최소 하나의 CCTV를 선택해주세요.");
      return;
    }

    const searchId = await startSearch();
    if (searchId) {
      router.push(`/results/${searchId}`);
    }
  };

  const handleStopSearch = () => {
    stopSearch();
  };

  const formatDateTime = (isoString: string) => {
    if (!isoString) return "";
    try {
      const date = new Date(isoString);
      return date.toLocaleString("ko-KR", {
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return isoString;
    }
  };

  const handleRestoreHistory = (entry: (typeof searchHistory)[0]) => {
    restoreFromHistory(entry);
  };

  if (isCollapsed) {
    return (
      <aside
        className="w-16 h-full bg-slate-900/40 backdrop-blur-2xl border-r border-white/5 flex flex-col items-center py-6"
        aria-label="Sidebar collapsed"
      >
        <Button
          variant="ghost"
          size="icon"
          onClick={onToggleCollapse}
          className="mb-8 hover:bg-white/5 text-slate-400"
        >
          <ChevronRight className="w-6 h-6" />
        </Button>
      </aside>
    );
  }

  return (
    <aside
      className="w-[420px] h-screen bg-slate-900/40 backdrop-blur-3xl border-r border-white/10 flex flex-col"
      aria-label="Search sidebar"
    >
      <div className="p-8 border-b border-white/5 flex items-center justify-between">
        <div className="flex items-center gap-4">
          <Image
            src="/logo_img.png"
            alt="Logo"
            width={48}
            height={48}
            className="rounded-2xl shadow-2xl shadow-orange-500/20"
          />
          <div>
            <h1 className="text-2xl font-black text-white tracking-tight">
              Mamma Mia
            </h1>
            <p className="text-[10px] text-orange-500 uppercase tracking-[0.2em] font-black flex items-center gap-2">
              <span className="w-2 h-2 bg-orange-500 rounded-full animate-pulse shadow-sm shadow-orange-500"></span>
              Live Monitoring
            </p>
          </div>
        </div>
        <Button
          variant="ghost"
          size="icon"
          onClick={onToggleCollapse}
          className="hover:bg-white/5 text-slate-500"
        >
          <ChevronLeft className="w-6 h-6" />
        </Button>
      </div>

      <ScrollArea className="flex-1 min-h-0">
        <div className="p-8 space-y-8">
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <Label htmlFor="query" className="text-xs font-bold text-slate-400 uppercase tracking-widest pl-1">
                탐색 대상 특징 설명
              </Label>
              <div className="w-8 h-1 bg-orange-500/30 rounded-full"></div>
            </div>
            <textarea
              id="query"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="예: 파란색 티셔츠를 입고 노란색 모자를 쓴 6세 아이"
              className="w-full h-40 px-5 py-4 bg-slate-950/50 border border-white/5 rounded-2xl text-white placeholder:text-slate-600 resize-none focus:outline-none focus:ring-2 focus:ring-orange-500/50 transition-all text-sm leading-relaxed"
              disabled={isSearching}
            />
          </div>

          <div className="space-y-6 bg-white/5 p-6 rounded-[24px] border border-white/5">
            <div className="flex items-center gap-3 mb-2">
              <div className="w-8 h-8 rounded-xl bg-orange-500/10 flex items-center justify-center">
                <Clock className="w-4 h-4 text-orange-500" />
              </div>
              <Label className="text-sm font-bold text-slate-200 uppercase tracking-wider">시간 설정</Label>
            </div>

            <div className="space-y-2 pl-11">
              <p className="text-[10px] font-bold text-slate-500 uppercase tracking-widest mb-1">탐색 시작</p>
              <input
                id="startDateTime"
                type="datetime-local"
                value={startDateTime}
                onChange={(e) => setStartDateTime(e.target.value)}
                className="w-full px-4 py-3 bg-slate-950/60 border border-white/10 rounded-xl text-white text-xs focus:ring-1 focus:ring-orange-500 transition-all outline-none"
                disabled={isSearching}
              />
            </div>

            <div className="space-y-2 pl-11">
              <div className="flex items-center justify-between mb-1">
                <p className="text-[10px] font-bold text-slate-500 uppercase tracking-widest">탐색 종료</p>
                <div className="flex items-center gap-2">
                  <Switch
                    id="useCurrentTime"
                    checked={useCurrentTime}
                    onCheckedChange={setUseCurrentTime}
                    disabled={isSearching}
                    className="data-[state=checked]:bg-orange-500 h-5 w-9"
                  />
                  <Label htmlFor="useCurrentTime" className="text-[10px] text-slate-400 font-bold uppercase cursor-pointer">
                    실시간 추적
                  </Label>
                </div>
              </div>
              <input
                id="endDateTime"
                type="datetime-local"
                value={endDateTime}
                onChange={(e) => setEndDateTime(e.target.value)}
                className="w-full px-4 py-3 bg-slate-950/60 border border-white/10 rounded-xl text-white text-xs focus:ring-1 focus:ring-orange-500 transition-all outline-none disabled:opacity-30"
                disabled={isSearching || useCurrentTime}
              />
            </div>
          </div>

          <div className="space-y-6">
            <div className="flex items-center justify-between px-1">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-xl bg-blue-500/10 flex items-center justify-center">
                  <MapPin className="w-4 h-4 text-blue-500" />
                </div>
                <Label className="text-sm font-bold text-slate-200 uppercase tracking-wider">구역 설정</Label>
              </div>
              {circles.length > 0 && (
                <button onClick={clearCircles} className="text-[10px] font-bold text-slate-500 hover:text-red-400 uppercase tracking-widest transition-colors">
                  Clear Area
                </button>
              )}
            </div>

            <Button
              variant={isDrawingMode ? "default" : "secondary"}
              className={cn(
                "w-full h-12 rounded-xl font-bold transition-all border border-white/5",
                isDrawingMode ? "bg-blue-600 hover:bg-blue-500 text-white shadow-lg shadow-blue-500/20" : "bg-white/5 hover:bg-white/10 text-slate-300"
              )}
              onClick={() => setIsDrawingMode(!isDrawingMode)}
              disabled={isSearching}
            >
              {isDrawingMode ? <div className="flex items-center gap-2 animate-pulse"><X className="w-4 h-4" /> 그리기 종료</div> : <div className="flex items-center gap-2"><Circle className="w-4 h-4" /> 지도에 구역 지정</div>}
            </Button>

            {circles.length > 0 && (
              <div className="space-y-3 pl-1">
                {circles.map((circle) => (
                  <div key={circle.id} className="flex items-center justify-between bg-orange-500/10 p-4 rounded-xl border border-orange-500/20">
                    <div className="flex items-center gap-3">
                      <div className="w-2 h-2 bg-orange-500 rounded-full animate-pulse"></div>
                      <span className="text-xs font-bold text-slate-200 uppercase tracking-wider">Active Search Area</span>
                    </div>
                    <div className="flex items-center gap-2 bg-slate-950 px-3 py-1.5 rounded-lg border border-white/10">
                      <span className="text-[10px] font-black text-orange-400">R:</span>
                      <input
                        type="number"
                        value={Math.round(circle.radius * 10) / 10}
                        onChange={(e) => {
                          const store = useSearchStore.getState();
                          store.updateCircleRadius(circle.id, Number(e.target.value));
                        }}
                        className="w-14 bg-transparent text-white text-xs font-bold focus:outline-none"
                        min={1} max={5000} disabled={isSearching}
                      />
                      <span className="text-[10px] font-bold text-slate-600 uppercase">u</span>
                    </div>
                  </div>
                ))}
              </div>
            )}




            {/* Selected CCTVs List */}
            <div className="space-y-4">
              <div className="flex items-center justify-between px-1">
                <div className="flex items-center gap-2 text-[10px] font-black text-slate-500 uppercase tracking-[0.2em]">
                  <Camera className="w-3 h-3" />
                  선택된 CCTV <span className="text-orange-500 ml-1">
                    {/* UI에 표시할 때도 온라인 상태인 카메라만 카운팅 */}
                    ({selectedCctvIds.filter(id => useSearchStore.getState().cameras.find(c => c.id === id)?.status === "online").length})
                  </span>
                </div>
                {selectedCctvIds.length > 0 && (
                  <button
                    onClick={() => {
                      const store = useSearchStore.getState();
                      store.deselectAllCctv();
                    }}
                    className="text-[9px] font-bold text-slate-600 hover:text-white transition-colors"
                  >
                    RESET
                  </button>
                )}
              </div>

              <ScrollArea className={cn("bg-slate-950/30 rounded-2xl border border-white/5", selectedCctvIds.length > 0 ? "h-32" : "h-12 flex items-center justify-center")}>
                <div className="p-3 space-y-2">
                  {selectedCctvIds.length === 0 ? (
                    <p className="text-[10px] text-slate-700 font-bold text-center py-1 mt-1">지도를 클릭하거나 구역을 설정하세요</p>
                  ) : (
                    <div className="flex flex-wrap gap-2">
                      {selectedCctvIds
                        .filter(id => {
                          // 목록 렌더링 시 현재 상태가 온라인인 카메라만 노출
                          const state = useSearchStore.getState();
                          const cam = state.cameras.find(c => c.id === id);
                          return cam?.status === "online";
                        })
                        .map(id => {
                          const cam = useSearchStore.getState().cameras.find(c => c.id === id);
                          return (
                            <div key={id} className="px-3 py-1 bg-orange-500/10 border border-orange-500/20 rounded-full flex items-center gap-2 group">
                              <span className="text-[10px] font-bold text-orange-400">{cam?.name || id}</span>
                              <button
                                onClick={() => {
                                  const store = useSearchStore.getState();
                                  store.toggleManualOverride(id);
                                }}
                                className="text-orange-800 hover:text-white transition-colors"
                              >
                                <X className="w-3 h-3" />
                              </button>
                            </div>
                          );
                        })}
                    </div>
                  )}
                </div>
              </ScrollArea>
            </div>
          </div>

          <div className="pt-4">
            <Button
              className={cn(
                "w-full h-20 text-xl font-black rounded-3xl transition-all duration-500 transform border shadow-2xl",
                isSearching
                  ? "bg-red-500 hover:bg-red-600 text-white border-red-400/20 shadow-red-500/20"
                  : "bg-orange-500 hover:bg-orange-600 text-white border-orange-400/20 shadow-orange-500/20"
              )}
              onClick={isSearching ? handleStopSearch : handleStartSearch}
            >
              {isSearching ? (
                <div className="flex items-center justify-center gap-4">
                  <span className="flex h-4 w-4 relative">
                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-white/40"></span>
                    <span className="relative inline-flex rounded-full h-4 w-4 bg-white"></span>
                  </span>
                  탐색 작업 중단
                </div>
              ) : (
                <div className="flex items-center justify-center gap-4 uppercase tracking-tighter">
                  <Search className="w-8 h-8" strokeWidth={3} />
                  AI 미아 탐색 시작
                </div>
              )}
            </Button>
          </div>

          <Separator className="bg-white/5" />

          <div className="space-y-6">
            <div className="flex items-center gap-3 px-1 text-slate-500">
              <History className="w-4 h-4" />
              <Label className="text-xs font-bold uppercase tracking-widest">분석 이력 리스트</Label>
            </div>

            <div className="space-y-3">
              {searchHistory.length === 0 ? (
                <div className="text-center py-10 bg-white/5 rounded-3xl border border-dashed border-white/10">
                  <p className="text-[11px] font-bold text-slate-600 uppercase tracking-widest">No history found</p>
                </div>
              ) : (
                searchHistory.map((entry) => {
                  const isActive = useSearchStore.getState().activeHistoryId === entry.id;
                  return (
                    <button
                      key={entry.id}
                      onClick={() => handleRestoreHistory(entry)}
                      className={cn(
                        "w-full p-6 rounded-[24px] text-left border transition-all group relative overflow-hidden",
                        isActive
                          ? "bg-orange-500/10 border-orange-500 shadow-[0_0_30px_rgba(249,115,22,0.1)] ring-1 ring-orange-500/30"
                          : "bg-slate-950/40 border-white/5 hover:border-orange-500/30 hover:bg-slate-950/60"
                      )}
                      disabled={isSearching}
                    >
                      {isActive && (
                        <div className="absolute left-0 top-0 bottom-0 w-1 bg-orange-500"></div>
                      )}
                      <p className={cn(
                        "text-sm font-bold line-clamp-2 leading-relaxed transition-colors",
                        isActive ? "text-white" : "text-slate-200 group-hover:text-white"
                      )}>
                        {entry.query}
                      </p>
                      <div className="flex items-center gap-4 mt-4">
                        <div className="flex items-center gap-1.5 text-[10px] font-bold text-slate-500 uppercase tracking-widest">
                          <Clock className={cn("w-3 h-3", isActive ? "text-orange-400" : "text-orange-500/50")} />
                          {entry.startAtIso ? entry.startAtIso.split('T')[0] : "---- -- --"}
                        </div>
                        <div className="w-1 h-1 bg-slate-700 rounded-full"></div>
                        <div className="flex items-center gap-1.5 text-[10px] font-bold text-slate-500 uppercase tracking-widest">
                          <Camera className={cn("w-3 h-3", isActive ? "text-blue-400" : "text-blue-500/50")} />
                          {entry.selectedCctvIds?.length || 0} Cams
                        </div>
                      </div>
                    </button>
                  );
                })
              )}
            </div>
          </div>
        </div>
      </ScrollArea>
    </aside>
  );
}
