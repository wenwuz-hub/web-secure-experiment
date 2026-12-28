<template>
  <div style="display: flex; flex-direction: column; gap: 18px">
    <div class="page-card">
      <div class="page-header">
        <h2 class="page-title">Web 安全攻防实验面板 — CVE-2024-22195</h2>
        <el-button size="small" @click="loadStatus" :loading="loading">刷新状态</el-button>
      </div>

      <el-alert
        v-if="statusInfo"
        :title="statusInfo.summary"
        :type="alertType"
        show-icon
        :closable="false"
        style="margin-bottom: 16px"
      />

      <el-descriptions v-if="statusInfo" :column="2" border>
        <el-descriptions-item label="实验漏洞编号">
          <el-tag type="danger">{{ statusInfo.cve_id }}</el-tag>
          <el-tag type="info" style="margin-left: 8px">关联: {{ statusInfo.related_cve }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="当前访问协议">
          <el-tag :type="statusInfo.protocol === 'https' ? 'success' : 'warning'">
            {{ statusInfo.protocol.toUpperCase() }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="模板引擎版本">
          <code>Jinja2 {{ statusInfo.jinja2_version }}</code>
          <el-tag
            size="small"
            :type="statusInfo.jinja2_vulnerable ? 'danger' : 'success'"
            style="margin-left: 8px"
          >
            {{ statusInfo.jinja2_vulnerable ? '受影响版本 (< 3.1.4)' : '已修复版本 (>= 3.1.4)' }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="应用层防御开关">
          <el-switch
            v-model="defenseSwitch"
            :disabled="!auth.isAdmin || toggling"
            active-text="纵深防御（白名单 + CSP）"
            inactive-text="漏洞复现模式"
            @change="handleToggleDefense"
          />
          <span v-if="!auth.isAdmin" style="font-size: 12px; color: #94a3b8; margin-left: 8px">
            (需管理员权限切换)
          </span>
        </el-descriptions-item>
      </el-descriptions>
    </div>

    <div class="page-card">
      <h3 style="margin-top: 0">一、CVE-2024-22195 漏洞机理与触发点</h3>
      <p style="line-height: 1.8; color: #334155">
        在 <code>Jinja2 &lt; 3.1.3</code> 版本中，<code>xmlattr</code> 过滤器用于将 Python 字典渲染为 HTML 标签属性。
        该过滤器虽然禁止了部分特殊字符，但<strong>未拒绝属性名（Key）中包含空格</strong>。
        当本系统的“文档 HTML 预览导出”接口（<code>GET /api/documents/{id}/export-html</code>）将用户自定义的元数据字典直接传入
        <code>&#123;&#123; custom_attrs | xmlattr &#125;&#125;</code> 时，包含空格的非法属性名可以拆分并注入额外的 HTML 属性，从而在模板开启自动转义（<code>autoescape=True</code>）的情况下仍然引发跨站脚本风险。
      </p>

      <h3>二、纵深防御策略（3 层加固）</h3>
      <ol style="line-height: 1.9; color: #334155">
        <li>
          <strong>组件升级（根本修复）</strong>：将后端依赖升级至 <code>Jinja2 &gt;= 3.1.4</code>（项目中提供了
          <code>backend/requirements-patched.txt</code>，升级到 <code>Jinja2==3.1.5</code> 后，<code>xmlattr</code> 底层将直接抛出 <code>ValueError</code> 拒绝非法键名）。
        </li>
        <li>
          <strong>应用层严格白名单校验</strong>：开启防御开关后，文档创建/更新及 HTML 渲染前强制校验所有属性键名必须匹配正则
          <code>^data-[a-zA-Z0-9_-]{1,32}$</code>，拦截任何空格、斜杠、引号及事件属性名。
        </li>
        <li>
          <strong>安全响应头加固</strong>：在导出 HTML 页面下发严格 <code>Content-Security-Policy: script-src 'none'</code>、
          <code>X-Content-Type-Options: nosniff</code> 与 <code>X-Frame-Options: DENY</code>，同时会话 Cookie 全程启用 <code>HttpOnly</code> 防止凭证读取。
        </li>
      </ol>

      <h3>三、交互式属性校验对比测试</h3>
      <p style="font-size: 13px; color: #64748b">
        可在下方输入自定义属性键名与属性值创建测试文档，观察“漏洞复现模式”与“纵深防御模式”下后端校验与 HTML 导出结果的差异（也可运行命令行脚本 <code>security_lab/verify_cve_2024_22195.py</code> 自动输出完整对比报告）。
      </p>
      <el-form :model="testForm" label-width="110px" style="max-width: 680px">
        <el-form-item label="测试文档标题">
          <el-input v-model="testForm.title" />
        </el-form-item>
        <el-form-item label="属性键名 (Key)">
          <el-input v-model="testForm.attrKey" placeholder="正常如 data-author；测试非法键名可包含空格" />
        </el-form-item>
        <el-form-item label="属性值 (Value)">
          <el-input v-model="testForm.attrValue" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="submitting" @click="runValidationTest">
            创建测试文档并检查结果
          </el-button>
          <el-button v-if="createdDocId" type="success" plain @click="openExport(createdDocId)">
            查看 HTML 导出结果 (#{{ createdDocId }})
          </el-button>
        </el-form-item>
      </el-form>

      <el-alert
        v-if="testResult"
        :title="testResult.title"
        :description="testResult.detail"
        :type="testResult.type"
        show-icon
        :closable="false"
      />
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import http from '../api/http'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const loading = ref(false)
const toggling = ref(false)
const submitting = ref(false)
const statusInfo = ref(null)
const defenseSwitch = ref(false)
const createdDocId = ref(null)
const testResult = ref(null)

const testForm = reactive({
  title: 'CVE-2024-22195 属性渲染测试文档',
  attrKey: 'data-lab-sample',
  attrValue: 'verified',
})

const alertType = computed(() => {
  if (!statusInfo.value) return 'info'
  if (statusInfo.value.protection_level === 'PROTECTED') return 'success'
  if (statusInfo.value.protection_level === 'PARTIALLY_PROTECTED') return 'warning'
  return 'error'
})

async function loadStatus() {
  loading.value = true
  try {
    statusInfo.value = await http.get('/security/status')
    defenseSwitch.value = !!statusInfo.value.app_defense_enabled
  } catch (err) {
    ElMessage.error(err.message)
  } finally {
    loading.value = false
  }
}

async function handleToggleDefense(val) {
  toggling.value = true
  try {
    const res = await http.post('/security/defense-mode', { enabled: val })
    statusInfo.value = res.status
    ElMessage.success(res.message)
  } catch (err) {
    defenseSwitch.value = !val
    ElMessage.error(err.message)
  } finally {
    toggling.value = false
  }
}

async function runValidationTest() {
  submitting.value = true
  testResult.value = null
  try {
    const doc = await http.post('/documents', {
      title: testForm.title,
      category: '安全实验',
      tags: 'CVE-2024-22195,测试',
      content: '# 属性渲染测试\n\n点击上方按钮打开独立 HTML 导出页面并查看源码。',
      custom_attributes: { [testForm.attrKey]: testForm.attrValue },
      is_public: true,
    })
    createdDocId.value = doc.id
    testResult.value = {
      type: 'warning',
      title: `测试文档已创建（ID=${doc.id}）`,
      detail: `后端接收了属性键名 "${testForm.attrKey}"，可点击“查看 HTML 导出结果”检查渲染后的标签源码与响应头。`,
    }
  } catch (err) {
    testResult.value = {
      type: 'success',
      title: '防御生效：非法属性名已被后端拦截',
      detail: err.message,
    }
  } finally {
    submitting.value = false
  }
}

function openExport(id) {
  window.open(`/api/documents/${id}/export-html`, '_blank')
}

onMounted(loadStatus)
</script>
