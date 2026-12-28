<template>
  <div class="login-wrap">
    <div class="login-card">
      <div class="brand-row">
        <el-icon :size="32" color="#2563eb"><Document /></el-icon>
        <div>
          <h1>云笺文档在线管理系统</h1>
          <p class="subtitle">Web 应用与安全实验平台 · 支持 HTTP / HTTPS 双协议</p>
        </div>
      </div>

      <div class="proto-bar">
        <el-tag :type="isHttps ? 'success' : 'warning'" effect="light">
          当前访问协议：{{ isHttps ? 'HTTPS (加密传输)' : 'HTTP (明文传输)' }}
        </el-tag>
        <el-link type="primary" :href="switchProtoUrl" :underline="false">
          切换至 {{ isHttps ? 'HTTP' : 'HTTPS' }} 访问
        </el-link>
      </div>

      <el-tabs v-model="activeTab" stretch>
        <el-tab-pane label="账号登录" name="login">
          <el-form :model="loginForm" label-position="top" @submit.prevent="handleLogin">
            <el-form-item label="用户名">
              <el-input v-model="loginForm.username" placeholder="请输入用户名（默认 admin）" prefix-icon="User" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input
                v-model="loginForm.password"
                type="password"
                show-password
                placeholder="请输入密码（默认 Admin123456）"
                prefix-icon="Lock"
              />
            </el-form-item>
            <el-button type="primary" native-type="submit" :loading="loading" style="width: 100%; margin-top: 8px">
              立即登录
            </el-button>
          </el-form>
          <div class="demo-tip">
            默认管理员账号：<code>admin</code> / <code>Admin123456</code>
          </div>
        </el-tab-pane>

        <el-tab-pane label="新用户注册" name="register">
          <el-form :model="regForm" label-position="top" @submit.prevent="handleRegister">
            <el-form-item label="用户名（3-50位）">
              <el-input v-model="regForm.username" placeholder="例如 alice" />
            </el-form-item>
            <el-form-item label="密码（至少6位）">
              <el-input v-model="regForm.password" type="password" show-password placeholder="请输入密码" />
            </el-form-item>
            <el-form-item label="昵称">
              <el-input v-model="regForm.nickname" placeholder="显示名称" />
            </el-form-item>
            <el-form-item label="电子邮箱">
              <el-input v-model="regForm.email" placeholder="alice@example.com" />
            </el-form-item>
            <el-form-item label="所属部门/小组">
              <el-input v-model="regForm.department" placeholder="例如 安全实验小组" />
            </el-form-item>
            <el-button type="success" native-type="submit" :loading="loading" style="width: 100%; margin-top: 8px">
              注册并前往登录
            </el-button>
          </el-form>
        </el-tab-pane>
      </el-tabs>
    </div>
  </div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()
const activeTab = ref('login')
const loading = ref(false)

const loginForm = reactive({ username: '', password: '' })
const regForm = reactive({
  username: '',
  password: '',
  nickname: '',
  email: '',
  department: '实验小组',
})

const isHttps = computed(() => window.location.protocol === 'https:')
const switchProtoUrl = computed(() => {
  const host = window.location.hostname
  return isHttps.value ? `http://${host}:8000/login` : `https://${host}:8443/login`
})

async function handleLogin() {
  if (!loginForm.username || !loginForm.password) {
    ElMessage.warning('请输入用户名和密码')
    return
  }
  loading.value = true
  try {
    await auth.login(loginForm.username, loginForm.password)
    ElMessage.success('登录成功')
    router.push('/documents')
  } catch (err) {
    ElMessage.error(err.message)
  } finally {
    loading.value = false
  }
}

async function handleRegister() {
  if (!regForm.username || !regForm.password) {
    ElMessage.warning('请填写用户名和密码')
    return
  }
  loading.value = true
  try {
    await auth.register(regForm)
    ElMessage.success('注册成功，请登录')
    loginForm.username = regForm.username
    loginForm.password = ''
    activeTab.value = 'login'
  } catch (err) {
    ElMessage.error(err.message)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-wrap {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #eff6ff 0%, #f8fafc 50%, #eef2ff 100%);
  padding: 20px;
}

.login-card {
  width: 100%;
  max-width: 440px;
  background: #fff;
  border-radius: 16px;
  padding: 28px 32px;
  box-shadow: 0 12px 36px rgba(37, 99, 235, 0.1);
  border: 1px solid #e2e8f0;
}

.brand-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.brand-row h1 {
  margin: 0;
  font-size: 20px;
}

.subtitle {
  margin: 4px 0 0;
  font-size: 12px;
  color: #64748b;
}

.proto-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
  padding: 8px 12px;
  background: #f8fafc;
  border-radius: 8px;
}

.demo-tip {
  margin-top: 14px;
  text-align: center;
  font-size: 12px;
  color: #64748b;
}
</style>
