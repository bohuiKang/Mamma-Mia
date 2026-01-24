<template>
  <div class="space-y-6">
    <div class="flex items-center justify-between">
      <h3 class="text-xs font-bold text-slate-500 uppercase tracking-widest px-2">최근 검색어</h3>
      <button class="text-[10px] text-blue-400 hover:underline">전체 삭제</button>
    </div>

    <div class="space-y-3">
      <div 
        v-for="item in history" 
        :key="item.id"
        class="bg-slate-800/40 border border-slate-700/30 rounded-xl p-3 cursor-pointer hover:border-blue-500/50 transition-all group"
        @click="rollback(item)"
      >
        <div class="flex items-start justify-between mb-2">
          <div class="w-8 h-8 rounded-lg bg-slate-900 flex items-center justify-center">
            <SearchIcon v-if="item.type === 'text'" class="w-4 h-4 text-slate-500" />
            <ImageIcon v-else class="w-4 h-4 text-slate-500" />
          </div>
          <span class="text-[8px] text-slate-600 font-mono">{{ item.ts }}</span>
        </div>
        <p class="text-xs text-slate-300 line-clamp-2 italic group-hover:text-white transition-colors">
          "{{ item.query }}"
        </p>
        <div class="mt-2 flex items-center gap-2">
           <span class="text-[8px] bg-slate-700 text-slate-400 px-1.5 py-0.5 rounded uppercase">{{ item.resultCount }}건 발견</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { SearchIcon, ImageIcon } from 'lucide-vue-next'

const history = ref([
  { id: 1, type: 'text', query: '게이트 3 부근 노란 모자 아이', ts: '10:05:12', resultCount: 12 },
  { id: 2, type: 'text', query: '빨간색 재킷을 입은 노인', ts: '09:45:00', resultCount: 2 },
  { id: 3, type: 'image', query: '이미지 검색: P-1024', ts: '09:30:15', resultCount: 5 },
])

const rollback = (item) => {
  alert(`해당 검색 시점으로 복원합니다: ${item.query}`)
}
</script>
