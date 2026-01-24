<template>
  <div v-if="isOpen" class="fixed inset-0 z-[120] flex items-center justify-center p-4 bg-black/90 backdrop-blur-md">
    <div class="w-full max-w-6xl aspect-video bg-slate-900 rounded-3xl overflow-hidden border border-white/10 shadow-2xl flex flex-col">
      <!-- Header -->
      <div class="p-4 border-b border-white/5 flex items-center justify-between">
        <div class="flex items-center gap-4">
          <button @click="close" class="p-2 hover:bg-slate-800 rounded-full transition-colors">
            <XIcon class="w-6 h-6 text-white" />
          </button>
          <div class="space-y-0.5">
            <h2 class="text-white font-bold">{{ title }}</h2>
            <p class="text-[10px] text-slate-500 uppercase tracking-widest">{{ location }} • 세션: {{ sessionId }}</p>
          </div>
        </div>
        <div class="flex gap-2">
          <span class="px-3 py-1 bg-red-500/10 text-red-500 border border-red-500/20 rounded-full text-xs font-bold animate-pulse">녹화 중</span>
        </div>
      </div>

      <!-- Player & Info Grid -->
      <div class="flex-1 flex overflow-hidden">
        <!-- Video Canvas area -->
        <div class="flex-1 bg-black relative flex items-center justify-center">
          <div class="absolute inset-0 flex items-center justify-center text-slate-700">
             <VideoIcon class="w-20 h-20 opacity-20" />
             <p class="absolute bottom-1/3 text-xs uppercase tracking-widest font-bold opacity-30">스트림 소스: RTSP://EDGE-ENode-01</p>
          </div>
          
          <!-- Mock Overlays -->
          <div class="absolute top-8 left-8 border-2 border-green-500 w-32 h-44 rounded-lg flex flex-col justify-end p-2">
             <span class="bg-green-500 text-black text-[8px] font-bold px-1 rounded self-start">대상 일치: 94%</span>
          </div>

          <!-- Controls -->
          <div class="absolute bottom-0 inset-x-0 h-20 bg-gradient-to-t from-black/80 to-transparent flex items-center px-8 gap-6">
            <button @click="togglePlay" class="text-white hover:text-blue-400 transition-colors">
              <PlayIcon v-if="!isPlaying" class="w-10 h-10 fill-current" />
              <PauseIcon v-else class="w-10 h-10 fill-current" />
            </button>
            <div class="flex-1 space-y-2">
              <div class="flex justify-between text-[10px] text-slate-400 font-mono">
                <span>{{ formatTime(currentTime) }}</span>
                <span>{{ formatTime(duration) }}</span>
              </div>
              <div class="group relative h-1.5 bg-slate-800 rounded-full cursor-pointer">
                <div class="bg-blue-600 h-full rounded-full relative" :style="{ width: (currentTime/duration)*100 + '%' }">
                  <div class="absolute right-0 top-1/2 -translate-y-1/2 w-4 h-4 bg-white rounded-full shadow-lg scale-0 group-hover:scale-100 transition-transform"></div>
                </div>
                
                <!-- Timeline Markers (Epic 4) -->
                <div 
                  v-for="marker in markers" 
                  :key="marker.id"
                  class="absolute top-0 bottom-0 w-0.5 bg-amber-500 shadow-[0_0_8px_rgba(245,158,11,0.8)] cursor-pointer group/marker"
                  :style="{ left: (marker.time/duration)*100 + '%' }"
                  @click.stop="seek(marker.time)"
                >
                  <div class="absolute bottom-full mb-2 left-1/2 -translate-x-1/2 opacity-0 group-hover/marker:opacity-100 transition-opacity">
                    <div class="bg-amber-500 text-black text-[8px] font-bold px-1.5 py-0.5 rounded whitespace-nowrap">
                       탐지 시점 @ {{ formatTime(marker.time) }}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Right Panel: Image Timeline -->
        <aside class="w-72 border-l border-white/5 flex flex-col">
          <div class="p-4 border-b border-white/5">
            <h3 class="text-xs font-bold text-slate-500 uppercase tracking-widest">이미지 타임라인</h3>
          </div>
          <div class="flex-1 overflow-y-auto p-4 space-y-4">
            <div 
              v-for="item in markers" 
              :key="item.id"
              class="group cursor-pointer space-y-2"
              @click="seek(item.time)"
            >
              <div class="aspect-video rounded-lg overflow-hidden border border-slate-800 group-hover:border-amber-500 transition-all">
                <img :src="item.thumb" class="w-full h-full object-cover grayscale group-hover:grayscale-0 transition-all" />
              </div>
              <div class="flex items-center justify-between text-[10px]">
                <span class="text-slate-400 font-mono">{{ formatTime(item.time) }}</span>
                <span class="text-amber-500 font-bold">일치</span>
              </div>
            </div>
          </div>
        </aside>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, defineExpose } from 'vue'
import { XIcon, VideoIcon, PlayIcon, PauseIcon, MapPinIcon } from 'lucide-vue-next'

const isOpen = ref(false)
const title = ref('Target Replay')
const location = ref('Sector B-Gate 4')
const sessionId = ref('S-2024-0012')
const isPlaying = ref(false)
const currentTime = ref(360)
const duration = ref(1200)

const markers = ref([
  { id: 1, time: 240, thumb: 'https://picsum.photos/seed/m1/200/120' },
  { id: 2, time: 360, thumb: 'https://picsum.photos/seed/m2/200/120' },
  { id: 3, time: 850, thumb: 'https://picsum.photos/seed/m3/200/120' },
])

const open = (data) => {
  if (data) {
    title.value = data.title || title.value
    location.value = data.location || location.value
  }
  isOpen.value = true
}

const close = () => {
  isOpen.value = false
  isPlaying.value = false
}

const togglePlay = () => isPlaying.value = !isPlaying.value

const seek = (time) => {
  currentTime.value = time
  isPlaying.value = true
}

const formatTime = (seconds) => {
  const m = Math.floor(seconds / 60)
  const s = Math.floor(seconds % 60)
  return `${m}:${s.toString().padStart(2, '0')}`
}

defineExpose({ open })
</script>
