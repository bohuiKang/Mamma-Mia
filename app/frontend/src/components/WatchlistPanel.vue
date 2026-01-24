<template>
  <div class="bg-amber-500/5 border border-amber-500/20 rounded-2xl p-6 space-y-6">
    <div class="flex items-center justify-between">
      <div class="flex items-center gap-2">
        <StarIcon class="w-5 h-5 text-amber-500 fill-current" />
        <h3 class="text-lg font-bold text-white">관심 목록</h3>
      </div>
      <span class="text-xs text-amber-500 font-bold bg-amber-500/10 px-2 py-0.5 rounded">{{ items.length }}개 선택됨</span>
    </div>

    <div v-if="items.length === 0" class="py-10 text-center space-y-2">
      <div class="inline-flex p-3 bg-slate-800 rounded-full text-slate-600">
         <PlusIcon class="w-6 h-6" />
      </div>
      <p class="text-xs text-slate-500">의심 후보를 추가하여 병합 검색을 수행하세요.</p>
    </div>

    <div v-else class="space-y-4">
      <div class="grid grid-cols-2 gap-3">
        <div v-for="item in items" :key="item.id" class="relative group">
          <img :src="item.img" class="w-full h-24 object-cover rounded-xl border border-slate-700" />
          <button @click="removeItem(item.id)" class="absolute -top-1 -right-1 bg-red-500 text-white rounded-full p-1 opacity-0 group-hover:opacity-100 transition-opacity">
            <XIcon class="w-3 h-3" />
          </button>
        </div>
      </div>

      <button 
        @click="mergeSearch"
        class="w-full py-3 bg-amber-500 hover:bg-amber-600 text-slate-900 font-bold rounded-xl shadow-lg shadow-amber-500/20 transition-all flex items-center justify-center gap-2"
      >
        <GitMergeIcon class="w-5 h-5" />
        병합 및 재검색
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { StarIcon, XIcon, PlusIcon, GitMergeIcon } from 'lucide-vue-next'

const items = ref([
  { id: 'P-1024', img: 'https://picsum.photos/seed/p1024/200/200' },
  { id: 'P-1025', img: 'https://picsum.photos/seed/p1025/200/200' },
])

const removeItem = (id) => {
  items.value = items.value.filter(i => i.id !== id)
}

const mergeSearch = () => {
  alert('다음 사진들의 특징을 결합하여 재검색을 요청합니다: ' + items.value.map(i => i.id).join(', '))
}
</script>
