"use client";

import React, { useEffect, useRef, useState } from "react";
import { Activity, Bell } from "lucide-react";
import { cn } from "@/lib/utils";

interface RealtimeNotificationProps {
    message: string | null;
    onClose: () => void;
    duration?: number;
    className?: string;
    icon?: "bell" | "activity";
}

export function RealtimeNotification({
    message,
    onClose,
    duration = 2000,
    className,
    icon = "activity"
}: RealtimeNotificationProps) {
    const timerRef = useRef<NodeJS.Timeout | null>(null);
    const [isVisible, setIsVisible] = useState(false);

    useEffect(() => {
        if (message) {
            // 기존 타이머가 있다면 제거 (Reset 타이머 로직)
            if (timerRef.current) {
                clearTimeout(timerRef.current);
            }

            setIsVisible(true);

            timerRef.current = setTimeout(() => {
                setIsVisible(false);
                // 애니메이션이 끝난 후 onClose 호출 (0.5s fade-out 대기)
                setTimeout(onClose, 500);
            }, duration);
        } else {
            setIsVisible(false);
        }

        return () => {
            if (timerRef.current) clearTimeout(timerRef.current);
        };
    }, [message, duration, onClose]);

    if (!message && !isVisible) return null;

    return (
        <div
            className={cn(
                "fixed top-4 left-1/2 -translate-x-1/2 z-[100] flex items-center gap-4 px-6 py-4 bg-orange-600/90 backdrop-blur-xl text-white rounded-2xl shadow-2xl shadow-orange-500/30 transition-all duration-500 border border-white/20",
                isVisible ? "translate-y-0 opacity-100" : "-translate-y-8 opacity-0 pointer-events-none",
                className
            )}
            role="alert"
        >
            <div className="w-10 h-10 bg-white/20 rounded-xl flex items-center justify-center">
                {icon === "bell" ? (
                    <Bell className="w-5 h-5 animate-pulse" />
                ) : (
                    <Activity className="w-5 h-5 animate-pulse" />
                )}
            </div>
            <div>
                <p className="text-[10px] font-black uppercase tracking-[0.2em] text-orange-200 opacity-80 mb-0.5">
                    Real-time Alert
                </p>
                <span className="font-bold text-sm tracking-tight">{message}</span>
            </div>
        </div>
    );
}
