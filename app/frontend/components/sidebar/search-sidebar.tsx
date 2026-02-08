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
  Check,
  RotateCcw,
} from "lucide-react";
import { cn } from "@/lib/utils";
import Image from "next/image";

interface SearchSidebarProps {
  isCollapsed?: boolean;
  onToggleCollapse?: () => void;
}

interface SectionHeaderProps {
  step: number;
  title: string;
  icon: React.ReactNode;
  isRequired?: boolean;
  isCompleted: boolean;
  isActive: boolean;
  colorClass: string;
  onStepClick?: () => void;
}

function SectionHeader({ step, title, icon, isCompleted, isActive, colorClass, onStepClick }: SectionHeaderProps) {
  const accentColor =
    colorClass === "bg-orange-500" ? "orange" :
      colorClass === "bg-emerald-500" ? "emerald" : "blue";

  return (
    <div className="flex items-center gap-3 mb-4">
      <div
        onClick={(e) => {
          if (onStepClick) {
            e.stopPropagation();
            onStepClick();
          }
        }}
        className={cn(
          "flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-black transition-all duration-500 border",
          onStepClick ? "cursor-pointer hover:scale-110 active:scale-95" : "",
          isCompleted
            ? "bg-green-500 border-green-500 shadow-[0_0_15px_rgba(34,197,94,0.4)] text-slate-950"
            : isActive
              ? `${colorClass} border-transparent text-white shadow-lg`
              : `bg-${accentColor}-500/10 border-${accentColor}-500/30 text-${accentColor}-500`
        )}
      >
        {isCompleted ? <Check className="h-4 w-4" strokeWidth={3} /> : step}
      </div>
      <div className="flex flex-col">
        <div className="flex items-center gap-2">
          <span className={cn(
            "transition-colors duration-300",
            isActive ? "text-white" : "text-slate-400"
          )}>
            {icon}
          </span>
          <span className={cn(
            "text-sm font-black tracking-tight transition-colors duration-300",
            isActive ? "text-white" : "text-slate-300"
          )}>
            {title}
          </span>
        </div>
      </div>
    </div>
  );
}

