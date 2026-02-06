"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Plus, Edit, Trash2, Camera, MapPin, Activity, Save, X, MousePointer2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import Image from "next/image";
import api from "@/lib/api";
import { CCTVCamera } from "@/lib/types";
import { cn } from "@/lib/utils";

export default function CCTVManagementPage() {
    const [cctvs, setCctvs] = useState<CCTVCamera[]>([]);
    const [loading, setLoading] = useState(true);
    const [isDialogOpen, setIsDialogOpen] = useState(false);
    const [isEditing, setIsEditing] = useState(false);
    const [currentId, setCurrentId] = useState<number | null>(null);
    const [imgDims, setImgDims] = useState<{ w: number; h: number } | null>(null);
    const mapRef = useRef<HTMLDivElement>(null);

    // Form State
    const [formData, setFormData] = useState({
        cctv_id: "",
        label: "",
        location: "",
        cctv_url: "",
        x_pos: 50,
        y_pos: 50,
        is_active: true,
        status: "offline"
    });

    useEffect(() => {
        fetchCCTVs();
    }, []);

    const fetchCCTVs = async () => {
        try {
            const response: any = await api.get("/api/v1/cctv/");
            const mapped: CCTVCamera[] = response.map((item: any) => ({
                id: item.cctv_id,
                db_id: item.id,
                label: item.label || "",
                location: item.location,
                cctv_url: item.cctv_url,
                x_pos: item.x_pos,
                y_pos: item.y_pos,
                status: item.status,
                is_active: item.is_active,
                lat: 0,
                lng: 0
            }));
            setCctvs(mapped);
        } catch (error) {
            console.error("Failed to fetch CCTVs:", error);
        } finally {
            setLoading(false);
        }
    };

    const handleOpenDialog = (cctv?: CCTVCamera) => {
        if (cctv) {
            setIsEditing(true);
            setCurrentId(cctv.db_id || null);
            setFormData({
                cctv_id: cctv.id || "",
                label: cctv.label || "",
                location: cctv.location || "",
                cctv_url: (cctv as any).cctv_url || "",
                x_pos: cctv.x_pos || 50,
                y_pos: cctv.y_pos || 50,
                is_active: cctv.is_active ?? true,
                status: cctv.status || "offline"
            });
        } else {
            setIsEditing(false);
            setCurrentId(null);
            setFormData({
                cctv_id: "",
                label: "",
                location: "",
                cctv_url: "",
                x_pos: 50,
                y_pos: 50,
                is_active: true,
                status: "offline"
            });
        }
        setIsDialogOpen(true);
    };

    // --- Precise Mapping Logic (Same as MapView) ---
    const getCoverTransform = useCallback(() => {
        if (!mapRef.current || !imgDims) return null;
        const rect = mapRef.current.getBoundingClientRect();
        const containerRatio = rect.width / rect.height;
        const imageRatio = imgDims.w / imgDims.h;

        let scale, offsetX = 0, offsetY = 0;
        if (containerRatio > imageRatio) {
            scale = rect.width / imgDims.w;
            offsetY = (rect.height - imgDims.h * scale) / 2;
        } else {
            scale = rect.height / imgDims.h;
            offsetX = (rect.width - imgDims.w * scale) / 2;
        }

        return { scale, offsetX, offsetY };
    }, [imgDims]);

    const posToPercentage = useCallback((x_pos: number, y_pos: number) => {
        const transform = getCoverTransform();
        if (!transform || !imgDims || !mapRef.current) return null;
        const rect = mapRef.current.getBoundingClientRect();
        const { scale, offsetX, offsetY } = transform;

        return {
            x: ((x_pos / 100) * imgDims.w * scale + offsetX) / rect.width * 100,
            y: ((y_pos / 100) * imgDims.h * scale + offsetY) / rect.height * 100
        };
    }, [getCoverTransform, imgDims]);

    const pixelToPos = useCallback((x: number, y: number) => {
        const transform = getCoverTransform();
        if (!transform || !imgDims) return { x: 0, y: 0 };
        const { scale, offsetX, offsetY } = transform;
        return {
            x: ((x - offsetX) / (imgDims.w * scale)) * 100,
            y: ((y - offsetY) / (imgDims.h * scale)) * 100
        };
    }, [getCoverTransform, imgDims]);

    const handleMapClick = (e: React.MouseEvent<HTMLDivElement>) => {
        if (!mapRef.current || !imgDims) return;
        const rect = mapRef.current.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;
        const pos = pixelToPos(x, y);

        // Clamp to 0-100
        const boundedX = Math.max(0, Math.min(100, pos.x));
        const boundedY = Math.max(0, Math.min(100, pos.y));
        setFormData(prev => ({ ...prev, x_pos: boundedX, y_pos: boundedY }));
    };

    const handleSubmit = async () => {
        // [유효성 검증] 필수 필드 체크
        if (!formData.cctv_id.trim()) {
            alert("카메라 ID(Device ID)를 입력해주세요.");
            return;
        }
        if (!formData.label.trim()) {
            alert("표시용 이름(Name)을 입력해주세요.");
            return;
        }
        if (!formData.cctv_url.trim()) {
            alert("CCTV URL (Edge API) 주소를 입력해주세요.");
            return;
        }

        try {
            if (isEditing && currentId) {
                await api.put(`/api/v1/cctv/${currentId}`, formData);
            } else {
                await api.post("/api/v1/cctv/", formData);
            }
            setIsDialogOpen(false);
            fetchCCTVs();
        } catch (error: any) {
            alert(`오류: ${error.response?.data?.detail || error.message}`);
        }
    };

    const handleDelete = async (db_id: number) => {
        if (!confirm("정말로 이 CCTV를 삭제하시겠습니까?")) return;
        try {
            await api.delete(`/api/v1/cctv/${db_id}`);
            fetchCCTVs();
        } catch (error) {
            alert("삭제 실패");
        }
    };

    const markerPos = posToPercentage(formData.x_pos, formData.y_pos);

    return (
        <div className="p-8 h-full overflow-y-auto bg-slate-950 text-slate-100">
            <div className="max-w-6xl mx-auto space-y-8">
                <header className="flex items-center justify-between">
                    <div>
                        <h1 className="text-3xl font-bold tracking-tight">CCTV 관리</h1>
                        <p className="text-slate-400 mt-1">시스템에 등록된 모든 CCTV 장치를 관리합니다.</p>
                    </div>
                    <Button
                        onClick={() => handleOpenDialog()}
                        className="bg-orange-500 hover:bg-orange-600 gap-2 font-bold rounded-2xl transition-all shadow-lg shadow-orange-500/20"
                    >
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
                            <p className="text-2xl font-bold">{cctvs.length}대</p>
                        </div>
                    </div>
                    <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 flex items-center gap-4 shadow-xl ring-1 ring-green-500/20">
                        <div className="p-4 bg-green-500/10 rounded-2xl">
                            <Activity className="w-6 h-6 text-green-500" />
                        </div>
                        <div>
                            <p className="text-sm text-slate-400">시스템 활성화</p>
                            <p className="text-2xl font-bold text-green-400">{cctvs.filter(c => c.is_active).length}대</p>
                        </div>
                    </div>
                    <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 flex items-center gap-4 shadow-xl">
                        <div className="p-4 bg-orange-500/10 rounded-2xl">
                            <MapPin className="w-6 h-6 text-orange-500" />
                        </div>
                        <div>
                            <p className="text-sm text-slate-400">구역 배치 완료</p>
                            <p className="text-2xl font-bold">{cctvs.length}대</p>
                        </div>
                    </div>
                </div>

                <div className="bg-slate-900 border border-slate-800 rounded-3xl shadow-2xl overflow-hidden">
                    <Table>
                        <TableHeader className="bg-slate-800/50">
                            <TableRow className="hover:bg-transparent border-slate-800">
                                <TableHead className="text-slate-300 font-semibold h-14 pl-6">카메라 ID</TableHead>
                                <TableHead className="text-slate-300 font-semibold">이름</TableHead>
                                <TableHead className="text-slate-300 font-semibold">위치명</TableHead>
                                <TableHead className="text-slate-300 font-semibold">좌표 (%)</TableHead>
                                <TableHead className="text-slate-300 font-semibold">운영 상태</TableHead>
                                <TableHead className="text-slate-300 font-semibold text-right pr-6">관리</TableHead>
                            </TableRow>
                        </TableHeader>
                        <TableBody>
                            {loading ? (
                                <TableRow><TableCell colSpan={6} className="text-center h-24 text-slate-500">로딩 중...</TableCell></TableRow>
                            ) : cctvs.length === 0 ? (
                                <TableRow><TableCell colSpan={6} className="text-center h-24 text-slate-500">등록된 CCTV가 없습니다.</TableCell></TableRow>
                            ) : (
                                cctvs.map((camera) => (
                                    <TableRow key={camera.id} className="border-slate-800 hover:bg-slate-800/30 transition-colors h-16">
                                        <TableCell className="font-mono text-slate-400 pl-6">{camera.id}</TableCell>
                                        <TableCell className="font-medium">{camera.label}</TableCell>
                                        <TableCell className="text-slate-400">{camera.location || "-"}</TableCell>
                                        <TableCell className="text-slate-500 text-xs font-mono">X:{camera.x_pos?.toFixed(1)}% Y:{camera.y_pos?.toFixed(1)}%</TableCell>
                                        <TableCell>
                                            {camera.is_active ? (
                                                <Badge className="bg-green-500/20 text-green-400 border-green-500/30">● 운영 중</Badge>
                                            ) : (
                                                <Badge variant="secondary" className="bg-slate-700 text-slate-400 border-slate-600">○ 비활성화</Badge>
                                            )}
                                        </TableCell>
                                        <TableCell className="text-right pr-6">
                                            <div className="flex justify-end gap-2">
                                                <Button variant="ghost" size="icon" className="h-9 w-9 text-slate-400 hover:text-white hover:bg-slate-700 rounded-xl transition-colors" onClick={() => handleOpenDialog(camera)}>
                                                    <Edit className="w-4 h-4" />
                                                </Button>
                                                <button onClick={() => camera.db_id && handleDelete(camera.db_id)} className="p-2.5 rounded-xl text-slate-500 hover:text-red-400 hover:bg-red-500/10 transition-all">
                                                    <Trash2 className="w-4 h-4" />
                                                </button>
                                            </div>
                                        </TableCell>
                                    </TableRow>
                                ))
                            )}
                        </TableBody>
                    </Table>
                </div>
            </div>

            <Dialog open={isDialogOpen} onOpenChange={setIsDialogOpen}>
                <DialogContent
                    className="bg-slate-900 border-slate-700 text-slate-50 !max-w-none !w-[98vw] !h-[95vh] overflow-hidden flex flex-col p-0 shadow-[0_40px_120px_rgba(0,0,0,0.8)] ring-1 ring-white/10 rounded-[1.5rem]"
                >
                    <div className="flex flex-col h-full">
                        <div className="px-8 py-5 bg-slate-950/60 border-b border-slate-700/50 flex items-center justify-between">
                            <div className="flex items-center gap-4">
                                <div className="w-10 h-10 bg-orange-500/20 rounded-xl flex items-center justify-center border border-orange-500/20">
                                    <Camera className="w-5 h-5 text-orange-400" />
                                </div>
                                <div>
                                    <DialogTitle className="text-xl font-bold tracking-tight">{isEditing ? "CCTV 정보 수정" : "CCTV 마스터 등록"}</DialogTitle>
                                    <p className="text-slate-500 text-xs mt-0.5 font-medium">지도에서 위치를 클릭하여 등록해 주세요.</p>
                                </div>
                            </div>

                        </div>

                        <div className="flex-1 flex overflow-hidden">
                            <div className="w-3/4 relative bg-[#05070a] overflow-hidden cursor-crosshair group" onClick={handleMapClick}>
                                <div ref={mapRef} className="w-full h-full relative">
                                    <Image
                                        src="/map-background.png"
                                        alt="Map Background"
                                        fill
                                        className="object-cover opacity-80 group-hover:opacity-100 transition-opacity duration-1000 select-none"
                                        priority
                                        onLoadingComplete={(img) => {
                                            setImgDims({ w: img.naturalWidth, h: img.naturalHeight });
                                        }}
                                    />

                                    {imgDims && markerPos && (
                                        <div
                                            className="absolute w-12 h-12 -ml-6 -mt-12 text-orange-500 pointer-events-none drop-shadow-[0_0_15px_rgba(249,115,22,0.7)]"
                                            style={{
                                                left: `${markerPos.x}%`,
                                                top: `${markerPos.y}%`,
                                            }}
                                        >
                                            <MapPin className="w-full h-full fill-current drop-shadow-lg" />
                                        </div>
                                    )}
                                </div>

                                <div className="absolute top-5 left-5">
                                    <div className="bg-black/60 backdrop-blur-md px-3 py-1.5 rounded-lg border border-white/5 flex items-center gap-4 shadow-2xl">
                                        <div className="flex flex-col">
                                            <span className="text-[9px] text-slate-500 font-bold uppercase tracking-widest leading-none">X Pos</span>
                                            <span className="text-sm font-mono text-orange-400 font-bold leading-none mt-1">{formData.x_pos.toFixed(2)}%</span>
                                        </div>
                                        <div className="w-px h-6 bg-white/10"></div>
                                        <div className="flex flex-col">
                                            <span className="text-[9px] text-slate-500 font-bold uppercase tracking-widest leading-none">Y Pos</span>
                                            <span className="text-sm font-mono text-orange-400 font-bold leading-none mt-1">{formData.y_pos.toFixed(2)}%</span>
                                        </div>
                                    </div>
                                </div>
                            </div>

                            <div className="w-1/4 overflow-y-auto px-10 py-10 flex flex-col gap-8 bg-slate-900/40 border-l border-slate-800">
                                <div className="space-y-6">
                                    <div className="space-y-2">
                                        <Label className="text-[11px] text-slate-400 font-bold uppercase tracking-wider ml-1">Device ID</Label>
                                        <Input
                                            value={formData.cctv_id || ""}
                                            onChange={(e) => setFormData({ ...formData, cctv_id: e.target.value })}
                                            placeholder="CAM-001"
                                            className="bg-slate-800/80 border-slate-600 focus:border-orange-500 focus:ring-1 focus:ring-orange-500/30 h-12 px-5 rounded-2xl text-sm font-mono text-white placeholder:text-slate-500 shadow-inner"
                                            disabled={isEditing}
                                        />
                                    </div>
                                    <div className="space-y-2">
                                        <Label className="text-[11px] text-slate-400 font-bold uppercase tracking-wider ml-1">Name</Label>
                                        <Input
                                            value={formData.label || ""}
                                            onChange={(e) => setFormData({ ...formData, label: e.target.value })}
                                            placeholder="중앙광장 A"
                                            className="bg-slate-800/80 border-slate-600 focus:border-orange-500 focus:ring-1 focus:ring-orange-500/30 h-12 px-5 rounded-2xl text-sm text-white placeholder:text-slate-500 shadow-inner"
                                        />
                                    </div>
                                    <div className="space-y-2">
                                        <Label className="text-[11px] text-slate-400 font-bold uppercase tracking-wider ml-1">Location</Label>
                                        <Input
                                            value={formData.location || ""}
                                            onChange={(e) => setFormData({ ...formData, location: e.target.value })}
                                            placeholder="북측 분수대 옆"
                                            className="bg-slate-800/80 border-slate-600 focus:border-orange-500 focus:ring-1 focus:ring-orange-500/30 h-12 px-5 rounded-2xl text-sm text-white placeholder:text-slate-500 shadow-inner"
                                        />
                                    </div>
                                    <div className="space-y-2">
                                        <Label className="text-[11px] text-slate-400 font-bold uppercase tracking-wider ml-1">CCTV URL (Edge API)</Label>
                                        <Input
                                            value={formData.cctv_url || ""}
                                            onChange={(e) => setFormData({ ...formData, cctv_url: e.target.value })}
                                            placeholder="http://edge-ip:8001"
                                            className="bg-slate-800/80 border-slate-600 focus:border-orange-500 focus:ring-1 focus:ring-orange-500/30 h-12 px-5 rounded-2xl font-mono text-[13px] text-white placeholder:text-slate-500 shadow-inner"
                                        />
                                    </div>
                                </div>

                                <div className="mt-auto space-y-4 pt-8">
                                    <div className="p-6 bg-slate-800/50 rounded-2xl border border-slate-700/50 flex items-center justify-between shadow-xl">
                                        <div className="space-y-0.5">
                                            <Label className="text-sm text-slate-200 font-bold">CCTV 운영 활성화</Label>
                                            <p className="text-[10px] text-slate-500">실시간 스트림 분석을 연동합니다.</p>
                                        </div>
                                        <Switch checked={formData.is_active} onCheckedChange={(checked) => setFormData({ ...formData, is_active: checked })} className="data-[state=checked]:bg-green-500" />
                                    </div>

                                    <div className="flex gap-4">
                                        <Button type="button" variant="outline" onClick={() => setIsDialogOpen(false)} className="flex-1 rounded-2xl border-slate-700 hover:bg-slate-800 h-14 font-bold">취소</Button>
                                        <Button onClick={handleSubmit} className="flex-[1.5] bg-orange-600 hover:bg-orange-500 gap-2 rounded-2xl h-14 font-bold text-white shadow-xl shadow-orange-500/20 active:scale-95 transition-all">
                                            <Save className="w-5 h-5" />
                                            {isEditing ? "업데이트" : "등록 완료"}
                                        </Button>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                </DialogContent>
            </Dialog>
        </div>
    );
}
