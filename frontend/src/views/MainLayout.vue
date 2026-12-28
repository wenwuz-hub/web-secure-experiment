<template>
  <el-container class="layout-root">
    <el-aside width="220px" class="sidebar">
      <div class="logo-box">
        <el-icon :size="24" color="#60a5fa"><Document /></el-icon>
        <span>云笺文档平台</span>
      </div>
      <el-menu
        :default-active="$route.path"
        router
        background-color="#0f172a"
        text-color="#cbd5e1"
        active-text-color="#ffffff"
        class="side-menu"
      >
        <el-menu-item index="/documents">
          <el-icon><FolderOpened /></el-icon>
          <span>文档工作台</span>
        </el-menu-item>
        <el-menu-item index="/security-lab">
          <el-icon><Lock /></el-icon>
          <span>安全攻防实验</span>
        </el-menu-item>
        <el-menu-item index="/profile">
          <el-icon><User /></el-icon>
          <span>个人中心与会话</span>
        </el-menu-item>
        <el-menu-item index="/users">
          <el-icon><UserFilled /></el-icon>
          <span>用户管理</span>
        </el-menu-item>
        <el-menu-item index="/logs">
          <el-icon><Tickets /></el-icon>
          <span>操作审计日志</span>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <el-container>
      <el-header class="topbar">
        <div class="topbar-left">
          <el-tag :type="isHttps ? 'success' : 'warning'" size="small">
            {{ isHttps ? 'HTTPS 加密连接' : 'HTTP 明文连接' }}
          </el-tag>
          <el-link type="primary" :href="switchProtoUrl" :underline="false" style="font-size: 13px">
            切换到 {{ isHttps ? 'HTTP (8000)' : 'HTTPS (8443)' }}
          </el-link>
          <el-link type="info" href="/docs" target="_blank" :underline="false" style="font-size: 13px">
            OpenAPI 接口文档
          </el-link>
        </div>

        <div class="topbar-right">
          <span class="user-badge">
            {{ auth.user?.nickname || auth.user?.username }}
            <el-tag size="small" :type="auth.isAdmin ? 'danger' : 'info'" style="margin-left: 6px">
              {{ auth.isAdmin ? '管理员' : '普通用户' }}
            </el-tag>
          </span>
          <el-button size="small" plain @click="handleLogout">退出登录</el-button>
        </div>
      </el-header>

      <el-main class="main-content">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '../stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const isHttps = computed(() => window.location.protocol === 'https:')
const switchProtoUrl = computed(() => {
  const host = window.location.hostname
  return isHttps.value
    ? `http://${host}:8000${route.fullPath}`
    : `https://${host}:8443${route.fullPath}`
})

async function handleLogout() {
  await auth.logout()
  ElMessage.success('已安全退出')
  router.push('/login')
}
</script>

<style scoped>
.layout-root {
  min-height: 100vh;
}

.sidebar {
  background: #0f172a;
  color: #fff;
  display: flex;
  flex-direction: column;
}

.logo-box {
  height: 60px;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 20px;
  font-size: 17px;
  font-weight: 700;
  border-bottom: 1px solid #1e293b;
}

.side-menu {
  border-right: none;
  flex: 1;
}

.topbar {
  background: #ffffff;
  border-bottom: 1px solid #e2e8f0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
}

.topbar-left,
.topbar-right {
  display: flex;
  align-items: center;
  gap: 14px;
}

.user-badge {
  font-size: 14px;
  font-weight: 500;
}

.main-content {
  padding: 20px 24px;
}
</style>