export function SearchSidebar({ isCollapsed = false, onToggleCollapse }: SearchSidebarProps) {
  const router = useRouter();
  const [activeSection, setActiveSection] = useState<number | null>(null);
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
    circles,
    clearCircles,
    selectedCctvIds,
    selectAllCctv,
    deselectAllCctv,
    isSearching,
    isExploring,
    startSearch,
    stopSearch,
    searchHistory,
    restoreFromHistory,
    fetchHistory,
    activeHistoryId,
    cameras,
    hasInteractedWithTime,
    setHasInteractedWithTime,
    resetStore,
  } = useSearchStore();

  // 시간 범위 유효성 검사: 시작 시간이 종료 시간보다 이전인지 확인
  const isTimeRangeValid = !startDateTime || useCurrentTime || !endDateTime || new Date(startDateTime) <= new Date(endDateTime);
  const isStep1Complete = query.trim().length > 0;
  // 챕터 2 완료 조건: 시간 입력이 있고, 범위가 유효해야 함
  const isStep2Complete = hasInteractedWithTime && !!startDateTime && (useCurrentTime || !!endDateTime) && isTimeRangeValid;
  const isStep3Complete = selectedCctvIds.length > 0 || circles.length > 0;

  const completedStepsCount = [isStep1Complete, isStep2Complete, isStep3Complete].filter(Boolean).length;

  const handleRestoreHistory = (entry: (typeof searchHistory)[0]) => {
    restoreFromHistory(entry);
    setHasInteractedWithTime(true);
  };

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
    // 시작 시간이 종료 시간보다 늦은 경우 탐색 방지
    if (!useCurrentTime && endDateTime && new Date(startDateTime) > new Date(endDateTime)) {
      alert("시작 시간이 종료 시간보다 늦을 수 없습니다.");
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

  if (isCollapsed) {
    return (
      <aside
        className="w-16 h-full bg-[#0f172a] border-r border-white/5 flex flex-col items-center py-6 z-40 relative"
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
      className="w-[380px] h-screen bg-[#0f172a] flex flex-col shadow-2xl z-40 border-r border-white/5 relative"
      aria-label="Search sidebar"
    >

      <div className="flex-1 flex flex-col relative min-h-0">
        {isSearching && (
          <div className="sidebar-blur-overlay">
            <div className="px-6 py-3 bg-slate-900/90 border border-white/10 rounded-2xl shadow-2xl flex flex-col items-center gap-2">
              <div className="flex items-center gap-2">
                <span className="relative flex h-3 w-3">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-orange-500 opacity-75"></span>
                  <span className="relative inline-flex rounded-full h-3 w-3 bg-orange-500"></span>
                </span>
                <span className="text-xs font-black text-white uppercase tracking-widest">AI 탐색 가동 중</span>
              </div>
              <p className="text-[10px] text-slate-500 font-bold">탐색 중에는 설정을 변경할 수 없습니다.</p>
            </div>
          </div>
        )}

        {/* Header */}
        <div className="p-5 pb-3 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="relative group">
              <div className="absolute -inset-1 bg-orange-500 rounded-full blur-md opacity-20 group-hover:opacity-40 transition duration-1000"></div>
              <Image
                src="/logo_img.png"
                alt="Logo"
                width={40}
                height={40}
                className="relative rounded-xl shadow-lg shadow-orange-500/10"
              />
            </div>
            <div>
              <h1 className="text-base font-black text-white tracking-tight">Mamma Mia</h1>
              <div className="flex items-center gap-1 mt-0.5">
                <span className="w-1.5 h-1.5 bg-emerald-500 rounded-full animate-pulse shadow-sm shadow-emerald-500"></span>
                <p className="text-[9px] text-emerald-500 uppercase tracking-widest font-black">Live Monitoring</p>
              </div>
            </div>
          </div>
          <div className="flex items-center gap-1">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => {
                if (window.confirm("모든 탐색 입력값을 초기화하시겠습니까?")) {
                  resetStore();
                }
              }}
              className="hover:bg-white/5 text-slate-500 rounded-xl h-8 w-8"
              title="검색 조건 초기화"
              disabled={isSearching}
            >
              <RotateCcw className="w-4 h-4" />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              onClick={onToggleCollapse}
              className="hover:bg-white/5 text-slate-500 rounded-xl h-8 w-8"
            >
              <ChevronLeft className="w-5 h-5" />
            </Button>
          </div>
        </div>

        {/* Progress Bar Section */}
        <div className="px-5 py-3 border-b border-white/5 bg-white/[0.01]">
          <div className="flex items-center gap-2">
            <div className="flex gap-1 flex-1">
              {[isStep1Complete, isStep2Complete, isStep3Complete].map((done, i) => (
                <div
                  key={i}
                  className={cn(
                    "h-1.5 flex-1 rounded-full transition-all duration-700",
                    done ? "bg-orange-500 shadow-[0_0_8px_rgba(249,115,22,0.5)]" : "bg-slate-800"
                  )}
                />
              ))}
            </div>
            <span className="text-[10px] font-black text-slate-500">{completedStepsCount}/3</span>
          </div>
        </div>

        <ScrollArea className="flex-1 min-h-0 custom-scrollbar">
          <div className="p-4 space-y-4">
            {/* Section 1: 탐색 대상 특징 설명 */}
            <section
              onClick={() => setActiveSection(1)}
              className={cn(
                "p-5 rounded-2xl transition-all duration-300 border cursor-pointer",
                activeSection === 1
                  ? "bg-white/[0.12] border-orange-500/50 shadow-2xl ring-1 ring-orange-500/20"
                  : "bg-white/[0.03] border-white/5 hover:bg-white/[0.06]"
              )}
            >
              <SectionHeader
                step={1}
                title="탐색 대상 특징 설명"
                icon={<Search className="w-3.5 h-3.5" />}
                isRequired
                isCompleted={isStep1Complete}
                isActive={activeSection === 1}
                colorClass="bg-orange-500"
              />
              <div className="space-y-3">
                <textarea
                  id="query"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="예: 파란색 티셔츠를 입고 노란색 모자를 쓴 6세 아이"
                  className="w-full h-28 px-4 py-3 bg-slate-900/50 border border-white/5 rounded-xl text-white placeholder:text-slate-600 resize-none focus:outline-none focus:ring-1 focus:ring-orange-500/40 transition-all text-xs leading-relaxed"
                  disabled={isSearching}
                />
                <p className="text-[10px] text-slate-500 font-medium pl-1">의상, 나이, 특징 등을 구체적으로 입력해주세요.</p>
              </div>
            </section>

            {/* Section 2: 탐색 시간 설정 */}
            <section
              onClick={() => setActiveSection(2)}
              className={cn(
                "p-5 rounded-2xl transition-all duration-300 border cursor-pointer",
                activeSection === 2
                  ? "bg-white/[0.12] border-emerald-500/50 shadow-2xl ring-1 ring-emerald-500/20"
                  : "bg-white/[0.03] border-white/5 hover:bg-white/[0.06]"
              )}
            >
              <SectionHeader
                step={2}
                title="탐색 시간 설정"
                icon={<Clock className="w-3.5 h-3.5" />}
                isRequired
                isCompleted={isStep2Complete}
                isActive={activeSection === 2}
                colorClass="bg-emerald-500"
                onStepClick={() => setHasInteractedWithTime(!hasInteractedWithTime)}
              />
              <div className="space-y-4">
                <div className="space-y-1.5">
                  <p className="text-[10px] font-black text-slate-500 uppercase tracking-widest pl-1">시작 시점</p>
                  <input
                    type="datetime-local"
                    value={startDateTime}
                    step="60"
                    lang="ko-KR"
                    min="2000-01-01T00:00"
                    max="2099-12-31T23:59"
                    /* [향후 업데이트 예정] 사용자의 직접 타이핑 입력을 차단하고 캘린더 피커 사용을 유도합니다. */
                    onKeyDown={(e) => e.preventDefault()}
                    onClick={(e) => (e.target as any).showPicker?.()}
                    onChange={(e) => {
                      setStartDateTime(e.target.value);
                      setHasInteractedWithTime(true);
                    }}
                    className="w-full px-4 py-2.5 bg-slate-900/50 border border-white/5 rounded-xl text-white text-xs focus:ring-1 focus:ring-emerald-500/40 transition-all outline-none cursor-pointer"
                    disabled={isSearching}
                  />
                </div>

                <div className="space-y-1.5">
                  <div className="flex items-center justify-between pl-1">
                    <p className="text-[10px] font-black text-slate-500 uppercase tracking-widest">종료 시점</p>
                    <div className="flex items-center gap-1.5 px-2 py-0.5 rounded-lg bg-slate-800/50 border border-white/5">
                      <Switch
                        checked={useCurrentTime}
                        onCheckedChange={(val) => {
                          setUseCurrentTime(val);
                          setHasInteractedWithTime(true);
                          if (val) {
                            const now = new Date();
                            const kstTimestamp = now.getTime() + (9 * 60 * 60 * 1000);
                            const kstNow = new Date(kstTimestamp).toISOString().slice(0, 16);
                            setEndDateTime(kstNow);
                          }
                        }}
                        className="data-[state=checked]:bg-emerald-500 scale-[0.6] -mr-1"
                      />
                      <span className={cn("text-[8px] font-black uppercase tracking-tighter", useCurrentTime ? "text-emerald-500" : "text-slate-600")}>실시간</span>
                    </div>
                  </div>
                  <input
                    type="datetime-local"
                    value={endDateTime}
                    step="60"
                    lang="ko-KR"
                    min="2000-01-01T00:00"
                    max="2099-12-31T23:59"
                    /* [향후 업데이트 예정] 사용자의 직접 타이핑 입력을 차단하고 캘린더 피커 사용을 유도합니다. */
                    onKeyDown={(e) => e.preventDefault()}
                    onClick={(e) => (e.target as any).showPicker?.()}
                    onChange={(e) => {
                      setEndDateTime(e.target.value);
                      setHasInteractedWithTime(true);
                    }}
                    className="w-full px-4 py-2.5 bg-slate-900/50 border border-white/5 rounded-xl text-white text-xs focus:ring-1 focus:ring-emerald-500/40 transition-all outline-none disabled:opacity-20 cursor-pointer"
                    disabled={isSearching || useCurrentTime}
                  />

                  {!isTimeRangeValid && startDateTime && endDateTime && !useCurrentTime && (
                    <p className="text-[9px] text-slate-500 font-medium mt-2 pl-1">
                      * 시작 시간이 종료 시간보다 늦을 수 없습니다.
                    </p>
                  )}
                </div>
              </div>
            </section>

            {/* Section 3: 탐색 구역 및 카메라 */}
            <section
              onClick={() => setActiveSection(3)}
              className={cn(
                "p-5 rounded-2xl transition-all duration-300 border cursor-pointer",
                activeSection === 3
                  ? "bg-white/[0.12] border-blue-500/50 shadow-2xl ring-1 ring-blue-500/20"
                  : "bg-white/[0.03] border-white/5 hover:bg-white/[0.06]"
              )}
            >
              <SectionHeader
                step={3}
                title="탐색 구역 및 카메라"
                icon={<MapPin className="w-3.5 h-3.5" />}
                isCompleted={isStep3Complete}
                isActive={activeSection === 3}
                colorClass="bg-blue-500"
              />

              <div className="space-y-4">
                <div className="bg-slate-900/40 rounded-xl border border-white/5 overflow-hidden">
                  <div className="px-4 py-2.5 bg-white/[0.02] border-b border-white/5 flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Camera className="w-3 h-3 text-slate-500" />
                      <span className="text-[9px] font-black text-slate-500 uppercase tracking-widest">Selected CCTV ({selectedCctvIds.length})</span>
                    </div>
                    {selectedCctvIds.length > 0 && (
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          deselectAllCctv();
                        }}
                        className="text-[8px] font-bold text-slate-600 hover:text-white transition-colors uppercase tracking-widest"
                      >
                        CLEAR
                      </button>
                    )}
                  </div>
                  <div className="p-3 min-h-[120px] max-h-[240px] overflow-y-auto custom-scrollbar flex flex-wrap gap-1.5 align-top content-start">
                    {selectedCctvIds.length === 0 ? (
                      <div className="w-full py-8 flex flex-col items-center justify-center gap-3 opacity-40">
                        <div className="p-3 rounded-full bg-white/5 border border-dashed border-white/20">
                          <MapPin className="w-5 h-5 text-slate-400" />
                        </div>
                        <p className="text-[10px] text-white font-bold text-center leading-relaxed italic drop-shadow-[0_1.2px_1.2px_rgba(0,0,0,0.8)]">
                          지도를 <span className="text-orange-400">오른쪽 마우스로 드래그</span>하여<br />
                          탐색 구역을 설정해 주세요.
                        </p>
                      </div>
                    ) : (
                      selectedCctvIds.map(id => {
                        const cam = cameras.find(c => c.id === id);
                        return (
                          <div
                            key={id}
                            className="h-7 px-2 bg-blue-500/15 border border-blue-500/30 rounded-lg flex items-center gap-2 hover:bg-blue-500/25 hover:border-blue-400/50 transition-all duration-200 group/tag shadow-sm"
                          >
                            <div className="w-1.5 h-1.5 rounded-full bg-blue-400 shadow-[0_0_5px_rgba(96,165,250,0.5)] group-hover/tag:scale-125 transition-transform" />
                            <span className="text-[10px] font-black text-blue-100 tracking-tight whitespace-nowrap">
                              {cam?.label || id}
                            </span>
                            <button
                              onClick={(e) => {
                                e.stopPropagation();
                                const store = useSearchStore.getState();
                                store.toggleManualOverride(id);
                              }}
                              className="p-0.5 rounded-md hover:bg-red-500/20 text-blue-400/50 hover:text-red-400 transition-colors"
                            >
                              <X className="w-2.5 h-2.5" />
                            </button>
                          </div>
                        );
                      })
                    )}
                  </div>
                </div>
                <p className="text-[9px] text-slate-500 font-medium pl-1 leading-relaxed">
                  ※ 설정된 구역 내의 CCTV가 자동으로 탐색 대상에 포함됩니다. 마커를 클릭하여 개별 선택하거나 해제할 수 있습니다.
                </p>
              </div>
            </section>

            <Separator className="bg-white/5 opacity-50 my-2" />

            {/* Section 4: History Table */}
            <div className="px-1 space-y-4 h-full">
              <div className="flex items-center justify-between px-2">
                <div className="flex items-center gap-2">
                  <History className="w-3.5 h-3.5 text-slate-500" />
                  <span className="text-[10px] font-black text-slate-500 uppercase tracking-widest">최근 분석 이력</span>
                </div>
                <p className="text-[9px] font-black text-orange-500/60 bg-orange-500/5 px-2 py-0.5 rounded-full border border-orange-500/10">{searchHistory.length} History</p>
              </div>

              <div className="space-y-2 pb-6">
                {searchHistory.length === 0 ? (
                  <div className="text-center py-8 bg-white/[0.01] rounded-2xl border border-dashed border-white/5">
                    <p className="text-[9px] font-black text-slate-700 uppercase tracking-widest">저장된 내역이 없습니다</p>
                  </div>
                ) : (
                  searchHistory.map((entry) => {
                    const isActive = activeHistoryId === entry.id;
                    return (
                      <button
                        key={entry.id}
                        onClick={() => handleRestoreHistory(entry)}
                        className={cn(
                          "w-full p-4 rounded-2xl text-left border transition-all duration-300 group relative overflow-hidden",
                          isActive
                            ? "bg-slate-900 border-orange-500/40 shadow-xl ring-1 ring-orange-500/10"
                            : "bg-white/[0.01] border-white/5 hover:border-white/10 hover:bg-white/[0.02]"
                        )}
                        disabled={isSearching}
                      >
                        {isActive && (
                          <div className="absolute top-0 right-0 w-1 h-full bg-orange-500 shadow-[0_0_10px_rgba(249,115,22,0.8)]" />
                        )}
                        <p className={cn(
                          "text-[11px] font-bold line-clamp-1 mb-2 transition-colors",
                          isActive ? "text-white" : "text-slate-500 group-hover:text-slate-300"
                        )}>
                          {entry.query}
                        </p>
                        <div className="flex items-center gap-4">
                          <div className="flex items-center gap-1.5 text-[8px] font-black text-slate-600 tracking-tighter uppercase transition-colors group-hover:text-slate-500">
                            <Clock className="w-2.5 h-2.5" />
                            {entry.startAtIso ? new Date(entry.startAtIso).toLocaleString('ko-KR', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }) : "----. --. --"}
                          </div>
                          <div className="flex items-center gap-1.5 text-[8px] font-black text-slate-600 tracking-tighter uppercase transition-colors group-hover:text-slate-500">
                            <Camera className="w-2.5 h-2.5" />
                            {entry.selectedCctvIds?.length || 0} CAMs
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
      </div>
      {/* Main Action Footer */}
      <div className="p-5 bg-[#0f172a] border-t border-white/5 shadow-[0_-10px_30px_rgba(0,0,0,0.3)]">
        <div className="flex flex-col">
          <Button
            className={cn(
              "w-full h-14 text-base font-black rounded-2xl transition-all duration-500 transform shadow-xl active:scale-[0.97]",
              isSearching
                ? "bg-red-500 hover:bg-red-600 text-white shadow-red-500/20"
                : "bg-orange-500 hover:bg-orange-600 text-white shadow-orange-500/20"
            )}
            onClick={isSearching ? handleStopSearch : handleStartSearch}
            disabled={!isSearching && (!isStep1Complete || !isStep2Complete || !isStep3Complete)}
          >
            {isSearching ? (
              <div className="flex items-center justify-center gap-2">
                <span className="flex h-2.5 w-2.5 relative">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-white/60"></span>
                  <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-white"></span>
                </span>
                탐색 중지
              </div>
            ) : (
              <div className="flex items-center justify-center gap-3">
                <Search className="w-5 h-5" strokeWidth={4} />
                미아 탐색 시작
              </div>
            )}
          </Button>

          <div className="h-6 flex items-center justify-center mt-1">
            <p className={cn(
              "text-[8px] text-center text-slate-600 font-black uppercase tracking-[0.2em] transition-opacity duration-300",
              (!isSearching && completedStepsCount < 3) ? "opacity-100 animate-pulse" : "opacity-0"
            )}>
              READY: {completedStepsCount}/3 STEPS
            </p>
          </div>
        </div>
      </div>
    </aside>
  );
}
