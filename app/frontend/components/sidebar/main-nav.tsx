"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
    Search,
    Camera,
    FileText,
    Users,
    Settings,
    LogOut
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/lib/auth-store";
import {
    Tooltip,
    TooltipContent,
    TooltipProvider,
    TooltipTrigger,
} from "@/components/ui/tooltip";
import Image from "next/image";

export function MainNav() {
    const pathname = usePathname();
    const { isAdmin, logout } = useAuthStore();

    const menuItems = [
        {
            icon: Search,
            label: "미아 탐색",
            href: "/",
            show: true,
        },
        {
            icon: Camera,
            label: "CCTV 관리",
            href: "/admin/cctv",
            show: isAdmin,
        },
        {
            icon: FileText,
            label: "감사 로그",
            href: "/admin/logs",
            show: isAdmin,
        },
        {
            icon: Users,
            label: "계정 관리",
            href: "/admin/accounts",
            show: isAdmin,
        },
    ];

    return (
        <nav className="w-16 flex flex-col items-center py-4 bg-slate-950 border-r border-slate-800 h-full z-50">
            <TooltipProvider delayDuration={0}>
                <div className="flex-1 flex flex-col gap-4 pt-8">
                    {menuItems.filter(item => item.show).map((item) => (
                        <Tooltip key={item.href}>
                            <TooltipTrigger asChild>
                                <Link
                                    href={item.href}
                                    className={cn(
                                        "p-3 rounded-xl transition-all duration-200 group",
                                        pathname === item.href
                                            ? "bg-orange-500 text-white shadow-lg shadow-orange-500/40"
                                            : "text-slate-400 hover:bg-slate-800 hover:text-slate-100"
                                    )}
                                >
                                    <item.icon className="w-6 h-6" />
                                </Link>
                            </TooltipTrigger>
                            <TooltipContent side="right">
                                <p>{item.label}</p>
                            </TooltipContent>
                        </Tooltip>
                    ))}
                </div>

                <div className="flex flex-col gap-4 mt-auto">
                    <Tooltip>
                        <TooltipTrigger asChild>
                            <Link
                                href="/settings"
                                className={cn(
                                    "p-3 rounded-xl transition-all duration-200",
                                    pathname === "/settings"
                                        ? "bg-slate-700 text-white"
                                        : "text-slate-400 hover:bg-slate-800 hover:text-slate-100"
                                )}
                            >
                                <Settings className="w-6 h-6" />
                            </Link>
                        </TooltipTrigger>
                        <TooltipContent side="right">
                            <p>설정</p>
                        </TooltipContent>
                    </Tooltip>

                    <Tooltip>
                        <TooltipTrigger asChild>
                            <button
                                onClick={logout}
                                className="p-3 rounded-xl text-slate-400 hover:bg-red-500/10 hover:text-red-500 transition-all duration-200"
                            >
                                <LogOut className="w-6 h-6" />
                            </button>
                        </TooltipTrigger>
                        <TooltipContent side="right">
                            <p>로그아웃</p>
                        </TooltipContent>
                    </Tooltip>
                </div>
            </TooltipProvider>
        </nav>
    );
}
