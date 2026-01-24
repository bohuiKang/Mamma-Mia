<template>
  <aside class="w-80 border-l border-slate-900 bg-slate-950 flex flex-col h-full overflow-hidden">
    <!-- Watchlist Section -->
    <div class="border-b border-slate-900 shrink-0">
      <div class="p-4 flex items-center justify-between">
        <div class="flex items-center gap-2">
          <StarIcon class="h-5 w-5 text-blue-500" />
          <h3 class="text-sm font-bold text-white uppercase tracking-wider">관심목록</h3>
        </div>
        <span class="text-xs font-bold text-slate-500">{{ store.watchlist.length }}개</span>
      </div>
      
      <div v-if="store.watchlist.length > 0" class="px-4 pb-4">
        <div class="grid grid-cols-1 gap-4">
          <!-- Large thumbnail like the image -->
          <div
            v-for="item in store.watchlist.slice(0, 1)"
            :key="item.id"
            class="relative group rounded-2xl overflow-hidden bg-slate-900 aspect-square border border-slate-800 shadow-2xl"
          >
            <img
              :src="item.thumbnail"
              class="w-full h-full object-cover"
            />
            <!-- Target Name Overlay -->
            <div class="absolute bottom-0 left-0 right-0 p-3 bg-gradient-to-t from-black/90 via-black/40 to-transparent text-center">
              <p class="text-xs font-bold text-white">
                {{ item.name || '대상자 ' + item.id.slice(-1).toUpperCase() }}
              </p>
            </div>
            <!-- Remove Button -->
            <button
               @click="store.removeFromWatchlist(item.id)"
               class="absolute top-2 right-2 p-1.5 bg-black/60 hover:bg-red-500/80 rounded-lg text-white opacity-0 group-hover:opacity-100 transition-all"
            >
               <Trash2Icon class="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>
      <div v-else class="px-4 pb-6 text-center">
        <p class="text-xs text-slate-600 font-bold uppercase tracking-widest italic opacity-40">비어 있음</p>
      </div>
    </div>

    <!-- Alerts Section -->
    <div class="border-b border-slate-900 shrink-0 flex flex-col min-h-0">
      <div class="p-4 flex items-center justify-between">
        <div class="flex items-center gap-2">
          <BellIcon class="h-5 w-5 text-blue-500" />
          <h3 class="text-sm font-bold text-white uppercase tracking-wider">실시간 알림</h3>
        </div>
        <span v-if="alertCount > 0" class="flex h-5 w-5 items-center justify-center rounded-full bg-red-600 text-white text-[10px] font-bold">
           {{ alertCount }}
        </span>
      </div>
      <div class="px-4 pb-4 space-y-2 overflow-y-auto custom-scrollbar flex-1">
        <div
          v-for="alert in mockAlerts"
          :key="alert.id"
          :class="['flex items-start gap-3 p-3 rounded-xl text-[11px] font-medium transition-all', 
                   alert.type === 'detection' ? 'bg-blue-900/20 text-blue-400' : 
                   alert.type === 'warning' ? 'bg-red-950/40 text-red-500 border border-red-900/50' : 'bg-slate-900 text-slate-400']"
        >
          <div class="shrink-0 mt-0.5">
            <SearchIcon v-if="alert.type === 'detection'" class="h-4 w-4" />
            <AlertTriangleIcon v-else-if="alert.type === 'warning'" class="h-4 w-4" />
          </div>
          <div class="min-w-0 flex-1">
            <p class="leading-relaxed">{{ alert.message }}</p>
            <p class="text-[9px] opacity-60 font-mono mt-1">
              {{ alert.timestamp }}
            </p>
          </div>
        </div>
      </div>
    </div>

    <!-- Recent Searches Section -->
    <div class="flex-1 min-h-0 flex flex-col">
      <div class="p-4 flex items-center justify-between">
        <div class="flex items-center gap-2">
          <ClockIcon class="h-5 w-5 text-blue-500" />
          <h3 class="text-sm font-bold text-white uppercase tracking-wider">최근 검색</h3>
        </div>
      </div>
      <div class="flex-1 overflow-y-auto px-4 pb-4 space-y-4 custom-scrollbar">
        <button
          v-for="(search, index) in mockRecentSearches"
          :key="index"
          @click="store.searchQuery = search.query"
          class="w-full text-left group"
        >
          <p class="text-xs font-bold text-slate-200 group-hover:text-blue-400 transition-colors">
            {{ search.query }}
          </p>
          <p class="text-[10px] text-slate-500 font-medium mt-1 uppercase tracking-tighter">
            {{ search.timestamp }}
          </p>
        </button>
      </div>
    </div>
  </aside>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useMiaSearchStore } from '../stores/miaSearch'
import { 
  StarIcon, BellIcon, ClockIcon, RotateCcwIcon, 
  Trash2Icon, ChevronRightIcon, AlertTriangleIcon, SearchIcon 
} from 'lucide-vue-next'

const store = useMiaSearchStore()

const alertCount = computed(() => mockAlerts.value.filter(a => a.type === 'detection' || a.type === 'warning').length)

const mockAlerts = ref([
  { id: 1, type: 'detection', message: '서울역 1번 출구에서 유사 대상 감지', timestamp: '15:01:45' },
  { id: 2, type: 'detection', message: '강남역 11번 출구에서 유사 대상 감지', timestamp: '15:00:32' },
  { id: 3, type: 'warning', message: '홍대입구역 9번 출구 카메라 오프라인', timestamp: '14:55:00' },
])

const mockRecentSearches = ref([
  { query: '분홍색 원피스를 입은 여아', timestamp: '1월 21일 오후 02:45' },
  { query: '빨간 점퍼를 입은 5세 남아', timestamp: '1월 21일 오후 02:45' },
  { query: '빨간 점퍼를 입은 5세 남아', timestamp: '1월 21일 오후 02:45' },
  { query: '빨간 점퍼를 입은 5세 남아', timestamp: '1월 21일 오전 10:05' },
  { query: '분홍색 원피스를 입은 여아', timestamp: '1월 20일 오후 02:10' },
])
</script>

<style scoped>
.custom-scrollbar::-webkit-scrollbar {
  width: 3px;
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
