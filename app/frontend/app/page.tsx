"use client";

import { useEffect, useState, useRef, useCallback } from "react";
import { SearchSidebar } from "@/components/sidebar/search-sidebar";
import { MapView } from "@/components/map/map-view";
import { useSearchStore } from "@/lib/store";
import { Bell } from "lucide-react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { RealtimeNotification } from "@/components/ui/realtime-notification";
import { cn } from "@/lib/utils";

export default function HomePage() {
  const { isSearching, realtimeCandidates, currentSearchId } = useSearchStore();
  const [notification, setNotification] = useState<string | null>(null);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const router = useRouter();

  // 실시간 후보군 감지 및 알림 로직 개선 (탐색 중에만 작동)
  const isMounted = useRef(false);
  useEffect(() => {
    // 1. 실제로 탐색 중(isSearching)인지 확인
    // 2. 마운트 직후(새로고침) 기존 데이터로 인한 알림 발동 차단
    if (isSearching && realtimeCandidates.length > 0) {
      if (!isMounted.current) {
        isMounted.current = true;
        return;
      }

      const latest = realtimeCandidates[realtimeCandidates.length - 1];
      setNotification(`${latest.cameraName}에서 새로운 후보가 탐지되었습니다.`);
    } else if (!isSearching) {
      isMounted.current = false;
    }
  }, [realtimeCandidates.length, isSearching]); // 탐색 상태 변화도 감지하게 수정

  // [이슈 해결] useCallback을 사용하여 알림 컴포넌트의 불필요한 리렌더링/초기화 방지
  const handleCloseNotification = useCallback(() => {
    setNotification(null);
  }, []);

  return (
    <main className="relative h-screen w-full overflow-hidden bg-[#020617]">
      {/* Map as Background */}
      <div className="absolute inset-0 z-0">
        <MapView />
      </div>

      <SearchSidebar
        isCollapsed={isSidebarCollapsed}
        onToggleCollapse={() => setIsSidebarCollapsed(!isSidebarCollapsed)}
      />

      {/* Overlay UI elements */}
      <div className="absolute inset-0 pointer-events-none z-10">
        <div className="relative h-full w-full">
          <RealtimeNotification
            message={notification}
            onClose={handleCloseNotification}
            icon="bell"
          />

          {isSearching && (
            <div
              className={cn(
                "absolute bottom-8 flex flex-col gap-4 pointer-events-auto z-50 transition-all duration-300",
                isSidebarCollapsed ? "left-[96px]" : "left-[412px]"
              )}
            >
              <div className="flex items-center gap-4 px-6 py-4 bg-slate-900/80 backdrop-blur-xl rounded-[24px] border border-white/10 shadow-2xl">
                <span className="relative flex h-4 w-4">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-orange-500 opacity-75" />
                  <span className="relative inline-flex rounded-full h-4 w-4 bg-orange-500" />
                </span>
                <div className="flex flex-col">
                  <span className="text-sm font-bold text-white">AI 탐색 가동 중</span>
                  <span className="text-[11px] text-slate-400 font-medium">
                    실시간 후보 탐지: {realtimeCandidates.length}건
                  </span>
                </div>
              </div>

              <Button
                onClick={() => router.push(`/results/${currentSearchId || "current"}`)}
                className="bg-orange-500 hover:bg-orange-600 text-white font-bold h-14 rounded-[20px] shadow-xl shadow-orange-500/30 px-8 transition-all hover:scale-[1.02] active:scale-[0.98] border border-orange-400/20"
              >
                탐색 결과 화면으로 돌아가기
              </Button>
            </div>
          )}
        </div>
      </div>
    </main>
  );
}
