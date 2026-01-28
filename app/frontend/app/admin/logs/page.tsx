"use client";

import { useState, useEffect } from "react";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Search, Filter, Download, Clock, Loader2, AlertCircle } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import api from "@/lib/api";

/**
 * 감사 로그(Audit Log) 인터페이스 정의
 * 백엔드에서 내려오는 로그 객체의 구조와 일치해야 합니다.
 */
interface AuditLog {
    id: number;
    user_id: number | null;
    user_name: string | null;
    action_type: string;
    resource: string;
    resource_id: string | null;
    details: string | null;
    created_at: string;
}

export default function AuditLogsPage() {
    // 상태 관리: 로그 데이터, 로딩 상태, 에러 메시지, 검색어
    const [logs, setLogs] = useState<AuditLog[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [searchTerm, setSearchTerm] = useState("");

    /**
     * fetchLogs: 백엔드 API로부터 실제 감사 로그 데이터를 가져옵니다.
     * /api/v1/audit/ 엔드포인트를 호출합니다.
     */
    const fetchLogs = async () => {
        try {
            setLoading(true);
            const response: any = await api.get("/api/v1/audit/");
            // API 응답이 배열 형태인 것을 기대합니다.
            setLogs(response);
            setError(null);
        } catch (err) {
            console.error("Failed to fetch audit logs", err);
            setError("감사 로그를 불러오는 데 실패했습니다.");
        } finally {
            setLoading(false);
        }
    };

    // 컴포넌트 마운트 시 최초 1회 로그 데이터를 가져옵니다.
    useEffect(() => {
        fetchLogs();
    }, []);

    /**
     * filteredLogs: 검색어(searchTerm)를 기반으로 로그 목록을 실시간 필터링합니다.
     * null-safety를 위해 각 필드가 null일 가능성을 체크하고 빈 문자열로 처리합니다.
     */
    const filteredLogs = logs.filter(log => {
        const search = searchTerm.toLowerCase();
        // 사용자 이름, 활동 유형, 리소스 명칭, 상세 설명 중 하나라도 검색어를 포함하면 결과에 포함
        const userName = (log.user_name || "").toLowerCase();
        const actionType = (log.action_type || "").toLowerCase();
        const resource = (log.resource || "").toLowerCase();
        const details = (log.details || "").toLowerCase();

        return userName.includes(search) ||
            actionType.includes(search) ||
            resource.includes(search) ||
            details.includes(search);
    });

    /**
     * getStatusVariant: 활동 유형(action_type)에 따라 Badge의 스타일(색상)을 결정합니다.
     */
    const getStatusVariant = (action: string) => {
        if (action === "DELETE") return "bg-red-500/10 text-red-500 border-red-500/20";
        if (action === "CREATE") return "bg-green-500/10 text-green-500 border-green-500/20";
        if (action === "UPDATE") return "bg-blue-500/10 text-blue-500 border-blue-500/20";
        if (action === "SEARCH") return "bg-indigo-500/10 text-indigo-500 border-indigo-500/20";
        return "bg-slate-500/10 text-slate-500 border-slate-500/20";
    };

    return (
        <div className="p-8 h-full overflow-y-auto bg-slate-950 text-slate-100">
            <div className="max-w-6xl mx-auto space-y-8">
                <header className="flex items-center justify-between">
                    <div>
                        <h1 className="text-3xl font-bold tracking-tight text-white">감사 로그</h1>
                        <p className="text-slate-400 mt-1">시스템에서 발생한 모든 보안 및 작업 로그를 모니터링합니다.</p>
                    </div>
                    {/* 로그 내보내기 기능 (UI만 구현됨) */}
                    <Button variant="outline" className="border-slate-800 hover:bg-slate-800 gap-2 rounded-2xl">
                        <Download className="w-4 h-4" />
                        로그 내보내기 (CSV)
                    </Button>
                </header>

                <div className="flex gap-4">
                    {/* 검색 바: 실시간으로 filteredLogs 상태에 반영됩니다. */}
                    <div className="relative flex-1">
                        <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                        <Input
                            placeholder="사용자, 활동, 또는 상세 내용 검색..."
                            value={searchTerm}
                            onChange={(e) => setSearchTerm(e.target.value)}
                            className="pl-12 bg-slate-900 border-slate-800 rounded-2xl focus:ring-orange-500 py-6"
                        />
                    </div>
                    {/* 데이터 새로고침 버튼 */}
                    <Button variant="outline" onClick={fetchLogs} className="border-slate-800 hover:bg-slate-800 gap-2 bg-slate-900 rounded-2xl px-6">
                        <Clock className="w-4 h-4" />
                        새로고침
                    </Button>
                </div>

                <div className="bg-slate-900 border border-slate-800 rounded-[32px] shadow-2xl overflow-hidden min-h-[400px]">
                    <Table>
                        <TableHeader className="bg-slate-800/50">
                            <TableRow className="hover:bg-transparent border-slate-800">
                                <TableHead className="text-slate-300 font-semibold h-14 pl-8 w-[200px]">시간</TableHead>
                                <TableHead className="text-slate-300 font-semibold w-[150px]">사용자</TableHead>
                                <TableHead className="text-slate-300 font-semibold w-[120px]">활동</TableHead>
                                <TableHead className="text-slate-300 font-semibold w-[120px]">리소스</TableHead>
                                <TableHead className="text-slate-300 font-semibold pr-8">상세 내역</TableHead>
                            </TableRow>
                        </TableHeader>
                        <TableBody>
                            {/* 로딩 중일 때 로딩 애니메이션 표시 */}
                            {loading ? (
                                <TableRow>
                                    <TableCell colSpan={5} className="h-60 text-center">
                                        <div className="flex flex-col items-center justify-center gap-2 text-slate-500">
                                            <Loader2 className="w-8 h-8 animate-spin" />
                                            <span>로그를 불러오는 중...</span>
                                        </div>
                                    </TableCell>
                                </TableRow>
                            ) : error ? (
                                /* 에러 발생 시 경고 메시지 표시 */
                                <TableRow>
                                    <TableCell colSpan={5} className="h-60 text-center text-red-400 font-medium">
                                        <div className="flex flex-col items-center justify-center gap-2">
                                            <AlertCircle className="w-8 h-8" />
                                            <span>{error}</span>
                                        </div>
                                    </TableCell>
                                </TableRow>
                            ) : filteredLogs.length === 0 ? (
                                /* 검색 결과나 데이터가 없을 때 표시 */
                                <TableRow>
                                    <TableCell colSpan={5} className="h-60 text-center text-slate-500 font-medium">
                                        기록된 로그가 없습니다.
                                    </TableCell>
                                </TableRow>
                            ) : (
                                /* 실제 로그 데이터 렌더링 */
                                filteredLogs.map((log) => (
                                    <TableRow key={log.id} className="border-slate-800 hover:bg-slate-800/30 transition-colors h-16">
                                        <TableCell className="text-slate-400 pl-8 text-sm">
                                            {new Date(log.created_at).toLocaleString("ko-KR")}
                                        </TableCell>
                                        <TableCell>
                                            <div className="flex items-center gap-2">
                                                <div className="w-7 h-7 rounded-xl bg-orange-500/20 text-orange-500 flex items-center justify-center text-[10px] font-bold">
                                                    {(log.user_name || "U")[0].toUpperCase()}
                                                </div>
                                                <span className="font-medium">{log.user_name || "Unknown"}</span>
                                            </div>
                                        </TableCell>
                                        <TableCell>
                                            <Badge className={getStatusVariant(log.action_type)}>
                                                {log.action_type}
                                            </Badge>
                                        </TableCell>
                                        <TableCell>
                                            <code className="text-[10px] bg-slate-800 px-2 py-0.5 rounded text-slate-400 uppercase tracking-wider font-mono">
                                                {log.resource}
                                            </code>
                                        </TableCell>
                                        <TableCell className="text-slate-400 text-sm pr-8">
                                            {log.details}
                                        </TableCell>
                                    </TableRow>
                                ))
                            )}
                        </TableBody>
                    </Table>
                </div>
            </div>
        </div>
    );
}

