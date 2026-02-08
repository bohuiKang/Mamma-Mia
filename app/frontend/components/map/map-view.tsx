"use client";

import React, { useRef, useState, useEffect, useCallback, useMemo } from "react";
import Image from "next/image";
import { MapPin, Trash2, MousePointer2, Target } from "lucide-react";
import { cn } from "@/lib/utils";
import { useSearchStore } from "@/lib/store";
import { CircleSelection } from "@/lib/types";

interface MapViewProps {
  className?: string;
}

/**
 * MapView 컴포넌트
 * 지도 표시, CCTV 마커 렌더링, 탐색 구역(원) 그리기 기능을 담당합니다.
 * 화면 크기에 상관없이 일관성을 유지하기 위해 0-100 정규화된 좌표계를 사용합니다.
 */
export function MapView({ className }: MapViewProps) {
  const mapRef = useRef<HTMLDivElement>(null);
  const [imgDims, setImgDims] = useState<{ w: number; h: number } | null>(null);

  const {
    circles,
    addCircle,
    removeCircle,
    clearCircles,
    selectedCctvIds,
    setSelectedCctvIds,
    manualOverrideIds,
    toggleManualOverride,
    isDrawingMode,
    isSearching,
    cameras,
    fetchCameras
  } = useSearchStore();

  const [isDrawing, setIsDrawing] = useState(false);
  const [drawingStart, setDrawingStart] = useState<{ x: number; y: number } | null>(null);
  const [currentMouse, setCurrentMouse] = useState<{ x: number; y: number } | null>(null);

  // 초기 데이터(CCTV 목록) 로드
  useEffect(() => {
    fetchCameras();
  }, [fetchCameras]);

  /**
   * getCoverTransform
   * CSS 'object-cover' 속성을 사용할 때 이미지의 스케일과 잘려나간 오프셋을 계산합니다.
   * 화면의 픽셀 좌표를 원본 이미지 좌표로 매핑하는 데 필수적입니다.
   */
  const getCoverTransform = useCallback(() => {
    if (!mapRef.current || !imgDims) return null;
    const rect = mapRef.current.getBoundingClientRect();
    const containerRatio = rect.width / rect.height;
    const imageRatio = imgDims.w / imgDims.h;

    let scale, offsetX = 0, offsetY = 0;
    if (containerRatio > imageRatio) {
      // 컨테이너가 이미지보다 더 넓은 경우 (위아래가 잘림)
      scale = rect.width / imgDims.w;
      offsetY = (rect.height - imgDims.h * scale) / 2;
    } else {
      // 컨테이너가 이미지보다 더 세로로 긴 경우 (좌우가 잘림)
      scale = rect.height / imgDims.h;
      offsetX = (rect.width - imgDims.w * scale) / 2;
    }

    return { scale, offsetX, offsetY, rect };
  }, [imgDims]);

  /**
   * 좌표 변환: 퍼센트(0-100) -> 화면상의 픽셀(px)
   */
  const posToPixel = useCallback((x_pos: number, y_pos: number) => {
    const transform = getCoverTransform();
    if (!transform || !imgDims) return null;
    const { scale, offsetX, offsetY } = transform;
    return {
      x: (x_pos / 100) * imgDims.w * scale + offsetX,
      y: (y_pos / 100) * imgDims.h * scale + offsetY
    };
  }, [getCoverTransform, imgDims]);

  /**
   * 좌표 변환: 화면상의 픽셀(px) -> 퍼센트(0-100)
   */
  const pixelToPos = useCallback((x: number, y: number) => {
    const transform = getCoverTransform();
    if (!transform || !imgDims) return { x: 0, y: 0 };
    const { scale, offsetX, offsetY } = transform;
    return {
      x: ((x - offsetX) / (imgDims.w * scale)) * 100,
      y: ((y - offsetY) / (imgDims.h * scale)) * 100
    };
  }, [getCoverTransform, imgDims]);

  /**
   * 원 안에 들어와 있는 카메라들을 계산합니다.
   * 이미지 종횡비를 고려하여 화면상에 보이는 원과 실제 선택 범위가 일치하도록 합니다.
   */
  const getCamerasInCircles = useCallback((currentCircles: CircleSelection[]) => {
    if (currentCircles.length === 0 || !imgDims) return [];
    const imageRatio = imgDims.w / imgDims.h;

    return cameras.filter(camera => {
      // 오직 온라인 상태(status: "online")인 카메라만 탐색 대상에 포함
      if (camera.status !== "online") return false;

      const cx = camera.x_pos ?? 0;
      const cy = camera.y_pos ?? 0;
      return currentCircles.some(circle => {
        // 종횡비 보정된 Euclidean 거리 계산 (유클리드 거리)
        const dx = (cx - circle.center.lng) * imageRatio;
        const dy = cy - circle.center.lat;
        const distance = Math.sqrt(dx * dx + dy * dy);
        return distance <= (circle.radius);
      });
    }).map(c => c.id);
  }, [cameras, imgDims]);

  /**
   * 현재 그리고 있는 중인 원 안에 포함된 카메라 목록 (실시간 미리보기용)
   */
  const camsInDrawingCircle = useMemo(() => {
    if (!drawingStart || !currentMouse || !imgDims) return [];
    const imageRatio = imgDims.w / imgDims.h;
    const dx = (currentMouse.x - drawingStart.x) * imageRatio;
    const dy = currentMouse.y - drawingStart.y;
    const radius = Math.sqrt(dx * dx + dy * dy);

    return getCamerasInCircles([{
      id: "temp",
      center: { lat: drawingStart.y, lng: drawingStart.x },
      radius: radius
    }]);
  }, [drawingStart, currentMouse, getCamerasInCircles, imgDims]);

  /**
   * 저장된 원 + 수동 선택 상태를 결합하여 최종 선택된 CCTV 아이디 목록을 동기화합니다.
   * 로직: (원 안에 있는가 XOR 수동으로 클릭했는가)
   */
  useEffect(() => {
    const camsInCircles = getCamerasInCircles(circles);
    const finalIds = cameras.filter(cam => {
      // 최종 선택 목록 구성 시에도 온라인 상태 여부를 재확인
      if (cam.status !== "online") return false;

      const inCircle = camsInCircles.includes(cam.id);
      const isOverridden = manualOverrideIds.includes(cam.id);
      return inCircle !== isOverridden; // 유연한 조작을 위한 XOR 로직
    }).map(c => c.id);

    const combinedIds = Array.from(new Set([...finalIds, ...camsInDrawingCircle]));

    // [추가] CLEAR 버튼 클릭 시 지도의 모든 선택을 해제하기 위해 manualOverrideIds를 현재 원 내부 카메라들로 채웁니다.
    // XOR 로직이므로 (원 안=true) XOR (오버라이드=true) => (최종 선택=false) 가 됩니다.
    const _shouldClearMapSelection = useSearchStore.getState()._shouldClearMapSelection;
    if (_shouldClearMapSelection) {
      useSearchStore.setState({
        manualOverrideIds: camsInCircles,
        selectedCctvIds: [],
        _shouldClearMapSelection: false
      });
      return;
    }

    setSelectedCctvIds(combinedIds);
  }, [circles, manualOverrideIds, cameras, getCamerasInCircles, setSelectedCctvIds, camsInDrawingCircle]);

  /**
   * 클릭 상호작용: 첫 클릭 시 구역 시작, 두 번째 클릭 시 구역 확정 (Two-Click 방식)
   */
  /**
   * 마우스 이벤트 핸들러: 오른쪽 마우스 드래그를 통한 구역 지정
   */
  const handleMouseDown = (e: React.MouseEvent) => {
    // 0: 좌클릭, 1: 휠, 2: 우클릭
    if (e.button !== 2 || isSearching || !mapRef.current || !imgDims) return;

    const rect = mapRef.current.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    const pos = pixelToPos(x, y);

    clearCircles();
    setIsDrawing(true);
    setDrawingStart(pos);
    setCurrentMouse(pos);
  };

  const handleMouseUp = (e: React.MouseEvent) => {
    if (!isDrawing || e.button !== 2 || !imgDims || !drawingStart) {
      if (isDrawing) setIsDrawing(false);
      return;
    }

    const rect = mapRef.current?.getBoundingClientRect();
    if (!rect) return;
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    const pos = pixelToPos(x, y);

    const imageRatio = imgDims.w / imgDims.h;
    const dx = (pos.x - drawingStart.x) * imageRatio;
    const dy = pos.y - drawingStart.y;
    const radius = Math.sqrt(dx * dx + dy * dy);

    if (radius > 0.5) {
      addCircle({
        id: `circle-${Date.now()}`,
        center: { lat: drawingStart.y, lng: drawingStart.x },
        radius: radius,
      });
    }

    setIsDrawing(false);
    setDrawingStart(null);
    setCurrentMouse(null);
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDrawing || !mapRef.current || isSearching) return;
    const rect = mapRef.current.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    setCurrentMouse(pixelToPos(x, y));
  };

  const handleMarkerClick = (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    if (isSearching) return;

    // 비활성화된 카메라는 마커 클릭을 통한 수동 선택이 불가능하도록 차단
    const camera = cameras.find(c => c.id === id);
    if (camera?.status !== "online") return;

    toggleManualOverride(id);
  };

  return (
    <div className={cn("relative w-full h-full flex items-center justify-center bg-[#020408]", className)}>
      <div
        ref={mapRef}
        className={cn(
          "relative w-full h-full overflow-hidden select-none",
          isDrawing && "cursor-crosshair"
        )}
        onMouseDown={handleMouseDown}
        onMouseUp={handleMouseUp}
        onMouseMove={handleMouseMove}
        onContextMenu={(e) => e.preventDefault()}
      >
        <Image
          src="/map-background.png"
          alt="Map Background"
          fill
          className="object-cover opacity-90 transition-opacity duration-1000"
          priority
          onLoadingComplete={(img) => setImgDims({ w: img.naturalWidth, h: img.naturalHeight })}
        />

        {/* 확정된 탐색 구역 표시 */}
        {imgDims && circles.map((circle) => {
          const pos = posToPixel(circle.center.lng, circle.center.lat);
          if (!pos) return null;
          const transform = getCoverTransform();
          const radiusPx = (circle.radius / 100) * (transform?.scale ?? 1) * imgDims.h;

          return (
            <div
              key={circle.id}
              className="absolute rounded-full border-2 border-orange-500 bg-orange-500/10 pointer-events-none group shadow-[0_0_30px_rgba(249,115,22,0.1)] ring-1 ring-orange-500/20"
              style={{
                left: `${pos.x}px`,
                top: `${pos.y}px`,
                width: radiusPx * 2,
                height: radiusPx * 2,
                transform: "translate(-50%, -50%)",
              }}
            >
              <button
                className="absolute -top-4 -right-4 bg-red-500 hover:bg-red-600 text-white p-2 rounded-full opacity-0 group-hover:opacity-100 transition-all pointer-events-auto shadow-2xl z-40 hover:scale-110 active:scale-90"
                onClick={(e) => { e.stopPropagation(); removeCircle(circle.id); }}
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          );
        })}

        {/* 그리기 중인 영역 미리보기 */}
        {isDrawing && drawingStart && currentMouse && (
          (() => {
            const center = posToPixel(drawingStart.x, drawingStart.y);
            const mouse = posToPixel(currentMouse.x, currentMouse.y);
            if (!center || !mouse) return null;
            const dx = mouse.x - center.x;
            const dy = mouse.y - center.y;
            const radius = Math.sqrt(dx * dx + dy * dy);

            return (
              <div
                className="absolute rounded-full border-2 border-orange-400 bg-orange-400/20 pointer-events-none shadow-[0_0_50px_rgba(249,115,22,0.3)] animate-pulse"
                style={{
                  left: `${center.x}px`,
                  top: `${center.y}px`,
                  width: radius * 2,
                  height: radius * 2,
                  transform: "translate(-50%, -50%)",
                }}
              />
            );
          })()
        )}

        {/* CCTV 마커 레이어 */}
        {imgDims && cameras.map((camera) => {
          const transform = getCoverTransform();
          const pixel = posToPixel(camera.x_pos ?? 0, camera.y_pos ?? 0);
          if (!pixel || !transform) return null;

          // 반응형 안정성을 위해 픽셀을 퍼센트로 변환하여 스타일 적용
          const pctX = (pixel.x / transform.rect.width) * 100;
          const pctY = (pixel.y / transform.rect.height) * 100;

          const isSelected = selectedCctvIds.includes(camera.id);
          const isOverridden = manualOverrideIds.includes(camera.id);
          const isActive = camera.status === "online";

          return (
            <div
              key={camera.id}
              className={cn(
                "absolute flex flex-col items-center cursor-pointer transition-all duration-300 group",
                isSelected ? "z-20 scale-125" : "z-10 hover:scale-110",
                !isActive && "opacity-60 grayscale-[0.5]",
                isDrawingMode && "pointer-events-none"
              )}
              style={{
                left: `${pctX}%`,
                top: `${pctY}%`,
                transform: "translate(-50%, -100%)",
              }}
              onClick={(e) => handleMarkerClick(e, camera.id)}
            >
              <div className={cn(
                "relative p-2 rounded-full border-2 shadow-2xl transition-all",
                isSelected
                  ? "bg-orange-500 border-white ring-4 ring-orange-500/40 shadow-orange-500/60"
                  : isActive
                    ? "bg-slate-900 border-blue-500/40 group-hover:border-white shadow-blue-500/10"
                    : "bg-slate-800 border-slate-600 shadow-none"
              )}>
                <MapPin className={cn(
                  "w-4 h-4",
                  isSelected ? "text-white fill-white" : isActive ? "text-blue-400" : "text-slate-500"
                )} />
                {isOverridden && (
                  <div className="absolute -top-1 -right-1 w-3 h-3 bg-white rounded-full border-2 border-orange-600 shadow-sm animate-bounce" />
                )}
              </div>
              <div className="absolute top-full mt-2 px-2 py-1 bg-slate-900/90 backdrop-blur-md rounded border border-white/10 text-[9px] font-black text-white opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap shadow-2xl tracking-tighter flex flex-col items-center gap-0.5">
                <span>{camera.label}</span>
                {!isActive && <span className="text-[7px] text-red-400 uppercase tracking-tighter">● Disabled</span>}
              </div>
            </div>
          );
        })}
      </div>

      {/* 안내 UI (HUD) */}
      <div className="absolute top-10 left-10 pointer-events-none space-y-2">
        <div className="bg-black/60 backdrop-blur-3xl px-4 py-2 rounded-2xl border border-white/5 flex items-center gap-3">
          <Target className="w-4 h-4 text-orange-500" />
          <span className="text-[10px] font-black text-slate-400 uppercase tracking-widest">Active Search View</span>
        </div>
      </div>

      <div className="absolute bottom-10 right-10 flex flex-col items-end gap-4 pointer-events-none select-none">
        {isDrawing && (
          <div className="px-8 py-4 bg-orange-600/90 backdrop-blur-md text-white rounded-3xl shadow-[0_20px_50px_rgba(234,88,12,0.4)] flex items-center gap-4 animate-in fade-in slide-in-from-bottom-4 duration-500 border border-white/20">
            <div className="w-10 h-10 rounded-2xl bg-white/20 flex items-center justify-center">
              <MousePointer2 className="w-5 h-5 fill-current animate-pulse" />
            </div>
            <div className="flex flex-col">
              <span className="text-[10px] font-bold opacity-70 uppercase tracking-widest leading-none mb-1">Area Drawing</span>
              <span className="text-sm font-black uppercase tracking-tight">
                드래그하여 구역 설정 중...
              </span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
