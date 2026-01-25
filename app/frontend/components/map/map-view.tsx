"use client";

import React from "react"

import { useEffect, useRef, useState, useCallback } from "react";
import { useSearchStore, DEMO_CAMERAS } from "@/lib/store";
import type { CircleSelection } from "@/lib/types";
import { cn } from "@/lib/utils";
import { ZoomIn, ZoomOut, Layers, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";

interface MapViewProps {
  className?: string;
}

export function MapView({ className }: MapViewProps) {
  const mapRef = useRef<HTMLDivElement>(null);
  const [zoom, setZoom] = useState(15);
  const [center, setCenter] = useState({ lat: 37.5665, lng: 126.978 });
  const [isDragging, setIsDragging] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });
  const [offset, setOffset] = useState({ x: 0, y: 0 });
  const [drawingCircle, setDrawingCircle] = useState<{
    center: { x: number; y: number };
    radius: number;
  } | null>(null);

  const {
    circles,
    addCircle,
    removeCircle,
    updateCircleRadius,
    selectedCctvIds,
    setSelectedCctvIds,
    isDrawingMode,
  } = useSearchStore();

  // Convert lat/lng to pixel position
  const latLngToPixel = useCallback(
    (lat: number, lng: number) => {
      const scale = Math.pow(2, zoom) * 0.5;
      const x = (lng - center.lng) * scale * 1000 + offset.x;
      const y = (center.lat - lat) * scale * 1000 + offset.y;
      return { x, y };
    },
    [zoom, center, offset]
  );

  // Convert pixel to lat/lng
  const pixelToLatLng = useCallback(
    (x: number, y: number) => {
      const scale = Math.pow(2, zoom) * 0.5;
      const lng = (x - offset.x) / (scale * 1000) + center.lng;
      const lat = center.lat - (y - offset.y) / (scale * 1000);
      return { lat, lng };
    },
    [zoom, center, offset]
  );

  // Calculate distance between two points
  const calculateDistance = (
    p1: { x: number; y: number },
    p2: { x: number; y: number }
  ) => {
    return Math.sqrt(Math.pow(p2.x - p1.x, 2) + Math.pow(p2.y - p1.y, 2));
  };

  // Check if camera is inside circle
  const isCameraInCircle = useCallback(
    (camera: (typeof DEMO_CAMERAS)[0], circle: CircleSelection) => {
      const cameraPixel = latLngToPixel(camera.lat, camera.lng);
      const circlePixel = latLngToPixel(circle.center.lat, circle.center.lng);
      const distance = calculateDistance(cameraPixel, circlePixel);
      const radiusInPixels = (circle.radius / 100) * Math.pow(2, zoom - 10);
      return distance <= radiusInPixels;
    },
    [latLngToPixel, zoom]
  );

  // Update selected cameras based on circles
  useEffect(() => {
    if (circles.length === 0) {
      return;
    }

    const selectedIds = DEMO_CAMERAS.filter((camera) =>
      circles.some((circle) => isCameraInCircle(camera, circle))
    ).map((c) => c.id);

    setSelectedCctvIds(selectedIds);
  }, [circles, isCameraInCircle, setSelectedCctvIds]);

  // Handle mouse events for drawing
  const handleMouseDown = (e: React.MouseEvent) => {
    if (!mapRef.current) return;

    const rect = mapRef.current.getBoundingClientRect();
    const x = e.clientX - rect.left - rect.width / 2;
    const y = e.clientY - rect.top - rect.height / 2;

    if (isDrawingMode) {
      setDrawingCircle({ center: { x, y }, radius: 0 });
    } else {
      setIsDragging(true);
      setDragStart({ x: e.clientX - offset.x, y: e.clientY - offset.y });
    }
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!mapRef.current) return;

    const rect = mapRef.current.getBoundingClientRect();
    const x = e.clientX - rect.left - rect.width / 2;
    const y = e.clientY - rect.top - rect.height / 2;

    if (drawingCircle) {
      const radius = calculateDistance(drawingCircle.center, { x, y });
      setDrawingCircle({ ...drawingCircle, radius });
    } else if (isDragging) {
      setOffset({
        x: e.clientX - dragStart.x,
        y: e.clientY - dragStart.y,
      });
    }
  };

  const handleMouseUp = () => {
    if (drawingCircle && drawingCircle.radius > 10) {
      const centerLatLng = pixelToLatLng(
        drawingCircle.center.x,
        drawingCircle.center.y
      );
      const radiusInMeters =
        (drawingCircle.radius * 100) / Math.pow(2, zoom - 10);

      addCircle({
        id: `circle-${Date.now()}`,
        center: centerLatLng,
        radius: Math.round(radiusInMeters),
      });
    }
    setDrawingCircle(null);
    setIsDragging(false);
  };

  const handleWheel = (e: React.WheelEvent) => {
    e.preventDefault();
    const delta = e.deltaY > 0 ? -1 : 1;
    setZoom((z) => Math.max(10, Math.min(20, z + delta)));
  };

  const handleZoomIn = () => setZoom((z) => Math.min(20, z + 1));
  const handleZoomOut = () => setZoom((z) => Math.max(10, z - 1));
  const handleReset = () => {
    setZoom(15);
    setOffset({ x: 0, y: 0 });
  };

  return (
    <div
      ref={mapRef}
      className={cn(
        "relative w-full h-full overflow-hidden bg-[#1a1e24] select-none",
        isDrawingMode && "cursor-crosshair",
        className
      )}
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
      onMouseLeave={handleMouseUp}
      onWheel={handleWheel}
      role="application"
      aria-label="지도 뷰어"
    >
      {/* Real map background */}
      <div
        className="absolute inset-0"
        style={{
          backgroundImage: `url('/map-background.png')`,
          backgroundSize: `${100 * (zoom / 15)}%`,
          backgroundPosition: `calc(50% + ${offset.x}px) calc(50% + ${offset.y}px)`,
          backgroundRepeat: "no-repeat",
        }}
      />

      {/* Selection circles */}
      {circles.map((circle) => {
        const pixel = latLngToPixel(circle.center.lat, circle.center.lng);
        const radiusInPixels = (circle.radius / 100) * Math.pow(2, zoom - 10);
        return (
          <div
            key={circle.id}
            className="absolute rounded-full border-2 border-primary bg-primary/20 pointer-events-auto cursor-pointer"
            style={{
              left: `calc(50% + ${pixel.x}px)`,
              top: `calc(50% + ${pixel.y}px)`,
              width: radiusInPixels * 2,
              height: radiusInPixels * 2,
              transform: "translate(-50%, -50%)",
            }}
            onClick={(e) => {
              e.stopPropagation();
              if (!isDrawingMode) {
                removeCircle(circle.id);
              }
            }}
            title={`반지름: ${circle.radius}m (클릭하여 삭제)`}
          >
            <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-1 px-2 py-1 bg-card rounded text-xs whitespace-nowrap">
              {circle.radius}m
            </div>
          </div>
        );
      })}

      {/* Drawing circle preview */}
      {drawingCircle && (
        <div
          className="absolute rounded-full border-2 border-primary/60 bg-primary/10 pointer-events-none"
          style={{
            left: `calc(50% + ${drawingCircle.center.x}px)`,
            top: `calc(50% + ${drawingCircle.center.y}px)`,
            width: drawingCircle.radius * 2,
            height: drawingCircle.radius * 2,
            transform: "translate(-50%, -50%)",
          }}
        />
      )}

      {/* CCTV Markers */}
      {DEMO_CAMERAS.map((camera) => {
        const pixel = latLngToPixel(camera.lat, camera.lng);
        const isSelected = selectedCctvIds.includes(camera.id);

        return (
          <div
            key={camera.id}
            className={cn(
              "absolute flex flex-col items-center cursor-pointer transition-all duration-200 hover:z-10",
              isSelected && "z-10"
            )}
            style={{
              left: `calc(50% + ${pixel.x}px)`,
              top: `calc(50% + ${pixel.y}px)`,
              transform: "translate(-50%, -100%)",
            }}
            onClick={(e) => {
              e.stopPropagation();
            }}
            role="button"
            aria-label={`CCTV ${camera.name}, 상태: ${camera.status === "online" ? "온라인" : "오프라인"}`}
            tabIndex={0}
          >
            {/* Marker pin */}
            <div
              className={cn(
                "relative w-8 h-10 flex items-start justify-center",
                isSelected && "scale-125"
              )}
            >
              <svg viewBox="0 0 24 32" className="w-full h-full">
                <path
                  d="M12 0C5.4 0 0 5.4 0 12c0 9 12 20 12 20s12-11 12-20c0-6.6-5.4-12-12-12z"
                  fill={isSelected ? "#5A6CFF" : "#3a4252"}
                  stroke={isSelected ? "#fff" : "#5A6CFF"}
                  strokeWidth="1.5"
                />
                <circle cx="12" cy="11" r="5" fill="#1a1e24" />
                {/* Status indicator */}
                <circle
                  cx="12"
                  cy="11"
                  r="3"
                  fill={camera.status === "online" ? "#22c55e" : "#ef4444"}
                />
              </svg>
            </div>
            {/* Label */}
            <div
              className={cn(
                "mt-1 px-2 py-0.5 rounded text-xs font-medium whitespace-nowrap",
                isSelected
                  ? "bg-primary text-primary-foreground"
                  : "bg-card/90 text-card-foreground"
              )}
            >
              {camera.name}
            </div>
          </div>
        );
      })}

      {/* Map controls */}
      <div className="absolute top-4 right-4 flex flex-col gap-2">
        <Button
          variant="secondary"
          size="icon"
          onClick={handleZoomIn}
          aria-label="확대"
        >
          <ZoomIn className="w-4 h-4" />
        </Button>
        <Button
          variant="secondary"
          size="icon"
          onClick={handleZoomOut}
          aria-label="축소"
        >
          <ZoomOut className="w-4 h-4" />
        </Button>
        <Button
          variant="secondary"
          size="icon"
          onClick={handleReset}
          aria-label="초기화"
        >
          <RotateCcw className="w-4 h-4" />
        </Button>
        <Button variant="secondary" size="icon" aria-label="레이어">
          <Layers className="w-4 h-4" />
        </Button>
      </div>

      {/* Zoom indicator */}
      <div className="absolute bottom-4 right-4 px-3 py-1.5 bg-card/90 rounded text-sm">
        확대: {zoom}x
      </div>

      {/* Drawing mode indicator */}
      {isDrawingMode && (
        <div className="absolute top-4 left-1/2 -translate-x-1/2 px-4 py-2 bg-primary text-primary-foreground rounded-full text-sm font-medium animate-pulse">
          구역 선택 모드: 클릭 후 드래그하여 원을 그리세요
        </div>
      )}
    </div>
  );
}
