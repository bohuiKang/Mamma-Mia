"use client";

import { useEffect, useState } from "react";
import { SearchSidebar } from "@/components/sidebar/search-sidebar";
import { MapView } from "@/components/map/map-view";
import { useSearchStore } from "@/lib/store";
import { Bell } from "lucide-react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";

export default function HomePage() {
  const { isSearching, realtimeCandidates } = useSearchStore();
  const [notification, setNotification] = useState<string | null>(null);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const router = useRouter();

  useEffect(() => {
    if (!isSearching) return;

    const interval = setInterval(() => {
      const store = useSearchStore.getState();
      const newCandidate = {
        id: `rt-${Date.now()}`,
        cameraId: "cam-001",
        cameraName: "중앙광장 A",
        timestampIso: new Date().toISOString(),
        similarity: 0.75 + Math.random() * 0.2,
        thumbnailUrl: "/api/placeholder/120/80",
        clipRange: {
          startIso: new Date().toISOString(),
          endIso: new Date().toISOString(),
        },
      };
      store.addRealtimeCandidate(newCandidate);
      setNotification(
        `새 후보 발견: ${newCandidate.cameraName} (유사도: ${(newCandidate.similarity * 100).toFixed(0)}%)`
      );

      setTimeout(() => setNotification(null), 3000);
    }, 8000);

    return () => clearInterval(interval);
  }, [isSearching]);

  return (
    <main className="flex h-screen w-full overflow-hidden bg-[#020617]">
      <SearchSidebar
        isCollapsed={isSidebarCollapsed}
        onToggleCollapse={() => setIsSidebarCollapsed(!isSidebarCollapsed)}
      />

      <div className="flex-1 relative">
        <MapView />

        {notification && (
          <div
            className="absolute top-6 left-1/2 -translate-x-1/2 z-50 flex items-center gap-4 px-6 py-4 bg-orange-600/90 backdrop-blur-xl text-white rounded-2xl shadow-2xl shadow-orange-500/20 animate-in fade-in slide-in-from-top-6 duration-500 border border-white/20"
            role="alert"
            aria-live="polite"
          >
            <div className="w-10 h-10 bg-white/20 rounded-xl flex items-center justify-center">
              <Bell className="w-5 h-5 animate-pulse" />
            </div>
            <div>
              <p className="text-xs font-bold uppercase tracking-widest text-orange-200 opacity-80 mb-0.5">Real-time Detection</p>
              <span className="font-bold text-base">{notification}</span>
            </div>
          </div>
        )}

        {isSearching && (
          <div className="absolute bottom-8 left-8 flex flex-col gap-4">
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
              onClick={() => router.push("/results")}
              className="bg-orange-500 hover:bg-orange-600 text-white font-bold h-14 rounded-[20px] shadow-xl shadow-orange-500/30 px-8 transition-all hover:scale-[1.02] active:scale-[0.98] border border-orange-400/20"
            >
              탐색 결과 화면으로 돌아가기
            </Button>
          </div>
        )}
      </div>
    </main>
  );
}
