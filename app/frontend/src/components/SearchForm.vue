<template>
  <div class="p-6 bg-slate-900/50 border-b border-slate-800">
    <div class="flex flex-col gap-6">
      <div class="flex items-start gap-6">
        <!-- Search Input -->
        <div class="flex-1 space-y-2">
          <label class="text-[10px] font-bold text-slate-500 uppercase tracking-widest ml-1">자연어 검색</label>
          <div class="relative group">
            <SearchIcon class="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-slate-500 group-focus-within:text-blue-500 transition-colors" />
            <input 
              v-model="store.searchQuery"
              type="text"
              class="w-full bg-slate-900 border border-slate-700 rounded-2xl pl-12 pr-4 py-3.5 text-white placeholder-slate-600 focus:outline-none focus:ring-2 focus:ring-blue-500/50 focus:border-blue-500 transition-all font-medium"
              placeholder="예: 빨간 점퍼를 입은 5세 남아, 흰색 운동화"
            />
          </div>
        </div>

        <!-- Time Range -->
        <div class="flex items-end gap-3">
          <div class="space-y-2">
            <label class="text-[10px] font-bold text-slate-500 uppercase tracking-widest ml-1">시작 시간</label>
            <input 
              v-model="store.startTime"
              type="text"
              class="w-48 bg-slate-900 border border-slate-700 rounded-xl px-4 py-3 text-sm text-slate-300 font-mono focus:outline-none focus:border-blue-500 transition-colors"
            />
          </div>
          <div class="space-y-2">
            <label class="text-[10px] font-bold text-slate-500 uppercase tracking-widest ml-1">종료 시간</label>
            <input 
              v-model="store.endTime"
              type="text"
              :disabled="store.isLiveMode"
              class="w-48 bg-slate-900 border border-slate-700 rounded-xl px-4 py-3 text-sm text-slate-300 font-mono focus:outline-none focus:border-blue-500 transition-colors disabled:opacity-30"
            />
          </div>
          <div class="flex items-center gap-2 pb-3.5">
            <input 
              type="checkbox" 
              id="live-mode" 
              v-model="store.isLiveMode"
              class="w-4 h-4 rounded border-slate-700 bg-slate-900 text-blue-600 focus:ring-blue-500/50"
            >
            <label for="live-mode" class="text-[10px] font-bold text-slate-500 uppercase cursor-pointer">실시간</label>
          </div>
        </div>

        <!-- Search Button -->
        <div class="pt-6">
          <button 
            @click="store.startSearch"
            :disabled="store.isSearching || !store.searchQuery"
            class="bg-blue-600 hover:bg-blue-700 disabled:bg-slate-800 disabled:text-slate-600 text-white px-8 py-3.5 rounded-2xl font-bold shadow-lg shadow-blue-600/20 transition-all flex items-center gap-2"
          >
            <template v-if="store.isSearching">
              <span class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>
              분석 중...
            </template>
            <template v-else>
              <PlayIcon class="w-4 h-4 fill-current" />
              수색 시작
            </template>
          </button>
        </div>
      </div>

      <!-- Area Selection Toggle -->
      <div>
        <button 
          @click="showMap = !showMap"
          class="flex items-center gap-2 text-xs font-bold text-slate-500 hover:text-white transition-colors"
        >
          <MapPinIcon class="w-4 h-4" />
          <span>탐색 구역 및 카메라 선택</span>
          <span v-if="store.selectedCameraIds.length > 0" class="bg-blue-600/20 text-blue-400 px-2 py-0.5 rounded text-[10px]">
            {{ store.selectedCameraIds.length }}개 선택됨
          </span>
          <ChevronDownIcon v-if="!showMap" class="w-4 h-4" />
          <ChevronUpIcon v-else class="w-4 h-4" />
        </button>
        
        <div v-if="showMap" class="mt-4">
           <CCTVMap />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useMiaSearchStore } from '../stores/miaSearch'
import { SearchIcon, PlayIcon, MapPinIcon, ChevronDownIcon, ChevronUpIcon, MapIcon } from 'lucide-vue-next'
import CCTVMap from './CCTVMap.vue'

const store = useMiaSearchStore()
const showMap = ref(false)
</script>
