"use client";

import { useEffect, useState } from "react";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Search, Filter, Download, Clock, Loader2 } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import api from "@/lib/api";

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
}

export default function AuditLogsPage() {
    // 상태 관리: 로그 데이터, 로딩 상태, 에러 메시지, 검색어
    const [logs, setLogs] = useState<AuditLog[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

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

    const formatDetail = (detail: string | null) => {
        if (!detail) return "-";
        return detail.length > 50 ? detail.substring(0, 50) + "..." : detail;
    };

    return (
        <div className="p-8 h-full overflow-y-auto bg-slate-950 text-slate-100">
            <div className="max-w-6xl mx-auto space-y-8">
                <header className="flex items-center justify-between">
                    <div>
                        <h1 className="text-3xl font-bold tracking-tight text-white">감사 로그</h1>
                        <p className="text-slate-400 mt-1">시스템에서 발생한 모든 보안 및 작업 로그를 모니터링합니다.</p>
                    </div>
                    <Button variant="outline" className="border-slate-800 hover:bg-slate-800 gap-2 rounded-2xl" onClick={fetchLogs}>
                        <Download className="w-4 h-4" />
                        로그 새로고침
                    </Button>
                </header>

                <div className="flex gap-4">
                    {/* 검색 바: 실시간으로 filteredLogs 상태에 반영됩니다. */}
                    <div className="relative flex-1">
                        <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                        <Input
                            placeholder="사용자, 활동 검색..."
                            className="pl-12 bg-slate-900 border-slate-800 rounded-2xl focus:ring-orange-500 py-6"
                        />
                    </div>
                </div>

                <div className="bg-slate-900 border border-slate-800 rounded-[32px] shadow-2xl overflow-hidden">
                    {loading ? (
                        <div className="flex flex-col items-center justify-center py-20 gap-4">
                            <Loader2 className="w-10 h-10 text-orange-500 animate-spin" />
                            <p className="text-slate-500 font-medium">데이터를 불러오는 중입니다...</p>
                        </div>
                    ) : error ? (
                        <div className="py-20 text-center text-red-500">{error}</div>
                    ) : (
                        <Table>
                            <TableHeader className="bg-slate-800/50">
                                <TableRow className="hover:bg-transparent border-slate-800">
                                    <TableHead className="text-slate-300 font-semibold h-14 pl-8">시간</TableHead>
                                    <TableHead className="text-slate-300 font-semibold">사용자</TableHead>
                                    <TableHead className="text-slate-300 font-semibold">활동</TableHead>
                                    <TableHead className="text-slate-300 font-semibold">리소스</TableHead>
                                    <TableHead className="text-slate-300 font-semibold">상세 내용</TableHead>
                                </TableRow>
                            </TableHeader>
                            <TableBody>
                                {logs.length === 0 ? (
                                    <TableRow>
                                        <TableCell colSpan={5} className="text-center py-10 text-slate-500">
                                            기록된 감사 로그가 없습니다.
                                        </TableCell>
                                    </TableRow>
                                ) : (
                                    logs.map((log) => (
                                        <TableRow key={log.id} className="border-slate-800 hover:bg-slate-800/30 transition-colors h-16">
                                            <TableCell className="text-slate-400 pl-8">
                                                <div className="flex items-center gap-2 text-xs">
                                                    <Clock className="w-3 h-3 text-orange-500" />
                                                    {new Date(log.created_at).toLocaleString("ko-KR")}
                                                </div>
                                            </TableCell>
                                            <TableCell>
                                                <div className="flex items-center gap-2">
                                                    <div className="w-7 h-7 rounded-xl bg-orange-500/20 text-orange-500 flex items-center justify-center text-[10px] font-bold">
                                                        {log.user_name ? log.user_name[0].toUpperCase() : "?"}
                                                    </div>
                                                    <span className="font-medium">{log.user_name || "System"}</span>
                                                </div>
                                            </TableCell>
                                            <TableCell>
                                                <Badge className="bg-orange-500/10 text-orange-500 border-orange-500/20 text-[10px]">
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
            </div >
        </div >
    );
}
