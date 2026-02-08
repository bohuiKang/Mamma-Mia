"use client";

import { useEffect, useState, useMemo } from "react";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Search, Clock, Loader2 } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import api from "@/lib/api";
import { cn } from "@/lib/utils";

/**
 * 감사 로그(Audit Log) 인터페이스 정의
 */
interface AuditLog {
    id: number;
    user_name: string;
    action_type: string;
    resource: string;
    resource_id: string;
    details: string;
    created_at: string;
    status?: string; // [피드백 반영 예시] 백엔드에서 상태 필드 추가 고려
}

export default function AuditLogsPage() {
    // 상태 관리: 로그 데이터, 로딩 상태, 에러 메시지, 검색어
    const [logs, setLogs] = useState<AuditLog[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [searchTerm, setSearchTerm] = useState("");

    const formatDetail = (detail: string | null) => {
        if (!detail) return "-";
        return detail.length > 50 ? detail.substring(0, 50) + "..." : detail;
    };

    /**
     * fetchLogs: 백엔드 API로부터 실제 감사 로그 데이터를 가져옵니다.
     * /api/v1/audit/ 엔드포인트를 호출합니다.
     */
    const fetchLogs = async () => {
        try {
            setLoading(true);
            const res: any = await api.get("/api/v1/audit/");
            if (Array.isArray(res)) {
                setLogs(res);
            }
        } catch (err) {
            console.error("Failed to fetch logs:", err);
            setError("로그를 불러오는 데 실패했습니다.");
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchLogs();
    }, []);

    const getActionStyle = (log: AuditLog) => {
        const type = log.action_type.toUpperCase();
        const details = (log.details || "").toLowerCase();

        // [피드백 반영] status 필드가 있다면 우선 체크, 없다면 문자열 검색 수행
        const isFailed = log.status === "failed" ||
            (type.includes("LOGIN") && (details.includes("fail") || details.includes("실패") || details.includes("invalid")));

        if (isFailed) {
            return "bg-red-500/10 text-red-400 border-red-500/20";
        }

        if (type.includes("LOGIN")) return "bg-blue-500/10 text-blue-400 border-blue-500/20";
        if (type.includes("CREATE")) return "bg-emerald-500/10 text-emerald-400 border-emerald-500/20";
        if (type.includes("DELETE")) return "bg-red-500/10 text-red-400 border-red-500/20";
        if (type.includes("UPDATE") || type.includes("ADMIN")) return "bg-purple-500/10 text-purple-400 border-purple-500/20";
        if (type.includes("SEARCH")) return "bg-orange-500/10 text-orange-400 border-orange-500/20";
        return "bg-slate-500/10 text-slate-400 border-slate-500/20";
    };

    /**
     * [피드백 반영] useMemo를 활용한 검색 필터링 최적화
     */
    const filteredLogs = useMemo(() => {
        const searchLower = searchTerm.toLowerCase();
        return logs.filter(log =>
            (log.user_name || "").toLowerCase().includes(searchLower) ||
            log.action_type.toLowerCase().includes(searchLower) ||
            (log.resource || "").toLowerCase().includes(searchLower) ||
            (log.details || "").toLowerCase().includes(searchLower)
        );
    }, [logs, searchTerm]);

    return (
        <div className="p-8 h-full overflow-y-auto bg-slate-950 text-slate-100 selection:bg-orange-500/30">
            <div className="max-w-6xl mx-auto space-y-8">
                <header className="flex items-center justify-between">
                    <div>
                        <h1 className="text-3xl font-bold tracking-tight text-white">로그 관리</h1>
                        <p className="text-slate-400 mt-1">시스템에서 발생한 모든 보안 및 작업 로그를 모니터링합니다.</p>
                    </div>
                    <Button
                        variant="outline"
                        className="bg-sky-500/40 text-white border-white/10 gap-2 rounded-2xl h-11 px-6 transition-all font-black backdrop-blur-xl shadow-[0_0_20px_rgba(14,165,233,0.3)] hover:border-white hover:bg-sky-500/50 hover:shadow-[0_0_30px_rgba(14,165,233,0.5)] active:scale-95 group"
                        onClick={fetchLogs}
                    >
                        <Clock className="w-4 h-4 group-hover:rotate-180 transition-transform duration-500" />
                        새로고침
                    </Button>
                </header>

                <div className="flex gap-4">
                    <div className="relative flex-1 group">
                        <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500 group-focus-within:text-orange-500 transition-colors" />
                        <Input
                            placeholder="사용자, 활동 검색..."
                            className="pl-12 bg-slate-900 border-slate-800 rounded-2xl focus:ring-orange-500 py-6 border-white/5 focus:border-orange-500/50 transition-all shadow-inner"
                            value={searchTerm}
                            onChange={(e) => setSearchTerm(e.target.value)}
                        />
                    </div>
                </div>

                <div className="bg-slate-900/50 backdrop-blur-xl border border-white/5 rounded-[40px] shadow-2xl overflow-hidden">
                    {loading ? (
                        <div className="flex flex-col items-center justify-center py-32 gap-6">
                            <div className="relative">
                                <div className="w-12 h-12 border-2 border-orange-500/20 rounded-full animate-ping absolute inset-0"></div>
                                <Loader2 className="w-12 h-12 text-orange-500 animate-spin relative z-10" />
                            </div>
                            <p className="text-slate-500 font-bold uppercase tracking-[0.2em] text-xs">Loading Activity Data</p>
                        </div>
                    ) : error ? (
                        <div className="py-20 text-center text-red-500 font-medium">{error}</div>
                    ) : (
                        <Table>
                            <TableHeader className="bg-white/5">
                                <TableRow className="hover:bg-transparent border-white/5">
                                    <TableHead className="text-slate-500 font-black h-16 pl-10 uppercase tracking-widest text-[10px]">시간</TableHead>
                                    <TableHead className="text-slate-500 font-black uppercase tracking-widest text-[10px]">사용자</TableHead>
                                    <TableHead className="text-slate-500 font-black uppercase tracking-widest text-[10px]">활동 유형</TableHead>
                                    <TableHead className="text-slate-500 font-black uppercase tracking-widest text-[10px]">대상 리소스</TableHead>
                                    <TableHead className="text-slate-500 font-black uppercase tracking-widest text-[10px]">상세 내역</TableHead>
                                </TableRow>
                            </TableHeader>
                            <TableBody>
                                {filteredLogs.length === 0 ? (
                                    <TableRow>
                                        <TableCell colSpan={5} className="text-center py-20 text-slate-600 font-bold uppercase tracking-widest text-xs">
                                            {searchTerm ? "검색 결과가 없습니다" : "No activity logs found"}
                                        </TableCell>
                                    </TableRow>
                                ) : (
                                    filteredLogs.map((log) => (
                                        <TableRow key={log.id} className="border-white/5 hover:bg-white/[0.02] transition-colors group">
                                            <TableCell className="text-slate-400 pl-10">
                                                <div className="flex items-center gap-3">
                                                    <div className="w-1.5 h-1.5 rounded-full bg-orange-500/40 group-hover:bg-orange-500 transition-colors"></div>
                                                    <div className="flex flex-col">
                                                        <span className="text-slate-200 font-bold text-xs">
                                                            {new Date(log.created_at).toLocaleDateString("ko-KR").replace(/\.$/, "")}
                                                        </span>
                                                        <span className="text-[10px] text-slate-500 font-medium font-mono">
                                                            {new Date(log.created_at).toLocaleTimeString("ko-KR", { hour12: false })}
                                                        </span>
                                                    </div>
                                                </div>
                                            </TableCell>
                                            <TableCell>
                                                <div className="flex items-center gap-3">
                                                    <div className={cn(
                                                        "w-9 h-9 rounded-2xl flex items-center justify-center text-xs font-black shadow-lg shadow-black/20 border border-white/5 transition-transform group-hover:scale-110",
                                                        log.user_name === "admin" ? "bg-orange-500/10 text-orange-500" : "bg-blue-500/10 text-blue-500"
                                                    )}>
                                                        {log.user_name ? log.user_name[0].toUpperCase() : "?"}
                                                    </div>
                                                    <span className="font-bold text-slate-200 text-sm">{log.user_name || "System"}</span>
                                                </div>
                                            </TableCell>
                                            <TableCell>
                                                <Badge className={cn(
                                                    "px-3 py-1 rounded-full border shadow-sm font-bold text-[10px] uppercase tracking-wider",
                                                    getActionStyle(log)
                                                )}>
                                                    {log.action_type}
                                                </Badge>
                                            </TableCell>
                                            <TableCell className="text-slate-400 text-xs font-mono">
                                                {log.resource} ({log.resource_id || "-"})
                                            </TableCell>
                                            <TableCell className="text-slate-500 text-xs">
                                                {formatDetail(log.details)}
                                            </TableCell>
                                        </TableRow>
                                    ))
                                )}
                            </TableBody>
                        </Table>
                    )}
                </div>
            </div>
        </div>
    );
}
