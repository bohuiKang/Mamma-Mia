<template>
  <div class="h-full flex bg-slate-950 overflow-hidden">
    <!-- Main Content -->
    <div class="flex-1 flex flex-col min-w-0 overflow-hidden">
      <!-- Top Search Bar -->
      <SearchForm />

      <!-- Content Area: Tripartite Layout -->
      <div class="flex-1 flex min-h-0 border-t border-slate-900">
        <!-- Left: Past Candidates -->
        <div 
          :class="['border-r border-slate-900 flex flex-col transition-all duration-500 bg-slate-950/50', 
                   expandedPane === 'past' ? 'flex-[3]' : (expandedPane === null ? 'w-80' : 'w-0 opacity-0 overflow-hidden')]"
        >
          <div class="p-4 border-b border-slate-900 flex items-center justify-between shrink-0">
            <div>
              <h2 class="text-xs font-bold text-slate-400 uppercase tracking-widest">과거 데이터 후보군</h2>
              <p class="text-[10px] text-slate-600 mt-1 font-mono">{{ store.candidates.length }}명의 후보 발견</p>
            </div>
            <button @click="toggleExpand('past')" class="p-1.5 hover:bg-slate-900 rounded-lg text-slate-600 transition-colors">
              <Maximize2Icon v-if="expandedPane !== 'past'" class="w-4 h-4" />
              <Minimize2Icon v-else class="w-4 h-4" />
            </button>
          </div>
          
          <div class="flex-1 overflow-y-auto p-4 space-y-3 custom-scrollbar">
            <div 
              v-for="c in store.candidates" 
              :key="c.id"
              @click="store.selectedCandidate = c"
              :class="['group cursor-pointer p-3 rounded-2xl border transition-all', 
                       store.selectedCandidate?.id === c.id ? 'bg-blue-600/10 border-blue-500/50 shadow-[0_0_20px_rgba(59,130,246,0.1)]' : 'bg-slate-900/40 border-slate-800 hover:border-slate-700']"
            >
              <div class="flex gap-4">
                <div class="w-16 h-20 rounded-xl overflow-hidden flex-shrink-0 bg-slate-800 border border-slate-700">
                  <img :src="c.thumbnail" class="w-full h-full object-cover group-hover:scale-110 transition-transform duration-500" />
                </div>
                <div class="flex-1 min-w-0 flex flex-col justify-center">
                  <div class="flex justify-between items-start mb-1.5">
                    <span class="text-[10px] font-bold text-blue-400 font-mono bg-blue-400/10 px-1.5 py-0.5 rounded-sm">{{ (c.similarity * 100).toFixed(0) }}% 일치</span>
                    <span class="text-[9px] text-slate-600 font-mono">{{ c.timestamp.split(' ')[1] }}</span>
                  </div>
                  <p class="text-[11px] text-slate-200 font-bold truncate">{{ c.cameraName }}</p>
                  <p class="text-[10px] text-slate-500 mt-1 font-mono truncate uppercase">{{ c.id }}</p>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Center: Clip Player / Preview -->
        <div 
          :class="['flex flex-col transition-all duration-500 bg-slate-950', 
                   expandedPane === 'player' ? 'flex-[10]' : (expandedPane === null ? 'flex-1' : 'w-0 opacity-0 overflow-hidden')]"
        >
          <div v-if="store.selectedCandidate" class="h-full flex flex-col">
             <div class="p-4 border-b border-slate-900 flex items-center justify-between shrink-0 bg-slate-950/50 backdrop-blur-md">
               <div class="flex items-center gap-3">
                 <div class="w-10 h-10 rounded-xl bg-blue-600/10 flex items-center justify-center text-blue-400 border border-blue-500/20">
                   <VideoIcon class="w-5 h-5" />
                 </div>
                 <div>
                   <h3 class="text-sm font-bold text-white">{{ store.selectedCandidate.id }} 재시청</h3>
                   <p class="text-[10px] text-slate-500 font-medium">{{ store.selectedCandidate.cameraName }} • {{ store.selectedCandidate.timestamp }}</p>
                 </div>
               </div>
               <button @click="toggleExpand('player')" class="p-1.5 hover:bg-slate-900 rounded-lg text-slate-600 transition-colors">
                 <Maximize2Icon v-if="expandedPane !== 'player'" class="w-4 h-4" />
                 <Minimize2Icon v-else class="w-4 h-4" />
               </button>
             </div>
             
             <div class="flex-1 bg-black relative flex items-center justify-center overflow-hidden">
                <!-- Video Stream Background (Placeholder) -->
                <div class="absolute inset-0 opacity-20 pointer-events-none">
                   <div class="absolute inset-0" style="background-image: radial-gradient(#1e293b 2px, transparent 2px); background-size: 40px 40px;"></div>
                </div>

                <div class="text-center z-10 transition-opacity duration-1000">
                  <PlayCircleIcon class="w-24 h-24 mx-auto mb-6 text-blue-500/20 animate-pulse" />
                  <p class="text-[10px] font-bold text-slate-600 uppercase tracking-[0.3em]">Streaming from edge storage</p>
                </div>
                
                <!-- Mock Bounding Box -->
                <div class="absolute inset-0 pointer-events-none p-16">
                  <div class="w-32 h-48 border-2 border-blue-500/50 rounded-lg shadow-[0_0_30px_rgba(59,130,246,0.2)] flex flex-col justify-end p-2 transition-all">
                     <span class="bg-blue-500 text-white text-[8px] font-bold px-1.5 py-0.5 rounded-sm w-fit shadow-xl">MATCH: 92%</span>
                  </div>
                </div>

                <!-- HUD Elements -->
                <div class="absolute top-6 left-6 flex flex-col gap-2">
                   <div class="bg-black/60 backdrop-blur-md px-3 py-1.5 rounded-lg border border-white/10 text-[10px] font-bold text-white uppercase tracking-widest flex items-center gap-2">
                      <span class="w-2 h-2 rounded-full bg-red-600 animate-pulse"></span>
                      LIVE FEED
                   </div>
                </div>
             </div>
          </div>
          <div v-else class="h-full flex items-center justify-center text-slate-800 bg-slate-950">
            <div class="text-center">
               <div class="relative inline-block mb-6">
                 <MousePointerClickIcon class="w-16 h-16 opacity-5" />
                 <div class="absolute inset-0 animate-ping opacity-10 bg-blue-500 rounded-full scale-50"></div>
               </div>
               <p class="text-[10px] uppercase tracking-[0.4em] font-bold text-slate-700">후보를 선택하여 클립을 재생하세요</p>
            </div>
          </div>
        </div>

        <!-- Right: Real-time Discoveries -->
        <div 
          :class="['border-l border-slate-900 flex flex-col transition-all duration-500 bg-slate-950/50', 
                   expandedPane === 'realtime' ? 'flex-[3]' : (expandedPane === null ? 'w-80' : 'w-0 opacity-0 overflow-hidden')]"
        >
          <div class="p-4 border-b border-slate-900 flex items-center justify-between shrink-0">
            <div>
              <div class="flex items-center gap-2">
                <h2 class="text-xs font-bold text-slate-400 uppercase tracking-widest">실시간 발견</h2>
                <span class="w-1.5 h-1.5 rounded-full bg-red-500 animate-pulse"></span>
              </div>
              <p class="text-[10px] text-slate-600 mt-1 font-medium">현재 탐색 구역 실시간 탐지 내역</p>
            </div>
            <button @click="toggleExpand('realtime')" class="p-1.5 hover:bg-slate-900 rounded-lg text-slate-600 transition-colors">
              <Maximize2Icon v-if="expandedPane !== 'realtime'" class="w-4 h-4" />
              <Minimize2Icon v-else class="w-4 h-4" />
            </button>
          </div>
          
          <div class="flex-1 overflow-y-auto p-4 space-y-4 custom-scrollbar">
            <div 
              v-for="c in store.realtimeCandidates" 
              :key="c.id"
              class="group bg-slate-900/60 border border-slate-800 rounded-2xl overflow-hidden hover:border-red-500/50 transition-all hover:bg-slate-900 shadow-lg"
            >
              <div class="aspect-video relative overflow-hidden bg-slate-800">
                 <img :src="c.thumbnail" class="w-full h-full object-cover group-hover:scale-110 transition-transform duration-700 opacity-80" />
                 <div class="absolute top-2 right-2 bg-red-600/90 backdrop-blur-md text-[8px] font-bold text-white px-2 py-0.5 rounded-sm shadow-xl">LIVE</div>
                 <div class="absolute inset-0 bg-gradient-to-t from-slate-950/80 to-transparent"></div>
              </div>
              <div class="p-4">
                 <div class="flex justify-between items-center mb-2">
                   <span class="text-[10px] font-bold text-red-400 uppercase tracking-tighter">{{ c.cameraName }}</span>
                   <span class="text-[9px] text-slate-600 font-mono">{{ c.timestamp.split(' ')[1] }}</span>
                 </div>
                 <div class="flex items-center justify-between">
                   <span class="text-[10px] text-slate-400 font-mono uppercase tracking-widest">{{ c.id }}</span>
                   <button @click="store.addToWatchlist(c)" class="p-1.5 bg-slate-800 hover:bg-amber-500/10 hover:text-amber-500 rounded-lg transition-colors text-slate-600">
                     <StarIcon class="w-4 h-4" />
                   </button>
                 </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Right Sidebar (Fixed image look) -->
    <SearchSidebar v-if="expandedPane === null" />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useMiaSearchStore } from '../stores/miaSearch'
import SearchForm from '../components/SearchForm.vue'
import SearchSidebar from '../components/SearchSidebar.vue'
import { 
  Maximize2Icon, Minimize2Icon, VideoIcon, PlayCircleIcon, 
  MousePointerClickIcon, StarIcon, CameraIcon 
} from 'lucide-vue-next'

const store = useMiaSearchStore()
const expandedPane = ref(null)

const toggleExpand = (pane) => {
  if (expandedPane.value === pane) {
    expandedPane.value = null
  } else {
    expandedPane.value = pane
  }
}
</script>

<style scoped>
.flex-[3] { flex: 3; }
.flex-[10] { flex: 10; }

.custom-scrollbar::-webkit-scrollbar {
  width: 4px;
}
.custom-scrollbar::-webkit-scrollbar-track {
  background: transparent;
}
.custom-scrollbar::-webkit-scrollbar-thumb {
  background: #1e293b;
  border-radius: 10px;
}
.custom-scrollbar::-webkit-scrollbar-thumb:hover {
  background: #334155;
}
</style>
