import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import Login from '../views/Login.vue'
import Monitoring from '../views/Monitoring.vue'
import SearchSession from '../views/SearchSession.vue'
import AuditLogs from '../views/AuditLogs.vue'
import Settings from '../views/Settings.vue'

const routes = [
    {
        path: '/login',
        name: 'Login',
        component: Login,
        meta: { public: true }
    },
    {
        path: '/',
        component: () => import('../layouts/MainLayout.vue'),
        children: [
            { path: '', name: '실시간 모니터링', component: Monitoring },
            { path: 'sessions', name: '탐색 세션', component: SearchSession },
            { path: 'audit', name: '보안 감사 로그', component: AuditLogs, meta: { requiresAdmin: true } },
            { path: 'settings', name: '설정', component: Settings },
        ]
    }
]

const router = createRouter({
    history: createWebHistory(),
    routes
})

router.beforeEach((to, from, next) => {
    const auth = useAuthStore()

    if (!to.meta.public && !auth.isAuthenticated) {
        next({ name: 'Login' })
    } else if (to.meta.requiresAdmin && !auth.isAdmin) {
        next({ name: '실시간 모니터링' })
    } else {
        next()
    }
})

export default router
