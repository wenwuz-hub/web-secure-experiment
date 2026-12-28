<template>
  <div class="page-card">
    <div class="page-header">
      <h2 class="page-title">用户管理</h2>
      <div style="display: flex; gap: 10px">
        <el-input
          v-model="keyword"
          placeholder="搜索用户名 / 昵称 / 部门"
          clearable
          style="width: 240px"
          @keyup.enter="loadUsers"
          @clear="loadUsers"
        />
        <el-button type="primary" plain @click="loadUsers">搜索</el-button>
      </div>
    </div>

    <el-table :data="users" v-loading="loading" border stripe>
      <el-table-column prop="id" label="ID" width="70" />
      <el-table-column prop="username" label="用户名" width="140" />
      <el-table-column prop="nickname" label="昵称" width="140" />
      <el-table-column prop="email" label="邮箱" min-width="180" />
      <el-table-column prop="department" label="所属部门" width="140" />
      <el-table-column prop="role" label="角色" width="100">
        <template #default="{ row }">
          <el-tag size="small" :type="row.role === 'admin' ? 'danger' : 'info'">
            {{ row.role }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="注册时间" width="175">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="管理操作" width="120" fixed="right">
        <template #default="{ row }">
          <el-button
            v-if="auth.isAdmin && row.id !== auth.user?.id"
            size="small"
            type="danger"
            plain
            @click="deleteUser(row)"
          >
            删除用户
          </el-button>
          <span v-else style="font-size: 12px; color: #94a3b8">-</span>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '../api/http'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const loading = ref(false)
const keyword = ref('')
const users = ref([])

function formatTime(iso) {
  return iso ? iso.replace('T', ' ').slice(0, 19) : ''
}

async function loadUsers() {
  loading.value = true
  try {
    users.value = await http.get('/users', {
      params: { keyword: keyword.value || undefined },
    })
  } catch (err) {
    ElMessage.error(err.message)
  } finally {
    loading.value = false
  }
}

async function deleteUser(row) {
  await ElMessageBox.confirm(`确认删除用户 ${row.username} 吗？`, '删除用户', { type: 'warning' })
  try {
    await http.delete(`/users/${row.id}`)
    ElMessage.success(`已删除用户 ${row.username}`)
    await loadUsers()
  } catch (err) {
    ElMessage.error(err.message)
  }
}

onMounted(loadUsers)
</script>
