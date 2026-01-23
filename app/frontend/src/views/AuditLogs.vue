<template>
  <div class="h-full flex flex-col p-8 space-y-8 overflow-y-auto bg-slate-950">
    <!-- Header Controls -->
    <div class="flex items-center justify-between shrink-0">
      <div>
        <h1 class="text-3xl font-bold text-white tracking-tight">보안 감사 로그</h1>
        <p class="text-slate-400 mt-1 font-medium italic opacity-60">시스템 활동 및 사용자 행동 실시간 추적</p>
      </div>
      <button class="px-6 py-2.5 bg-slate-800 border border-slate-700 text-slate-300 rounded-2xl hover:bg-slate-700 transition-all flex items-center gap-2 font-bold shadow-xl">
        <DownloadIcon class="w-4 h-4" />
        로그 내보내기
      </button>
    </div>

    <!-- Stats Cards -->
    <div class="grid grid-cols-4 gap-6">
      <div v-for="stat in stats" :key="stat.label" class="bg-slate-900/50 border border-slate-800 p-6 rounded-3xl flex items-center gap-4">
        <div :class="['p-3 rounded-2xl', stat.bg]">
          <component :is="stat.icon" :class="['w-6 h-6', stat.color]" />
        </div>
        <div>
          <p class="text-2xl font-bold text-white">{{ stat.value }}</p>
          <p class="text-xs text-slate-500 font-medium">{{ stat.label }}</p>
        </div>
      </div>
    </div>

    <!-- Filters -->
    <div class="bg-slate-900/50 border border-slate-800 p-4 rounded-3xl flex items-center gap-4">
      <div class="relative flex-1">
        <SearchIcon class="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
        <input 
          v-model="searchQuery"
          type="text" 
          placeholder="사용자, 행동, 리소스로 검색..." 
          class="w-full bg-slate-950 border border-slate-800 rounded-xl pl-10 pr-4 py-2.5 text-sm text-slate-300 focus:border-blue-500 outline-none transition-all"
        />
      </div>
      <select v-model="actionFilter" class="bg-slate-950 border border-slate-800 rounded-xl px-4 py-2.5 text-sm text-slate-300 outline-none">
        <option value="all">모든 행동</option>
        <option value="create">생성</option>
        <option value="update">수정</option>
        <option value="delete">삭제</option>
        <option value="login">로그인</option>
      </select>
      <button class="px-4 py-2.5 bg-slate-800 border border-slate-700 text-slate-300 rounded-xl text-sm flex items-center gap-2 hover:bg-slate-700 transition-all">
        <CalendarIcon class="w-4 h-4" />
        날짜 범위
      </button>
    </div>

    <!-- Table -->
    <div class="bg-slate-900/50 border border-slate-800 rounded-3xl overflow-hidden flex-1 flex flex-col">
      <div class="overflow-x-auto flex-1">
        <table class="w-full text-left">
          <thead>
            <tr class="border-b border-slate-800 bg-slate-900/50">
              <th class="p-4 text-[10px] font-bold text-slate-500 uppercase tracking-widest">시간</th>
              <th class="p-4 text-[10px] font-bold text-slate-500 uppercase tracking-widest">사용자</th>
              <th class="p-4 text-[10px] font-bold text-slate-500 uppercase tracking-widest">행동</th>
              <th class="p-4 text-[10px] font-bold text-slate-500 uppercase tracking-widest">리소스</th>
              <th class="p-4 text-[10px] font-bold text-slate-500 uppercase tracking-widest">상태</th>
              <th class="p-4 text-[10px] font-bold text-slate-500 uppercase tracking-widest">상세</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-900">
            <tr v-for="log in filteredLogs" :key="log.id" class="hover:bg-slate-900/30 transition-colors group">
              <td class="p-4">
                <div class="flex items-center gap-2 text-xs font-mono text-slate-500">
                  <ClockIcon class="w-3 h-3" />
                  {{ log.timestamp }}
                </div>
              </td>
              <td class="p-4">
                <div class="flex items-center gap-3">
                  <div class="w-8 h-8 rounded-full bg-blue-600/10 flex items-center justify-center text-blue-400 text-[10px] font-bold">
                    {{ log.user[0] }}
                  </div>
                  <div>
                    <p class="text-sm font-bold text-white">{{ log.user }}</p>
                    <p class="text-[10px] text-slate-500">{{ log.role }}</p>
                  </div>
                </div>
              </td>
              <td class="p-4">
                <div class="flex items-center gap-2">
                  <div class="p-1.5 rounded-lg bg-slate-800 text-slate-400">
                     <FileTextIcon class="w-3.5 h-3.5" />
                  </div>
                  <span class="text-sm text-slate-300 font-medium">{{ log.action }}</span>
                </div>
              </td>
              <td class="p-4">
                <p class="text-sm text-slate-300">{{ log.resource }}</p>
                <p class="text-[10px] text-slate-600 font-mono">{{ log.resourceId }}</p>
              </td>
              <td class="p-4">
                <span :class="['px-2.5 py-1 rounded-full text-[10px] font-bold border', 
                               log.status === 'success' ? 'bg-green-500/10 text-green-500 border-green-500/20' : 
                               log.status === 'error' ? 'bg-red-500/10 text-red-500 border-red-500/20' : 
                               'bg-amber-500/10 text-amber-500 border-amber-500/20']">
                  {{ log.status === 'success' ? '성공' : log.status === 'error' ? '오류' : '주의' }}
                </span>
              </td>
              <td class="p-4">
                <p class="text-xs text-slate-500 truncate max-w-[200px]">{{ log.details || '-' }}</p>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      
      <!-- Pagination -->
      <div class="p-4 border-t border-slate-800 bg-slate-900/50 flex items-center justify-between">
        <p class="text-xs text-slate-500">총 {{ filteredLogs.length }}개의 로그 발견</p>
        <div class="flex gap-2">
          <button class="p-2 bg-slate-800 text-slate-500 rounded-lg hover:text-white transition-colors">
            <ChevronLeftIcon class="w-4 h-4" />
          </button>
          <button class="p-2 bg-slate-800 text-slate-500 rounded-lg hover:text-white transition-colors">
            <ChevronRightIcon class="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { 
  DownloadIcon, FileTextIcon, CheckCircleIcon, 
  AlertTriangleIcon, ShieldIcon, SearchIcon, 
  CalendarIcon, ClockIcon, ChevronLeftIcon, ChevronRightIcon 
} from 'lucide-vue-next'
import api from '../services/api'

