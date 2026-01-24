<template>
  <div class="space-y-6">
    <div class="flex items-center justify-between">
      <h3 class="text-xl font-bold text-white tracking-tight">탐지된 후보군</h3>
      <div class="flex gap-2">
        <span class="text-xs text-slate-400 bg-slate-800 px-3 py-1 rounded-full border border-slate-700">유사도 > 70%</span>
      </div>
    </div>

    <!-- Candidate Grid -->
    <div class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-6">
      <div 
        v-for="group in groups" 
        :key="group.group_id"
        class="relative group cursor-pointer"
        @click="expandGroup(group)"
      >
        <!-- Stack Effect -->
        <div class="absolute -inset-1.5 bg-slate-700 rounded-2xl transform translate-x-1 translate-y-1 z-0"></div>
        <div class="absolute -inset-1 bg-slate-600 rounded-2xl transform translate-x-0.5 translate-y-0.5 z-0"></div>
        
        <div class="relative z-10 bg-slate-800 rounded-2xl overflow-hidden border border-slate-700 group-hover:border-blue-500 transition-all duration-300">
          <div class="aspect-[3/4] relative">
            <img :src="group.main_img" class="w-full h-full object-cover" />
            <div class="absolute inset-0 bg-gradient-to-t from-slate-900 via-transparent to-transparent opacity-60"></div>
            
            <!-- Tags -->
            <div class="absolute top-2 left-2 flex flex-wrap gap-1">
              <span v-for="tag in group.tags" :key="tag" class="text-[8px] font-bold bg-black/50 backdrop-blur-md text-white px-1.5 py-0.5 rounded border border-white/10 uppercase tracking-tighter">
                {{ tag }}
              </span>
            </div>

            <!-- Score Badge -->
            <div class="absolute top-2 right-2 bg-blue-600 text-[10px] font-bold text-white px-2 py-0.5 rounded-full shadow-lg">
              {{ (group.score * 100).toFixed(0) }}%
            </div>

            <!-- Count Badge -->
            <div class="absolute bottom-2 right-2 bg-slate-900/80 backdrop-blur-md text-white px-2 py-1 rounded-lg text-xs font-bold border border-white/10">
              +{{ group.count }}장
            </div>
          </div>

          <div class="p-3">
            <div class="flex items-center justify-between mb-1">
              <span class="text-[10px] font-bold text-blue-400 uppercase tracking-widest">{{ group.group_id }}</span>
              <span class="text-[10px] text-slate-500">{{ group.last_seen }}</span>
            </div>
            <div class="text-xs text-slate-300 flex items-center gap-1">
              <MapPinIcon class="w-3 h-3 text-slate-500" />
              {{ group.last_location }}
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Expansion Modal (Drawer style) -->
    <div v-if="selectedGroup" class="fixed inset-0 z-50 flex items-center justify-end bg-slate-950/80 backdrop-blur-sm transition-all">
      <div class="w-full max-w-2xl h-screen bg-slate-900 border-l border-slate-800 shadow-2xl flex flex-col p-8 space-y-8 overflow-y-auto">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-4">
            <button @click="selectedGroup = null" class="p-2 hover:bg-slate-800 rounded-full transition-colors">
              <ChevronLeftIcon class="w-6 h-6 text-white" />
            </button>
            <h2 class="text-2xl font-bold text-white">식별 ID: {{ selectedGroup.group_id }}</h2>
          </div>
          <button @click="addToWatchlist(selectedGroup)" class="flex items-center gap-2 px-4 py-2 bg-amber-500/10 text-amber-500 rounded-xl border border-amber-500/20 hover:bg-amber-500 hover:text-white transition-all">
            <StarIcon class="w-4 h-4" />
            관심 목록 추가
          </button>
        </div>

        <div class="grid grid-cols-2 gap-4">
          <div v-for="shot in snapshots" :key="shot.id" class="rounded-xl overflow-hidden border border-slate-800 bg-slate-800 group relative">
            <img :src="shot.img" class="w-full h-48 object-cover" />
            <div class="p-3 flex justify-between items-center">
              <span class="text-[10px] text-slate-400 font-mono">{{ shot.ts }}</span>
              <span class="text-[10px] text-slate-400">{{ shot.location }}</span>
            </div>
            <div class="absolute inset-0 bg-blue-600/0 group-hover:bg-blue-600/20 transition-all cursor-pointer flex items-center justify-center opacity-0 group-hover:opacity-100">
              <PlayCircleIcon class="w-10 h-10 text-white" />
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'
import { MapPinIcon, ChevronLeftIcon, StarIcon, PlayCircleIcon } from 'lucide-vue-next'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const groups = ref([])
const selectedGroup = ref(null)
const snapshots = ref([])

const fetchCandidates = async () => {
  try {
    const res = await axios.get('http://localhost:5000/api/v1/candidates', {
      headers: { Authorization: `Bearer ${auth.token}` }
    })
    groups.value = res.data.data.items
  } catch (err) {
    console.error(err)
  }
}

const expandGroup = async (group) => {
  selectedGroup.value = group
  try {
    const res = await axios.get(`http://localhost:5000/api/v1/candidates?group_id=${group.group_id}`, {
      headers: { Authorization: `Bearer ${auth.token}` }
    })
    snapshots.value = res.data.data.items
  } catch (err) {
    console.error(err)
  }
}

const addToWatchlist = (group) => {
  alert(`Added ${group.group_id} to interest list (Epic 5)`)
}

onMounted(fetchCandidates)
</script>
