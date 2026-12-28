<template>
  <div class="page-card">
    <div class="page-header">
      <h2 class="page-title">文档工作台</h2>
      <div style="display: flex; gap: 10px; flex-wrap: wrap">
        <el-input
          v-model="filters.keyword"
          placeholder="搜索标题 / 标签 / 正文"
          clearable
          style="width: 220px"
          @keyup.enter="loadDocs"
          @clear="loadDocs"
        />
        <el-select v-model="filters.category" placeholder="全部分类" clearable style="width: 140px" @change="loadDocs">
          <el-option v-for="c in categories" :key="c" :label="c" :value="c" />
        </el-select>
        <el-checkbox v-model="filters.onlyMine" border @change="loadDocs">仅看我的</el-checkbox>
        <el-button type="primary" plain @click="loadDocs">查询</el-button>
        <el-upload
          :show-file-list="false"
          accept=".md,.markdown,.txt"
          :http-request="handleUpload"
        >
          <el-button type="success" plain>上传 .md/.txt</el-button>
        </el-upload>
        <el-button type="primary" @click="openCreate">新建文档</el-button>
      </div>
    </div>

    <el-table :data="docs" v-loading="loading" stripe border>
      <el-table-column prop="id" label="ID" width="65" />
      <el-table-column prop="title" label="文档标题" min-width="200">
        <template #default="{ row }">
          <el-link type="primary" @click="openPreview(row)">{{ row.title }}</el-link>
        </template>
      </el-table-column>
      <el-table-column prop="category" label="分类" width="110">
        <template #default="{ row }">
          <el-tag size="small">{{ row.category }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="owner_nickname" label="作者" width="120" />
      <el-table-column label="可见性" width="90">
        <template #default="{ row }">
          <el-tag size="small" :type="row.is_public ? 'success' : 'info'">
            {{ row.is_public ? '团队' : '私有' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="更新时间" width="175">
        <template #default="{ row }">{{ formatTime(row.updated_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="340" fixed="right">
        <template #default="{ row }">
          <div class="action-row">
            <el-button size="small" @click="openPreview(row)">预览</el-button>
            <el-button size="small" type="primary" plain @click="openHtmlExport(row.id)">HTML导出</el-button>
            <el-button size="small" type="success" plain @click="downloadDoc(row.id)">下载</el-button>
            <el-button
              v-if="canEdit(row)"
              size="small"
              type="warning"
              plain
              @click="openEdit(row)"
            >
              编辑
            </el-button>
            <el-button
              v-if="canEdit(row)"
              size="small"
              type="danger"
              plain
              @click="removeDoc(row)"
            >
              删除
            </el-button>
          </div>
        </template>
      </el-table-column>
    </el-table>

    <!-- 新建/编辑对话框 -->
    <el-dialog v-model="editorVisible" :title="editingId ? '编辑文档' : '新建文档'" width="880px" top="5vh">
      <el-form :model="form" label-width="95px">
        <el-row :gutter="14">
          <el-col :span="12">
            <el-form-item label="文档标题">
              <el-input v-model="form.title" placeholder="请输入文档标题" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="文档分类">
              <el-input v-model="form.category" placeholder="如 使用指南" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="团队可见">
              <el-switch v-model="form.is_public" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="标签">
          <el-input v-model="form.tags" placeholder="多个标签请用英文逗号分隔" />
        </el-form-item>

        <el-form-item label="HTML 元数据">
          <div style="width: 100%">
            <div
              v-for="(item, idx) in attrRows"
              :key="idx"
              style="display: flex; gap: 8px; margin-bottom: 6px"
            >
              <el-input v-model="item.key" placeholder="属性名（如 data-version）" style="width: 45%" />
              <el-input v-model="item.value" placeholder="属性值（如 1.0）" style="width: 45%" />
              <el-button type="danger" plain @click="attrRows.splice(idx, 1)">删除</el-button>
            </div>
            <el-button size="small" @click="attrRows.push({ key: '', value: '' })">+ 添加自定义属性</el-button>
          </div>
        </el-form-item>

        <el-form-item label="Markdown 正文">
          <el-row :gutter="12" style="width: 100%">
            <el-col :span="12">
              <el-input
                v-model="form.content"
                type="textarea"
                :rows="13"
                placeholder="支持 Markdown 语法..."
              />
            </el-col>
            <el-col :span="12">
              <div class="markdown-preview" v-html="renderedEditorHtml" />
            </el-col>
          </el-row>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editorVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveDoc">保存文档</el-button>
      </template>
    </el-dialog>

    <!-- 在线预览对话框 -->
    <el-dialog v-model="previewVisible" :title="previewDoc?.title || '文档预览'" width="780px">
      <div v-if="previewDoc">
        <div style="margin-bottom: 12px; color: #64748b; font-size: 13px; display: flex; gap: 16px; flex-wrap: wrap">
          <span>作者：{{ previewDoc.owner_nickname }}</span>
          <span>分类：{{ previewDoc.category }}</span>
          <span>标签：{{ previewDoc.tags || '无' }}</span>
          <span>更新时间：{{ formatTime(previewDoc.updated_at) }}</span>
        </div>
        <div class="markdown-preview" v-html="renderMarkdown(previewDoc.content)" />
      </div>
      <template #footer>
        <el-button type="primary" plain @click="openHtmlExport(previewDoc.id)">打开独立 HTML 导出页</el-button>
        <el-button @click="previewVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import http from '../api/http'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const loading = ref(false)
const saving = ref(false)
const docs = ref([])
const categories = ['使用指南', '安全实验', '上传文档', '技术方案', '未分类']

const filters = reactive({ keyword: '', category: '', onlyMine: false })

const editorVisible = ref(false)
const editingId = ref(null)
const form = reactive({
  title: '',
  category: '技术方案',
  tags: '',
  content: '',
  is_public: true,
})
const attrRows = ref([])

const previewVisible = ref(false)
const previewDoc = ref(null)

function renderMarkdown(text) {
  return DOMPurify.sanitize(marked.parse(text || ''))
}

const renderedEditorHtml = computed(() => renderMarkdown(form.content))

function formatTime(iso) {
  return iso ? iso.replace('T', ' ').slice(0, 19) : ''
}

function canEdit(doc) {
  return auth.isAdmin || doc.owner_id === auth.user?.id
}

async function loadDocs() {
  loading.value = true
  try {
    docs.value = await http.get('/documents', {
      params: {
        keyword: filters.keyword || undefined,
        category: filters.category || undefined,
        only_mine: filters.onlyMine,
      },
    })
  } catch (err) {
    ElMessage.error(err.message)
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editingId.value = null
  form.title = ''
  form.category = '技术方案'
  form.tags = ''
  form.content = '# 新建文档\n\n在这里编写 Markdown 内容...'
  form.is_public = true
  attrRows.value = [{ key: 'data-version', value: '1.0' }]
  editorVisible.value = true
}

function openEdit(doc) {
  editingId.value = doc.id
  form.title = doc.title
  form.category = doc.category
  form.tags = doc.tags
  form.content = doc.content
  form.is_public = doc.is_public
  attrRows.value = Object.entries(doc.custom_attributes || {}).map(([key, value]) => ({
    key,
    value: String(value),
  }))
  editorVisible.value = true
}

function openPreview(doc) {
  previewDoc.value = doc
  previewVisible.value = true
}

async function saveDoc() {
  if (!form.title.trim()) {
    ElMessage.warning('请输入文档标题')
    return
  }
  const custom_attributes = {}
  for (const row of attrRows.value) {
    if (row.key.trim()) {
      custom_attributes[row.key] = row.value
    }
  }
  saving.value = true
  try {
    const payload = { ...form, custom_attributes }
    if (editingId.value) {
      await http.put(`/documents/${editingId.value}`, payload)
      ElMessage.success('文档更新成功')
    } else {
      await http.post('/documents', payload)
      ElMessage.success('文档创建成功')
    }
    editorVisible.value = false
    await loadDocs()
  } catch (err) {
    ElMessage.error(err.message)
  } finally {
    saving.value = false
  }
}

async function removeDoc(doc) {
  await ElMessageBox.confirm(`确认删除文档《${doc.title}》吗？`, '删除确认', { type: 'warning' })
  try {
    await http.delete(`/documents/${doc.id}`)
    ElMessage.success('已删除')
    await loadDocs()
  } catch (err) {
    ElMessage.error(err.message)
  }
}

async function handleUpload(option) {
  const fd = new FormData()
  fd.append('file', option.file)
  fd.append('category', '上传文档')
  fd.append('is_public', 'true')
  try {
    await http.post('/documents/upload', fd)
    ElMessage.success(`文件 ${option.file.name} 上传成功`)
    await loadDocs()
  } catch (err) {
    ElMessage.error(err.message)
  }
}

function downloadDoc(id) {
  window.open(`/api/documents/${id}/download`, '_blank')
}

function openHtmlExport(id) {
  window.open(`/api/documents/${id}/export-html`, '_blank')
}

onMounted(loadDocs)
</script>

<style scoped>
.action-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: nowrap;
}

.action-row .el-button + .el-button {
  margin-left: 0;
}
</style>
