<template>
  <div class="page-card">
    <div class="page-header">
      <h2 class="page-title">用户操作审计日志</h2>
      <div style="display: flex; gap: 10px; flex-wrap: wrap">
        <el-select v-model="action" placeholder="全部操作类型" clearable style="width: 180px" @change="loadLogs">
          <el-option v-for="act in actions" :key="act" :label="act" :value="act" />
        </el-select>
        <el-input
          v-model="keyword"
          placeholder="搜索用户名 / URI / 详情"
          clearable
          style="width: 220px"
          @keyup.enter="loadLogs"
          @clear="loadLogs"
        />
        <el-button type="primary" plain @click="loadLogs">刷新查询</el-button>
      </div>
    </div>

    <el-table :data="logs" v-loading="loading" border stripe size="small">
      <el-table-column prop="id" label="ID" width="65" />
      <el-table-column prop="username" label="操作用户" width="115" />
      <el-table-column prop="action" label="操作类型" width="155">
        <template #default="{ row }">
          <el-tag size="small" :type="tagType(row.action)">{{ row.action }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="protocol" label="协议" width="75">
        <template #default="{ row }">
          <el-tag size="small" :type="row.protocol === 'https' ? 'success' : 'warning'">
            {{ row.protocol.toUpperCase() }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="method" label="方法" width="75" />
      <el-table-column prop="uri" label="请求 URI" min-width="175" show-overflow-tooltip />
      <el-table-column prop="ip_address" label="来源 IP" width="125" />
      <el-table-column prop="status_code" label="状态码" width="75" />
      <el-table-column prop="detail" label="操作详情" min-width="220" show-overflow-tooltip />
      <el-table-column label="时间" width="165">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import http from '../api/http'

const loading = ref(false)
const action = ref('')
const keyword = ref('')
const logs = ref([])

const actions = [
  'REGISTER',
  'LOGIN',
  'LOGIN_FAILED',
  'LOGOUT',
  'UPDATE_PROFILE',
  'CHANGE_PASSWORD',
  'CREATE_DOC',
  'UPDATE_DOC',
  'DELETE_DOC',
  'UPLOAD_DOC',
  'DOWNLOAD_DOC',
  'EXPORT_HTML',
  'EXPORT_HTML_BLOCKED',
  'TOGGLE_DEFENSE',
  'ADMIN_DELETE_USER',
]

function formatTime(iso) {
  return iso ? iso.replace('T', ' ').slice(0, 19) : ''
}

function tagType(act) {
  if (act.includes('FAILED') || act.includes('DELETE')) return 'danger'
  if (act.includes('BLOCKED') || act.includes('DEFENSE')) return 'warning'
  if (act.includes('LOGIN') || act.includes('CREATE')) return 'success'
  return 'info'
}

async function loadLogs() {
  loading.value = true
  try {
    logs.value = await http.get('/logs', {
      params: {
        action: action.value || undefined,
        keyword: keyword.value || undefined,
        limit: 100,
      },
    })
  } catch (err) {
    ElMessage.error(err.message)
  } finally {
    loading.value = false
  }
}

onMounted(loadLogs)
</script>
