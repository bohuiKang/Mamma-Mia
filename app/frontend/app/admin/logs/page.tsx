"use client";

import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Search, Filter, Download, Clock } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

const MOCK_LOGS = [
    { id: 1, user: "admin", action: "LOGIN", status: "SUCCESS", ip: "192.168.1.1", time: "2026-01-24 10:15:22" },
    { id: 2, user: "operator", action: "SEARCH", status: "SUCCESS", ip: "192.168.1.5", time: "2026-01-24 10:18:45" },
    { id: 3, user: "admin", action: "CCTV_DELETE", status: "WARNING", ip: "192.168.1.1", time: "2026-01-24 10:25:10" },
    { id: 4, user: "operator", action: "CCTV_VIEW", status: "SUCCESS", ip: "192.168.1.5", time: "2026-01-24 10:30:05" },
    { id: 5, user: "unknown", action: "LOGIN_FAIL", status: "FAILURE", ip: "210.10.22.4", time: "2026-01-24 10:45:00" },
    { id: 6, user: "admin", action: "USER_CREATE", status: "SUCCESS", ip: "192.168.1.1", time: "2026-01-24 11:02:30" },
];

export default function AuditLogsPage() {
    return (
        <div className="p-8 h-full overflow-y-auto bg-slate-950 text-slate-100">
            <div className="max-w-6xl mx-auto space-y-8">
                <header className="flex items-center justify-between">
                    <div>
                        <h1 className="text-3xl font-bold tracking-tight text-white">감사 로그</h1>
                        <p className="text-slate-400 mt-1">시스템에서 발생한 모든 보안 및 작업 로그를 모니터링합니다.</p>
                    </div>
                    <Button variant="outline" className="border-slate-800 hover:bg-slate-800 gap-2 rounded-2xl">
                        <Download className="w-4 h-4" />
                        로그 내보내기 (CSV)
                    </Button>
                </header>

                <div className="flex gap-4">
                    <div className="relative flex-1">
                        <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                        <Input
                            placeholder="사용자, 활동, 또는 IP 검색..."
                            className="pl-12 bg-slate-900 border-slate-800 rounded-2xl focus:ring-orange-500 py-6"
                        />
                    </div>
                    <Button variant="outline" className="border-slate-800 hover:bg-slate-800 gap-2 bg-slate-900 rounded-2xl px-6">
                        <Filter className="w-4 h-4" />
                        필터
                    </Button>
                </div>

                <div className="bg-slate-900 border border-slate-800 rounded-[32px] shadow-2xl overflow-hidden">
                    <Table>
                        <TableHeader className="bg-slate-800/50">
                            <TableRow className="hover:bg-transparent border-slate-800">
                                <TableHead className="text-slate-300 font-semibold h-14 pl-8">시간</TableHead>
                                <TableHead className="text-slate-300 font-semibold">사용자</TableHead>
                                <TableHead className="text-slate-300 font-semibold">활동</TableHead>
                                <TableHead className="text-slate-300 font-semibold">상태</TableHead>
                                <TableHead className="text-slate-300 font-semibold text-right pr-8">IP 주소</TableHead>
                            </TableRow>
                        </TableHeader>
                        <TableBody>
                            {MOCK_LOGS.map((log) => (
                                <TableRow key={log.id} className="border-slate-800 hover:bg-slate-800/30 transition-colors h-16">
                                    <TableCell className="text-slate-400 pl-8">
                                        <div className="flex items-center gap-2">
                                            <Clock className="w-3 h-3 text-orange-500" />
                                            {log.time}
                                        </div>
                                    </TableCell>
                                    <TableCell>
                                        <div className="flex items-center gap-2">
                                            <div className="w-7 h-7 rounded-xl bg-orange-500/20 text-orange-500 flex items-center justify-center text-[10px] font-bold">
                                                {log.user[0].toUpperCase()}
                                            </div>
                                            <span className="font-medium">{log.user}</span>
                                        </div>
                                    </TableCell>
                                    <TableCell>
                                        <code className="text-[11px] bg-slate-800 px-2 py-1 rounded-lg text-orange-400 uppercase tracking-wider font-mono">
                                            {log.action}
                                        </code>
                                    </TableCell>
                                    <TableCell>
                                        <Badge className={
                                            log.status === "SUCCESS" ? "bg-green-500/10 text-green-500 border-green-500/20" :
                                                log.status === "FAILURE" ? "bg-red-500/10 text-red-500 border-red-500/20" :
                                                    "bg-yellow-500/10 text-yellow-500 border-yellow-500/20"
                                        }>
                                            {log.status}
                                        </Badge>
                                    </TableCell>
                                    <TableCell className="text-right font-mono text-slate-500 text-xs pr-8">
                                        {log.ip}
                                    </TableCell>
                                </TableRow>
                            ))}
                        </TableBody>
                    </Table>
                </div>
            </div>
        </div>
    );
}
