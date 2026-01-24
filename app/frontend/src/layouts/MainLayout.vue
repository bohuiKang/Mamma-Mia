<template>
  <div class="flex h-screen bg-slate-950 font-sans text-slate-200">
    <!-- Sidebar -->
    <aside class="w-64 border-r border-slate-900 flex flex-col bg-slate-950">
      <!-- Logo -->
      <div class="px-6 py-8 flex items-center gap-4">
        <div class="w-12 h-12 bg-blue-600 rounded-2xl flex items-center justify-center shadow-2xl shadow-blue-600/30 ring-4 ring-blue-600/10">
          <CameraIcon class="w-7 h-7 text-white" />
        </div>
        <div>
          <h1 class="text-xl font-black text-white leading-none tracking-tighter">MIA SEARCH</h1>
          <p class="text-[9px] text-slate-500 uppercase tracking-[0.2em] font-bold mt-1.5 opacity-60">AIoT Surveillance</p>
        </div>
      </div>

      <!-- Navigation -->
      <nav class="flex-1 px-4 py-4 space-y-1.5">
        <router-link 
          v-for="item in navItems" 
          :key="item.path"
          :to="item.path"
          class="flex items-center gap-3.5 px-4 py-3.5 rounded-2xl transition-all group relative overflow-hidden"
          :class="[$route.path === item.path ? 'bg-blue-600 text-white shadow-xl shadow-blue-600/20' : 'text-slate-500 hover:bg-slate-900/50 hover:text-slate-200']"
        >
          <component :is="item.icon" class="w-5 h-5 transition-all duration-300 group-hover:scale-110" />
          <span class="text-sm font-bold tracking-tight">{{ item.name }}</span>
          <!-- Active Indicator -->
          <div v-if="$route.path === item.path" class="absolute right-0 top-1/2 -translate-y-1/2 w-1 h-6 bg-white rounded-l-full"></div>
        </router-link>
      </nav>

      <!-- User Profile -->
      <div class="p-4 border-t border-slate-900/50">
        <div class="flex items-center gap-4 p-3 bg-slate-900/30 rounded-2xl border border-slate-900/50">
          <div class="w-10 h-10 rounded-xl bg-slate-800 border border-slate-700 flex items-center justify-center text-sm font-black text-blue-400 shadow-inner">
            {{ auth.user?.sub?.[0].toUpperCase() || 'U' }}
          </div>
          <div class="flex-1 min-w-0">
            <p class="text-xs font-black text-white truncate tracking-tight">{{ auth.user?.sub || '사용자' }}</p>
            <p class="text-[9px] text-slate-600 font-bold uppercase tracking-widest mt-0.5">{{ auth.isAdmin ? 'Admin' : 'Operator' }}</p>
          </div>
          <button @click="handleLogout" class="p-2 hover:bg-red-500/10 hover:text-red-500 rounded-xl transition-all text-slate-600 group">
            <LogOutIcon class="w-4 h-4 group-hover:rotate-12 transition-transform" />
          </button>
        </div>
      </div>
    </aside>

    <!-- Main Content -->
    <main class="flex-1 flex flex-col min-w-0 overflow-hidden relative">
      <!-- Header -->
      <header class="h-16 border-b border-slate-900 flex items-center justify-end px-8 bg-slate-950/50 backdrop-blur-md z-10">
        <div class="flex items-center gap-6">
          <!-- Live Status -->
          <div class="flex items-center gap-2 text-[10px] font-bold px-3 py-1.5 rounded-full bg-green-500/10 text-green-500 border border-green-500/20">
            <span class="w-1.5 h-1.5 rounded-full bg-green-500 animate-pulse"></span>
            시스템 가동 중
          </div>
          
          <!-- Watchlist Preview (Keep my style) -->
          <div class="flex -space-x-2">
             <div v-for="item in store.watchlist.slice(0, 3)" :key="item.id" class="w-7 h-7 rounded-full border-2 border-slate-950 overflow-hidden bg-slate-800">
                <img :src="item.thumbnail" class="w-full h-full object-cover" />
             </div>
             <div v-if="store.watchlist.length > 3" class="w-7 h-7 rounded-full border-2 border-slate-950 bg-slate-800 flex items-center justify-center text-[8px] font-bold text-slate-400">
                +{{ store.watchlist.length - 3 }}
             </div>
          </div>
        </div>
      </header>

      <!-- View Area -->
      <div class="flex-1 overflow-hidden">
        <router-view v-slot="{ Component }">
          <transition 
            name="fade" 
            mode="out-in"
          >
            <component :is="Component" />
          </transition>
        </router-view>
      </div>

      <!-- Real-time Alerts Layer (Overlay) -->
      <LiveAlerts />
    </main>

    <!-- Global Video Modal -->
    <VideoModal ref="videoModal" />
  </div>
</template>

<script setup>
import { computed, ref, provide, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { useMiaSearchStore } from '../stores/miaSearch'
import { 
  LayoutDashboardIcon, SearchIcon, DatabaseIcon, 
  SettingsIcon, LogOutIcon, CameraIcon 
} from 'lucide-vue-next'
import LiveAlerts from '../components/LiveAlerts.vue'
import VideoModal from '../components/VideoModal.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const store = useMiaSearchStore()
const videoModal = ref(null)

onMounted(() => {
  store.initialize()
})

const navItems = computed(() => {
  const items = [
    { name: '실시간 모니터링', path: '/', icon: LayoutDashboardIcon },
    { name: '탐색 세션', path: '/sessions', icon: SearchIcon },
  ]

  if (auth.isAdmin) {
    items.push({ name: '보안 감사 로그', path: '/audit', icon: DatabaseIcon })
  }

  items.push({ name: '설정', path: '/settings', icon: SettingsIcon })
  return items
})

const currentRouteName = computed(() => {
  // Map internal route names to readable Korean display names if needed
  return route.name || '미아 탐색 시스템'
})

const handleLogout = () => {
  auth.logout()
  router.push('/login')
}

const openVideo = (data) => {
  videoModal.value?.open(data)
}

provide('openVideo', openVideo)
</script>

<style>
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
