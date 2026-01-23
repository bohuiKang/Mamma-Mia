<template>
  <div class="fixed top-20 right-8 z-[100] w-80 space-y-4">
    <TransitionGroup 
      enter-active-class="transform ease-out duration-300 transition"
      enter-from-class="translate-y-2 opacity-0 sm:translate-y-0 sm:translate-x-2"
      enter-to-class="translate-y-0 opacity-100 sm:translate-x-0"
      leave-active-class="transition ease-in duration-100"
      leave-from-class="opacity-100"
      leave-to-class="opacity-0"
    >
      <div 
        v-for="alert in alerts" 
        :key="alert.id"
        class="bg-slate-800/90 backdrop-blur-xl border border-blue-500/30 rounded-2xl p-4 shadow-2xl flex gap-4 cursor-pointer hover:bg-slate-800 transition-colors"
        @click="viewAlert(alert)"
      >
        <div class="w-12 h-16 rounded-lg bg-slate-700 overflow-hidden flex-shrink-0 animate-pulse">
          <img v-if="alert.img" :src="alert.img" class="w-full h-full object-cover" />
        </div>
        <div class="flex-1 min-w-0">
          <div class="flex items-center justify-between mb-1">
            <span class="text-[10px] font-bold text-blue-400 uppercase tracking-widest">신규 탐지</span>
            <span class="text-[10px] text-slate-500">{{ alert.ts }}</span>
          </div>
          <p class="text-sm font-bold text-white truncate">{{ alert.title }}</p>
          <p class="text-xs text-slate-400 flex items-center gap-1 mt-1">
            <MapPinIcon class="w-3 h-3" />
            {{ alert.location }}
          </p>
        </div>
        <button @click.stop="removeAlert(alert.id)" class="text-slate-600 hover:text-white transition-colors self-start">
          <XIcon class="w-4 h-4" />
        </button>
      </div>
    </TransitionGroup>
  </div>
</template>

<script setup>
import { ref, onUnmounted, watch } from 'vue' // Add 'watch'
import { MapPinIcon, XIcon } from 'lucide-vue-next'
import { useAuthStore } from '../stores/auth'
import { useMiaSearchStore } from '../stores/miaSearch' // Import new store

const auth = useAuthStore()
const miaSearchStore = useMiaSearchStore() // Use new store
const alerts = ref([])
let ws = null

const connectWS = () => {
  if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
    return // Already connected or connecting
  }

  ws = new WebSocket('ws://localhost:8000/ws/alerts')

  ws.onopen = () => {
    console.log('WebSocket connected. Sending auth token.')
    ws.send(JSON.stringify({ auth: `Bearer ${auth.token}` }))
  }

  ws.onmessage = (event) => {
    const data = JSON.parse(event.data)
    if (data.type === 'DETECTION') {
      addAlert(data.payload)
    }
  }

  ws.onclose = () => {
    console.log('WebSocket disconnected. Attempting reconnect in 3s if Mia Search is active.')
    // Only attempt reconnect if mia search is still active
    if (miaSearchStore.isMiaSearchActive) {
      setTimeout(connectWS, 3000)
    }
  }

  ws.onerror = (error) => {
    console.error('WebSocket error:', error)
    if (ws) ws.close() // Close to trigger onclose and potential reconnect
  }
}

const disconnectWS = () => {
  if (ws) {
    ws.close()
    ws = null
    console.log('WebSocket explicitly disconnected.')
  }
}

// Watch for changes in miaSearchStore.isMiaSearchActive
watch(() => miaSearchStore.isMiaSearchActive, (isActive) => {
  if (isActive) {
    connectWS()
  } else {
    disconnectWS()
  }
}, { immediate: true }) // immediate: true runs the watch on initial setup if miaSearchStore.isMiaSearchActive is already true

const addAlert = (payload) => {
  const id = Date.now()
  alerts.value.unshift({
    id,
    title: payload.name || 'Unknown Target',
    location: payload.location || 'Unknown Sector',
    ts: new Date().toLocaleTimeString(),
    img: payload.img || `https://picsum.photos/seed/${id}/100/150`
  })

  // Auto remove after 10 seconds
  setTimeout(() => removeAlert(id), 10000)
}

const removeAlert = (id) => {
  alerts.value = alerts.value.filter(a => a.id !== id)
}

const viewAlert = (alert) => {
  // Logic to jump to video player
  console.log('Viewing alert', alert)
}

onUnmounted(() => {
  disconnectWS()
})
</script>
