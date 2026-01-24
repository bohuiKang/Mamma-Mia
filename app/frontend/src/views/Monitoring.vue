<template>
  <div class="h-full flex flex-col p-8 space-y-8 overflow-hidden bg-slate-950">
    <!-- Header -->
    <div class="flex items-center justify-between shrink-0 px-2">
      <div>
        <h1 class="text-3xl font-bold text-white tracking-tight">실시간 모니터링</h1>
        <p class="text-slate-400 mt-1 font-medium italic opacity-60">
          기본 CCTV 4개 채널 실시간 스트림
        </p>
      </div>
    </div>

    <!-- 2x2 CCTV Grid -->
    <div class="flex-1 grid grid-cols-2 gap-4 min-h-0">
      <div 
        v-for="camera in displayCameras" 
        :key="camera.id"
        class="bg-slate-900 border border-slate-800 rounded-2xl overflow-hidden relative group shadow-2xl"
      >
        <img :src="camera.url" class="w-full h-full object-cover opacity-60 group-hover:opacity-80 transition-opacity" />
        
        <!-- Overlay Info -->
        <div class="absolute inset-0 p-4 flex flex-col justify-between pointer-events-none">
          <div class="flex justify-between items-start">
            <div class="bg-black/60 backdrop-blur-md px-3 py-1.5 rounded-xl border border-white/10">
              <p class="text-xs font-bold text-white">{{ camera.name }}</p>
              <p class="text-[10px] text-slate-400">{{ camera.location }}</p>
            </div>
            <div class="bg-red-600 text-[10px] font-bold text-white px-2 py-0.5 rounded-md flex items-center gap-1">
              <span class="w-1 h-1 rounded-full bg-white animate-pulse"></span>
              LIVE
            </div>
          </div>
          
          <div class="flex justify-between items-end">
             <div class="text-[10px] text-slate-500 font-mono bg-black/40 px-2 py-1 rounded">
               30 FPS • 1080P
             </div>
             <button class="pointer-events-auto p-2 bg-white/10 hover:bg-white/20 rounded-full backdrop-blur-md border border-white/10 transition-all">
                <MaximizeIcon class="w-4 h-4 text-white" />
             </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useMiaSearchStore } from '../stores/miaSearch'
import { MaximizeIcon } from 'lucide-vue-next'

const store = useMiaSearchStore()

const displayCameras = computed(() => {
  return store.cameras.filter(c => store.dashboardCameras.includes(c.id)).slice(0, 4)
})

const onlineCameraCount = computed(() => {
  return store.cameras.filter(c => c.status === 'online').length
})
</script>
