import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '../services/api'

export const useMiaSearchStore = defineStore('miaSearch', () => {
  // --- CCTV & Monitoring ---
  const cameras = ref([
    { id: 'cam-001', name: '서울역 1번 출구', location: '서울역', status: 'online', fps: 30, url: 'https://images.unsplash.com/photo-1557591954-1b1574044957?w=800' },
    { id: 'cam-002', name: '서울역 2번 출구', location: '서울역', status: 'online', fps: 28, url: 'https://images.unsplash.com/photo-1557591954-20a2e796011c?w=800' },
    { id: 'cam-003', name: '명동 중앙로', location: '명동', status: 'online', fps: 30, url: 'https://images.unsplash.com/photo-1557591954-b4618e4789f2?w=800' },
    { id: 'cam-004', name: '광화문 광장', location: '광화문', status: 'online', fps: 25, url: 'https://images.unsplash.com/photo-1557591954-469b66ba3a68?w=800' },
  ])
  const dashboardCameras = ref(['cam-001', 'cam-002', 'cam-003', 'cam-004'])
  const isMiaSearchActive = ref(true) // Added for WS connection control

  // --- Search Parameters ---
  const searchQuery = ref('')
  const startTime = ref('2026-01-21 10:00:00')
  const endTime = ref('2026-01-21 15:00:00')
  const isLiveMode = ref(false)
  const selectedCameraIds = ref([])
  const isSearching = ref(false)

  // --- Candidates ---
  const candidates = ref([
    { id: 'c1', thumbnail: 'https://picsum.photos/seed/a1/300/400', timestamp: '2026-01-21 14:32:15', similarity: 0.92, cameraId: 'cam-001', cameraName: '서울역 1번 출구' },
    { id: 'c2', thumbnail: 'https://picsum.photos/seed/a2/300/400', timestamp: '2026-01-21 14:28:42', similarity: 0.87, cameraId: 'cam-003', cameraName: '명동 중앙로' },
    { id: 'c3', thumbnail: 'https://picsum.photos/seed/a3/300/400', timestamp: '2026-01-21 14:15:08', similarity: 0.78, cameraId: 'cam-004', cameraName: '광화문 광장' },
  ])
  const realtimeCandidates = ref([
    { id: 'r1', thumbnail: 'https://picsum.photos/seed/r1/300/400', timestamp: '2026-01-21 15:01:45', similarity: 0.85, cameraId: 'cam-001', cameraName: '서울역 1번 출구', isRealtime: true },
  ])
  const selectedCandidate = ref(null)

  // --- Sessions ---
  const sessions = ref([
    { id: 'session-001', query: '빨간 점퍼를 입은 5세 남아', startTime: '2026-01-21 10:00:00', status: 'completed', createdAt: '2026-01-21 10:05:32' },
    { id: 'session-002', query: '분홍색 원피스를 입은 여아', startTime: '2026-01-20 14:00:00', status: 'running', createdAt: '2026-01-20 14:10:15' },
  ])

  // --- Watchlist ---
  const watchlist = ref([])

  // --- Actions ---
  const initialize = async () => {
    try {
      const [camRes, sessRes] = await Promise.all([
        api.get('/api/v1/cameras'),
        api.get('/api/v1/sessions')
      ])
      cameras.value = camRes.data.data
      sessions.value = sessRes.data.data
    } catch (e) {
      console.error('Failed to initialize Mia Search data', e)
    }
  }

  const startSearch = async () => {
    isSearching.value = true
    try {
      // In real scenario, proxy to FastAPI
      await api.post('/api/v1/search', { prompt: searchQuery.value })
      // Simulate results
      await new Promise(resolve => setTimeout(resolve, 2000))
    } catch (e) {
      console.error('Search failed', e)
    } finally {
      isSearching.value = false
    }
  }

  const addToWatchlist = (candidate) => {
    if (!watchlist.value.find(c => c.id === candidate.id)) {
      watchlist.value.push({
        ...candidate,
        addedAt: new Date().toLocaleString()
      })
    }
  }

  const removeFromWatchlist = (id) => {
    watchlist.value = watchlist.value.filter(c => c.id !== id)
  }

  return {
    cameras, dashboardCameras, isMiaSearchActive,
    searchQuery, startTime, endTime, isLiveMode, selectedCameraIds, isSearching,
    candidates, realtimeCandidates, selectedCandidate,
    sessions,
    watchlist,
    initialize, startSearch, addToWatchlist, removeFromWatchlist
  }
})
