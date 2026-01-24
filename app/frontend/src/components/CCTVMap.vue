<template>
  <div 
    class="relative w-full h-[400px] bg-slate-900 rounded-3xl overflow-hidden border border-slate-800 cursor-crosshair select-none"
    @mousedown="startDrag"
    @mousemove="doDrag"
    @mouseup="endDrag"
    @mouseleave="endDrag"
    ref="mapContainer"
  >
    <!-- Map Background (Blueprint style) -->
    <div class="absolute inset-0 opacity-20 pointer-events-none">
       <div class="absolute inset-0" style="background-image: radial-gradient(#3b82f6 1px, transparent 1px); background-size: 30px 30px;"></div>
       <div class="absolute top-1/4 left-1/4 w-1/2 h-1/2 border-2 border-blue-500/30 rounded-full"></div>
       <div class="absolute top-0 left-1/2 w-0.5 h-full bg-blue-500/10"></div>
       <div class="absolute top-1/2 left-0 w-full h-0.5 bg-blue-500/10"></div>
    </div>

    <!-- Instructions -->
    <div class="absolute top-4 left-4 z-10">
       <div class="bg-black/60 backdrop-blur-md px-3 py-1.5 rounded-xl border border-white/10 text-[10px] font-bold text-slate-400">
         드래그하여 구역 내 카메라 일괄 선택
       </div>
    </div>

    <!-- CCTV Nodes -->
    <div 
      v-for="cam in cameras" 
      :key="cam.id"
      class="absolute transition-all duration-300"
      :style="{ left: cam.x + '%', top: cam.y + '%' }"
    >
      <div 
        @click.stop="toggleCamera(cam.id)"
        :class="['p-2 rounded-xl border-2 transition-all cursor-pointer shadow-lg', 
                 isSelected(cam.id) ? 'bg-blue-600 border-white scale-110' : 'bg-slate-800 border-slate-700 hover:border-blue-500 opacity-60']"
      >
        <CameraIcon :class="['w-4 h-4', isSelected(cam.id) ? 'text-white' : 'text-slate-400']" />
        
        <!-- Label on hover -->
        <div class="absolute bottom-full left-1/2 -translate-x-1/2 mb-2 opacity-0 group-hover:opacity-100 pointer-events-none">
           <div class="bg-slate-800 text-white text-[8px] px-2 py-1 rounded whitespace-nowrap shadow-xl border border-slate-700">
             {{ cam.name }}
           </div>
        </div>
      </div>
    </div>

    <!-- Selection Marquee -->
    <div 
      v-if="isDragging"
      class="absolute border-2 border-blue-500 bg-blue-500/10 z-20 pointer-events-none rounded-sm"
      :style="marqueeStyle"
    ></div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { CameraIcon } from 'lucide-vue-next'
import { useMiaSearchStore } from '../stores/miaSearch'

const store = useMiaSearchStore()
const mapContainer = ref(null)

const cameras = [
  { id: 'cam-001', name: '서울역 1번 출구', x: 25, y: 30 },
  { id: 'cam-002', name: '서울역 2번 출구', x: 30, y: 55 },
  { id: 'cam-003', name: '명동 중앙로', x: 70, y: 40 },
  { id: 'cam-004', name: '광화문 광장', x: 50, y: 15 },
  { id: 'cam-005', name: '강남역 11번 출구', x: 80, y: 75 },
  { id: 'cam-006', name: '홍대입구역 9번 출구', x: 15, y: 20 },
  { id: 'cam-007', name: '잠실역 8번 출구', x: 85, y: 25 },
]

const isDragging = ref(false)
const dragStart = ref({ x: 0, y: 0 })
const dragCurrent = ref({ x: 0, y: 0 })

const isSelected = (id) => store.selectedCameraIds.includes(id)

const toggleCamera = (id) => {
  const index = store.selectedCameraIds.indexOf(id)
  if (index > -1) {
    store.selectedCameraIds.splice(index, 1)
  } else {
    store.selectedCameraIds.push(id)
  }
}

const marqueeStyle = computed(() => {
  const left = Math.min(dragStart.value.x, dragCurrent.value.x)
  const top = Math.min(dragStart.value.y, dragCurrent.value.y)
  const width = Math.abs(dragStart.value.x - dragCurrent.value.x)
  const height = Math.abs(dragStart.value.y - dragCurrent.value.y)
  return {
    left: left + 'px',
    top: top + 'px',
    width: width + 'px',
    height: height + 'px'
  }
})

const startDrag = (e) => {
  const rect = mapContainer.value.getBoundingClientRect()
  isDragging.value = true
  dragStart.value = { x: e.clientX - rect.left, y: e.clientY - rect.top }
  dragCurrent.value = { ...dragStart.value }
}

const doDrag = (e) => {
  if (!isDragging.value) return
  const rect = mapContainer.value.getBoundingClientRect()
  dragCurrent.value = { x: e.clientX - rect.left, y: e.clientY - rect.top }
}

const endDrag = () => {
  if (!isDragging.value) return
  
  // Logic to select cameras inside the rectangle
  const rect = mapContainer.value.getBoundingClientRect()
  const left = (Math.min(dragStart.value.x, dragCurrent.value.x) / rect.width) * 100
  const top = (Math.min(dragStart.value.y, dragCurrent.value.y) / rect.height) * 100
  const right = (Math.max(dragStart.value.x, dragCurrent.value.x) / rect.width) * 100
  const bottom = (Math.max(dragStart.value.y, dragCurrent.value.y) / rect.height) * 100

  cameras.forEach(cam => {
    if (cam.x >= left && cam.x <= right && cam.y >= top && cam.y <= bottom) {
      if (!isSelected(cam.id)) store.selectedCameraIds.push(cam.id)
    }
  })

  isDragging.value = false
}
</script>
