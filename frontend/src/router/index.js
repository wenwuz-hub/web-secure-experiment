import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'

import LoginView from '../views/LoginView.vue'
import MainLayout from '../views/MainLayout.vue'
import DocumentsView from '../views/DocumentsView.vue'
import SecurityLabView from '../views/SecurityLabView.vue'
import ProfileView from '../views/ProfileView.vue'
import UsersView from '../views/UsersView.vue'
import LogsView from '../views/LogsView.vue'

const routes = [
  { path: '/login', name: 'login', component: LoginView, meta: { public: true } },
  {
    path: '/',
    component: MainLayout,
    redirect: '/documents',
    children: [
      { path: 'documents', name: 'documents', component: DocumentsView },
      { path: 'security-lab', name: 'security-lab', component: SecurityLabView },
      { path: 'profile', name: 'profile', component: ProfileView },
      { path: 'users', name: 'users', component: UsersView },
      { path: 'logs', name: 'logs', component: LogsView },
    ],
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (!auth.initialized) {
    await auth.fetchMe()
  }
  if (!to.meta.public && !auth.isLoggedIn) {
    return '/login'
  }
  if (to.path === '/login' && auth.isLoggedIn) {
    return '/documents'
  }
})

export default router
