<template>
  <div class="min-h-screen flex items-center justify-center bg-[#0f172a] p-4">
    <!-- Animated background ornaments -->
    <div class="absolute inset-0 overflow-hidden pointer-events-none">
      <div class="absolute -top-24 -left-24 w-96 h-96 bg-blue-600/20 rounded-full blur-3xl animate-pulse"></div>
      <div class="absolute -bottom-24 -right-24 w-96 h-96 bg-indigo-600/20 rounded-full blur-3xl animate-pulse" style="animation-delay: 2s"></div>
    </div>

    <div class="w-full max-w-md z-10">
      <div class="bg-slate-800/50 backdrop-blur-xl border border-white/10 rounded-2xl p-8 shadow-2xl">
        <div class="text-center mb-8">
          <div class="inline-flex items-center justify-center w-16 h-16 bg-blue-600 rounded-xl mb-4 shadow-lg shadow-blue-500/30">
            <ShieldCheckIcon class="w-8 h-8 text-white" />
          </div>
          <h1 class="text-3xl font-bold text-white tracking-tight">미아 탐색 시스템</h1>
          <p class="text-slate-400 mt-2">AIoT 지능형 미아 탐색 관제 시스템</p>
        </div>

        <form @submit.prevent="handleLogin" class="space-y-6">
          <div>
            <label class="block text-sm font-medium text-slate-300 mb-1.5 ml-1">사용자 이름</label>
            <input 
              v-model="username"
              type="text" 
              required
              class="w-full bg-slate-900/50 border border-slate-700 rounded-lg px-4 py-3 text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-blue-500/50 focus:border-blue-500 transition-all"
              placeholder="사용자 이름을 입력하세요"
            />
          </div>

          <div>
            <label class="block text-sm font-medium text-slate-300 mb-1.5 ml-1">비밀번호</label>
            <input 
              v-model="password"
              type="password" 
              required
              class="w-full bg-slate-900/50 border border-slate-700 rounded-lg px-4 py-3 text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-blue-500/50 focus:border-blue-500 transition-all"
              placeholder="••••••••"
            />
          </div>

          <div v-if="error" class="bg-red-500/10 border border-red-500/20 text-red-400 px-4 py-2 rounded-lg text-sm">
            {{ error }}
          </div>

          <button 
            type="submit"
            :disabled="loading"
            class="w-full bg-blue-600 hover:bg-blue-700 disabled:bg-blue-600/50 text-white font-semibold py-3 rounded-lg shadow-lg shadow-blue-600/20 transition-all flex items-center justify-center gap-2"
          >
            <span v-if="loading" class="animate-spin h-5 w-5 border-2 border-white/30 border-t-white rounded-full"></span>
            {{ loading ? '인증 중...' : '로그인' }}
          </button>
        </form>

        <div class="mt-8 pt-6 border-t border-slate-700/50 text-center">
          <p class="text-slate-500 text-xs">
            PoC 계정: admin/admin123 (관리자) 또는 viewer/viewer123 (관제사)
          </p>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { ShieldCheckIcon } from 'lucide-vue-next'

const router = useRouter()
const auth = useAuthStore()

const username = ref('admin')
const password = ref('admin123')
const loading = ref(false)
const error = ref('')

const handleLogin = async () => {
  loading.value = true
  error.value = ''
  try {
    await auth.login(username.value, password.value)
    router.push('/')
  } catch (err) {
    error.value = '사용자 이름 또는 비밀번호가 잘못되었습니다.'
  } finally {
    loading.value = false
  }
}
</script>
