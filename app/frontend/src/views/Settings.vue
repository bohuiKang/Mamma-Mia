<template>
  <div class="h-full flex flex-col p-8 space-y-8 overflow-y-auto bg-slate-950">
    <!-- Header Controls -->
    <div class="flex items-center justify-between shrink-0 font-bold">
      <div>
        <h1 class="text-3xl font-bold text-white tracking-tight">설정</h1>
        <p class="text-slate-400 mt-1 font-medium italic opacity-60">시스템 환경 및 개인 최적화 관리</p>
      </div>
      <div class="flex items-center gap-3">
        <button class="px-5 py-2.5 bg-slate-800 border border-slate-700 text-slate-300 rounded-2xl hover:bg-slate-700 transition-all flex items-center gap-2 shadow-xl">
          <RefreshCwIcon class="w-4 h-4" />
          초기화
        </button>
        <button class="px-7 py-2.5 bg-blue-600 text-white rounded-2xl font-bold hover:bg-blue-700 shadow-xl shadow-blue-600/20 transition-all flex items-center gap-2">
          <SaveIcon class="w-4 h-4" />
          변경사항 저장
        </button>
      </div>
    </div>

    <!-- Tabs Container -->
    <div class="flex-1 flex gap-8">
      <!-- Sidebar Nav -->
      <aside class="w-48 flex flex-col gap-1">
        <button 
          v-for="tab in tabs" 
          :key="tab.id"
          @click="activeTab = tab.id"
          :class="['flex items-center gap-3 px-4 py-3 rounded-xl transition-all text-sm font-medium', 
                   activeTab === tab.id ? 'bg-blue-600 text-white shadow-lg shadow-blue-600/20' : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-200']"
        >
          <component :is="tab.icon" class="w-4 h-4" />
          {{ tab.label }}
        </button>
      </aside>

      <!-- Content Area -->
      <main class="flex-1 max-w-4xl">
        <!-- Profile Tab -->
        <div v-if="activeTab === 'profile'" class="space-y-6">
          <div class="grid grid-cols-2 gap-6">
            <div class="bg-slate-900/50 border border-slate-800 rounded-3xl p-6 space-y-6">
              <h3 class="text-lg font-bold text-white">기본 정보</h3>
              <div class="flex items-center gap-4">
                <div class="w-20 h-20 rounded-full bg-blue-600/20 flex items-center justify-center border-4 border-slate-900 shadow-xl">
                  <UserIcon class="w-10 h-10 text-blue-400" />
                </div>
                <button class="text-xs font-bold text-blue-400 hover:underline">프로필 사진 변경</button>
              </div>
              <div class="space-y-4">
                <div class="grid grid-cols-2 gap-4">
                  <div class="space-y-2">
                    <label class="text-[10px] font-bold text-slate-500 uppercase">이름</label>
                    <input type="text" value="김형사" class="w-full bg-slate-900 border border-slate-800 rounded-xl px-4 py-2.5 text-slate-300 focus:border-blue-500 outline-none" />
                  </div>
                  <div class="space-y-2">
                     <label class="text-[10px] font-bold text-slate-500 uppercase">직원 번호</label>
                     <input type="text" value="PD-2024-0542" disabled class="w-full bg-slate-800 border border-slate-800 rounded-xl px-4 py-2.5 text-slate-500 outline-none" />
                  </div>
                </div>
                <div class="space-y-2">
                   <label class="text-[10px] font-bold text-slate-500 uppercase">이메일</label>
                   <input type="email" value="kim.detective@police.go.kr" class="w-full bg-slate-900 border border-slate-800 rounded-xl px-4 py-2.5 text-slate-300 focus:border-blue-500 outline-none" />
                </div>
              </div>
            </div>

            <div class="bg-slate-900/50 border border-slate-800 rounded-3xl p-6 space-y-6">
               <h3 class="text-lg font-bold text-white">계정 상태</h3>
               <div class="space-y-4 p-4 rounded-2xl bg-slate-950/50 border border-slate-800">
                  <div class="flex justify-between items-center text-sm">
                    <span class="text-slate-500">역할</span>
                    <span class="text-white font-bold">수사관 (Admin)</span>
                  </div>
                  <div class="flex justify-between items-center text-sm">
                    <span class="text-slate-500">접근 레벨</span>
                    <span class="text-blue-400 font-bold">Level 3</span>
                  </div>
                  <div class="flex justify-between items-center text-sm">
                     <span class="text-slate-500">가입일</span>
                     <span class="text-slate-300">2024.03.15</span>
                  </div>
               </div>
            </div>
          </div>
        </div>

        <!-- CCTV Tab (Sample) -->
        <div v-if="activeTab === 'cctv'" class="space-y-6">
           <div class="bg-slate-900/50 border border-slate-800 rounded-3xl p-6 space-y-6">
              <h3 class="text-lg font-bold text-white">영상 품질 설정</h3>
              <div class="grid grid-cols-2 gap-8">
                 <div class="space-y-4">
                    <div class="space-y-2">
                       <label class="text-[10px] font-bold text-slate-500 uppercase">기본 스트리밍 해상도</label>
                       <select class="w-full bg-slate-900 border border-slate-800 rounded-xl px-4 py-2.5 text-slate-300 focus:border-blue-500 outline-none">
                          <option>720p (HD)</option>
                          <option selected>1080p (Full HD)</option>
                          <option>1440p (2K)</option>
                       </select>
                    </div>
                 </div>
                 <div class="space-y-4">
                    <div class="flex items-center justify-between p-4 bg-slate-950/50 rounded-2xl border border-slate-800">
                       <div>
                          <p class="text-sm font-bold text-white">자동 녹화</p>
                          <p class="text-[10px] text-slate-500">움직임 감지 시 자동 녹화 활성화</p>
                       </div>
                       <input type="checkbox" checked class="w-5 h-5 accent-blue-600" />
                    </div>
                 </div>
              </div>
           </div>
        </div>

        <div v-if="['notifications', 'ai', 'security', 'appearance'].includes(activeTab)" class="flex flex-col items-center justify-center h-64 text-slate-700 bg-slate-900/20 rounded-3xl border border-dashed border-slate-800">
           <p class="text-xs uppercase tracking-widest font-bold opacity-30">해당 설정 페이지는 PoC 범위에서 준비 중입니다.</p>
        </div>
      </main>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { 
  UserIcon, BellIcon, CameraIcon, DatabaseIcon, 
  ShieldIcon, PaletteIcon, RefreshCwIcon, SaveIcon 
} from 'lucide-vue-next'

const activeTab = ref('profile')

const tabs = [
  { id: 'profile', label: '프로필', icon: UserIcon },
  { id: 'notifications', label: '알림', icon: BellIcon },
  { id: 'cctv', label: 'CCTV', icon: CameraIcon },
  { id: 'ai', label: 'AI 분석', icon: DatabaseIcon },
  { id: 'security', label: '보안', icon: ShieldIcon },
  { id: 'appearance', label: '외관', icon: PaletteIcon },
]
</script>
