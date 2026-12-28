<template>
  <div style="display: flex; flex-direction: column; gap: 18px">
    <el-row :gutter="18">
      <el-col :span="12">
        <div class="page-card">
          <h3 style="margin-top: 0">个人信息维护</h3>
          <el-form :model="profileForm" label-width="85px">
            <el-form-item label="用户名">
              <el-input :model-value="auth.user?.username" disabled />
            </el-form-item>
            <el-form-item label="角色">
              <el-tag :type="auth.isAdmin ? 'danger' : 'info'">
                {{ auth.isAdmin ? '管理员 (admin)' : '普通用户 (user)' }}
              </el-tag>
            </el-form-item>
            <el-form-item label="昵称">
              <el-input v-model="profileForm.nickname" />
            </el-form-item>
            <el-form-item label="电子邮箱">
              <el-input v-model="profileForm.email" />
            </el-form-item>
            <el-form-item label="所属部门">
              <el-input v-model="profileForm.department" />
            </el-form-item>
            <el-form-item label="个人简介">
              <el-input v-model="profileForm.bio" type="textarea" :rows="3" />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="savingProfile" @click="saveProfile">保存信息</el-button>
            </el-form-item>
          </el-form>
        </div>
      </el-col>

      <el-col :span="12">
        <div class="page-card" style="margin-bottom: 18px">
          <h3 style="margin-top: 0">修改登录密码</h3>
          <el-form :model="pwdForm" label-width="85px">
            <el-form-item label="当前密码">
              <el-input v-model="pwdForm.old_password" type="password" show-password />
            </el-form-item>
            <el-form-item label="新密码">
              <el-input v-model="pwdForm.new_password" type="password" show-password placeholder="至少6位" />
            </el-form-item>
            <el-form-item>
              <el-button type="warning" :loading="savingPwd" @click="changePassword">更新密码</el-button>
            </el-form-item>
          </el-form>
        </div>

        <div class="page-card">
          <h3 style="margin-top: 0; color: #dc2626">危险区域：账号注销</h3>
          <p style="font-size: 13px; color: #64748b">
            注销账号将删除当前用户及其名下的私有文档与会话记录（内置 admin 账号受保护不可注销）。
          </p>
          <el-button
            type="danger"
            plain
            :disabled="auth.user?.username === 'admin'"
            @click="deleteSelf"
          >
            注销并删除我的账号
          </el-button>
        </div>
      </el-col>
    </el-row>

    <div class="page-card">
      <div class="page-header">
        <h3 style="margin: 0">我的会话管理记录（Server-side Session + HttpOnly Cookie）</h3>
        <el-button size="small" @click="loadSessions">刷新会话</el-button>
      </div>
      <el-table :data="sessions" border stripe size="small">
        <el-table-column prop="session_prefix" label="会话令牌前缀" width="145" />
        <el-table-column prop="protocol" label="登录协议" width="95">
          <template #default="{ row }">
            <el-tag size="small" :type="row.protocol === 'https' ? 'success' : 'warning'">
              {{ row.protocol.toUpperCase() }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="ip_address" label="客户端 IP" width="135" />
        <el-table-column prop="user_agent" label="浏览器标识" show-overflow-tooltip />
        <el-table-column label="状态" width="105">
          <template #default="{ row }">
            <el-tag v-if="row.is_current" size="small" type="success">当前会话</el-tag>
            <el-tag v-else-if="row.revoked" size="small" type="info">已吊销</el-tag>
            <el-tag v-else size="small" type="primary">活跃</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="165">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="过期时间" width="165">
          <template #default="{ row }">{{ formatTime(row.expires_at) }}</template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '../api/http'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()
const savingProfile = ref(false)
const savingPwd = ref(false)
const sessions = ref([])

const profileForm = reactive({
  nickname: '',
  email: '',
  department: '',
  bio: '',
})

const pwdForm = reactive({
  old_password: '',
  new_password: '',
})

function formatTime(iso) {
  return iso ? iso.replace('T', ' ').slice(0, 19) : ''
}

function syncProfileForm() {
  if (!auth.user) return
  profileForm.nickname = auth.user.nickname || ''
  profileForm.email = auth.user.email || ''
  profileForm.department = auth.user.department || ''
  profileForm.bio = auth.user.bio || ''
}

async function saveProfile() {
  savingProfile.value = true
  try {
    auth.user = await http.put('/users/me', profileForm)
    ElMessage.success('个人信息已更新')
  } catch (err) {
    ElMessage.error(err.message)
  } finally {
    savingProfile.value = false
  }
}

async function changePassword() {
  if (!pwdForm.old_password || !pwdForm.new_password) {
    ElMessage.warning('请填写旧密码与新密码')
    return
  }
  savingPwd.value = true
  try {
    await http.put('/users/me/password', pwdForm)
    pwdForm.old_password = ''
    pwdForm.new_password = ''
    ElMessage.success('密码已修改，其他历史会话已自动吊销')
    await loadSessions()
  } catch (err) {
    ElMessage.error(err.message)
  } finally {
    savingPwd.value = false
  }
}

async function deleteSelf() {
  await ElMessageBox.confirm('确定要永久注销并删除当前账号吗？此操作不可撤销。', '注销确认', {
    type: 'warning',
  })
  try {
    await http.delete('/users/me')
    auth.user = null
    auth.session = null
    ElMessage.success('账号已注销')
    router.push('/login')
  } catch (err) {
    ElMessage.error(err.message)
  }
}

async function loadSessions() {
  try {
    sessions.value = await http.get('/auth/sessions')
  } catch (err) {
    ElMessage.error(err.message)
  }
}

onMounted(() => {
  syncProfileForm()
  loadSessions()
})
</script>