const logs = ref([])
const searchQuery = ref('')
const actionFilter = ref('all')

const stats = [
  { label: '오늘 총 로그', value: '1,247', icon: FileTextIcon, bg: 'bg-blue-600/10', color: 'text-blue-500' },
  { label: '정상 처리', value: '1,198', icon: CheckCircleIcon, bg: 'bg-green-600/10', color: 'text-green-500' },
  { label: '주의 필요', value: '42', icon: AlertTriangleIcon, bg: 'bg-amber-600/10', color: 'text-amber-500' },
  { label: '보안 경고', value: '7', icon: ShieldIcon, bg: 'bg-red-600/10', color: 'text-red-500' },
]

const filteredLogs = computed(() => {
  return logs.value.filter(log => {
    const s = searchQuery.value.toLowerCase()
    const matchesSearch = log.user.toLowerCase().includes(s) || 
                          log.action.toLowerCase().includes(s) || 
                          log.resource.toLowerCase().includes(s)
    const matchesAction = actionFilter.value === 'all' || log.action_type === actionFilter.value
    return matchesSearch && matchesAction
  })
})

onMounted(async () => {
  try {
    const res = await api.get('/admin/audit-logs')
    logs.value = res.data
  } catch (e) {
    console.error('Failed to fetch logs', e)
    // Fallback mock data
    logs.value = [
      { id: 1, timestamp: '2026-01-21 14:32:15', user: '김형사', role: '수사관', action: '탐색 세션 생성', action_type: 'create', resource: '탐색 세션', resourceId: 'SS-2025-0121', status: 'success', details: '미아 찾기 세션 생성' },
      { id: 2, timestamp: '2026-01-21 14:28:42', user: '박관리자', role: '시스템 관리자', action: 'CCTV 설정 변경', action_type: 'update', resource: 'CCTV 설정', resourceId: 'CAM-003', status: 'success', details: '해상도 변경' },
    ]
  }
})
</script>
