"use client";

import { useState } from "react";
import { useSearchStore, DEMO_CAMERAS } from "@/lib/store";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Plus, Edit, Trash2, Camera, MapPin, Activity } from "lucide-react";
import { Badge } from "@/components/ui/badge";

export default function CCTVManagementPage() {
    const [cameras, setCameras] = useState(DEMO_CAMERAS);

    const handleDelete = (id: string) => {
        if (confirm("정말로 이 CCTV를 삭제하시겠습니까?")) {
            setCameras(cameras.filter(c => c.id !== id));
        }
    };

    return (
        <div className="p-8 h-full overflow-y-auto bg-slate-950 text-slate-100">
            <div className="max-w-6xl mx-auto space-y-8">
                <header className="flex items-center justify-between">
                    <div>
                        <h1 className="text-3xl font-bold tracking-tight">CCTV 관리</h1>
                        <p className="text-slate-400 mt-1">시스템에 등록된 모든 CCTV 장치를 관리합니다.</p>
                    </div>
                    <Button className="bg-orange-500 hover:bg-orange-600 gap-2 font-bold rounded-2xl">
                        <Plus className="w-4 h-4" />
                        새 CCTV 추가
                    </Button>
                </header>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                    <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 flex items-center gap-4 shadow-xl">
                        <div className="p-4 bg-blue-500/10 rounded-2xl">
                            <Camera className="w-6 h-6 text-blue-500" />
                        </div>
                        <div>
                            <p className="text-sm text-slate-400">전체 카메라</p>
                            <p className="text-2xl font-bold">{cameras.length}대</p>
                        </div>
                    </div>
                    <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 flex items-center gap-4 shadow-xl">
                        <div className="p-4 bg-green-500/10 rounded-2xl">
                            <Activity className="w-6 h-6 text-green-500" />
                        </div>
                        <div>
                            <p className="text-sm text-slate-400">온라인</p>
                            <p className="text-2xl font-bold">{cameras.filter(c => c.status === "online").length}대</p>
                        </div>
                    </div>
                    <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 flex items-center gap-4 shadow-xl">
                        <div className="p-4 bg-orange-500/10 rounded-2xl">
                            <MapPin className="w-6 h-6 text-orange-500" />
                        </div>
                        <div>
                            <p className="text-sm text-slate-400">구역 배치 완료</p>
                            <p className="text-2xl font-bold">{cameras.length}대</p>
                        </div>
                    </div>
                </div>

                <div className="bg-slate-900 border border-slate-800 rounded-3xl shadow-2xl overflow-hidden">
                    <Table>
                        <TableHeader className="bg-slate-800/50">
                            <TableRow className="hover:bg-transparent border-slate-800">
                                <TableHead className="text-slate-300 font-semibold h-14 pl-6">카메라 ID</TableHead>
                                <TableHead className="text-slate-300 font-semibold">이름</TableHead>
                                <TableHead className="text-slate-300 font-semibold">위치 (Lat, Lng)</TableHead>
                                <TableHead className="text-slate-300 font-semibold">상태</TableHead>
                                <TableHead className="text-slate-300 font-semibold text-right pr-6">관리</TableHead>
                            </TableRow>
                        </TableHeader>
                        <TableBody>
                            {cameras.map((camera) => (
                                <TableRow key={camera.id} className="border-slate-800 hover:bg-slate-800/30 transition-colors h-16">
                                    <TableCell className="font-mono text-slate-400 pl-6">{camera.id}</TableCell>
                                    <TableCell className="font-medium">{camera.name}</TableCell>
                                    <TableCell className="text-slate-400">
                                        {camera.lat.toFixed(4)}, {camera.lng.toFixed(4)}
                                    </TableCell>
                                    <TableCell>
                                        <Badge className={camera.status === "online" ? "bg-green-500/10 text-green-500 border-green-500/20" : "bg-red-500/10 text-red-500 border-red-500/20"}>
                                            {camera.status === "online" ? "● 온라인" : "○ 오프라인"}
                                        </Badge>
                                    </TableCell>
                                    <TableCell className="text-right pr-6">
                                        <div className="flex justify-end gap-2">
                                            <Button variant="ghost" size="icon" className="h-8 w-8 text-slate-400 hover:text-white hover:bg-slate-700 rounded-xl">
                                                <Edit className="w-4 h-4" />
                                            </Button>
                                            <button
                                                onClick={() => handleDelete(camera.id)}
                                                className="p-2 rounded-xl text-slate-400 hover:text-red-500 hover:bg-red-500/10 transition-colors"
                                            >
                                                <Trash2 className="w-4 h-4" />
                                            </button>
                                        </div>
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
