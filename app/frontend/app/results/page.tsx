"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useSearchStore } from "@/lib/store";

export default function ResultsRedirect() {
  const router = useRouter();
  const { currentSearchId } = useSearchStore();

  useEffect(() => {
    let timeout: NodeJS.Timeout;

    if (currentSearchId) {
      router.replace(`/results/${currentSearchId}`);
    } else {
      // 3초 후 메인 페이지로 이동 (세션 정보가 없을 경우 대비)
      timeout = setTimeout(() => {
        router.replace("/");
      }, 3000);
    }

    return () => {
      if (timeout) clearTimeout(timeout);
    };
  }, [currentSearchId, router]);

  return (
    <div className="flex flex-col items-center justify-center h-screen bg-background gap-4">
      <div className="w-8 h-8 border-2 border-primary border-t-transparent rounded-full animate-spin" />
      <div className="text-center">
        <p className="text-foreground font-bold mb-1">탐색 결과로 이동 중</p>
        {!currentSearchId && (
          <p className="text-xs text-muted-foreground">세션 정보를 확인하고 있습니다. 잠시만 기다려주세요.</p>
        )}
      </div>
    </div>
  );
}
