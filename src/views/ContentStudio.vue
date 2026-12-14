<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  BookOpen, Check, ExternalLink, Globe2, LoaderCircle, ShieldCheck, X,
} from 'lucide-vue-next'
import Sheet from '../components/Sheet.vue'
import { errorMessage, getArticle } from '../lib/api'
import { shortDate } from '../lib/format'
import type { ArticleDetail, ArticleSummary, Context, State, WriteAction } from '../types'

const props = defineProps<{
  state: State
  ctx: Context
  busy: boolean
  write: WriteAction
  notify: (text: string) => void
}>()

const filter = ref<'queue' | 'published' | 'all'>('queue')
const article = ref<ArticleDetail | null>(null)
const loading = ref(false)
const importOpen = ref(false)
const importUrl = ref('')
const importCategory = ref('nutrition')
const importing = ref(false)

const content = computed(() => props.state.content)
const articles = computed(() => content.value.knowledge)
const queue = computed(() => content.value.review_queue)
const sources = computed(() => content.value.sources)
const visible = computed(() => {
  if (filter.value === 'queue') return queue.value
  if (filter.value === 'published') return articles.value.filter(item => item.status === 'published')
  return articles.value
})
function statusLabel(status: string) {
  return status === 'published' ? '已发布' : status === 'draft' ? '草稿' : status === 'expired' ? '已过期' : status
}
function statusTone(status: string) {
  return status === 'published' ? 'green' : status === 'draft' ? 'amber' : 'muted'
}
async function open(id: number) {
  loading.value = true
  try {
    article.value = await getArticle(id, props.ctx)
  } catch (error) {
    props.notify(errorMessage(error))
  } finally {
    loading.value = false
  }
}
async function setStatus(id: number, status: 'published' | 'draft' | 'expired') {
  const result = await props.write(`/content/article/${id}/review`, { status },
    status === 'published' ? '已发布，老人端可见' : status === 'expired' ? '已下线' : '已转为草稿')
  if (result) article.value = null
}

async function importOfficial() {
  const url = importUrl.value.trim()
  if (!url) { props.notify('请粘贴官方文章链接'); return }
  importing.value = true
  try {
    const result = await props.write('/content/import-url', {
      url, category: importCategory.value,
    }, '已生成待审核草稿，审核后才对老人展示')
    if (result) {
      importOpen.value = false
      importUrl.value = ''
      filter.value = 'queue'
    }
  } finally {
    importing.value = false
  }
}
</script>

<template>
  <section class="content-studio">
    <div class="workhead">
      <div>
        <span class="section-kicker">内容治理 · 来源、审核、有效期</span>
        <h2>健康知识库</h2>
        <p class="muted small">只有“已发布且未过期”的内容会出现在老人/家属端；草稿和过期内容仅员工可见。</p>
      </div>
      <div class="studio-head-actions">
        <button class="btn soft" @click="importOpen = true"><Globe2 :size="15" />导入官方链接</button>
        <div class="studio-stats">
          <span><b>{{ content.stats.published }}</b>已发布</span>
          <span><b>{{ content.stats.draft }}</b>草稿</span>
          <span><b>{{ content.stats.expired }}</b>过期</span>
          <span><b>{{ content.stats.recipes }}</b>菜谱</span>
        </div>
      </div>
    </div>

    <div class="segmented studio-tabs">
      <button :aria-pressed="filter === 'queue'" @click="filter = 'queue'">待审核 {{ queue.length }}</button>
      <button :aria-pressed="filter === 'published'" @click="filter = 'published'">已发布</button>
      <button :aria-pressed="filter === 'all'" @click="filter = 'all'">全部 {{ articles.length }}</button>
    </div>

    <div class="panel studio-table">
      <div v-if="!visible.length" class="empty"><strong>这里没有需要处理的内容</strong><span>审核队列清空后，可切换“全部”查看。</span></div>
      <article v-for="item in visible" :key="item.id" class="studio-row">
        <div class="studio-art" :class="item.tone"><BookOpen :size="19" /></div>
        <div class="studio-copy">
          <div class="row">
            <span class="chip" :class="statusTone(item.status)">{{ statusLabel(item.status) }}</span>
            <span class="chip" :class="item.tone">{{ item.category_label }}</span>
            <span class="tiny-text">{{ item.read_minutes }} 分钟</span>
          </div>
          <b>{{ item.title }}</b>
          <p>{{ item.summary }}</p>
          <span class="tiny-text">审核：{{ item.reviewer }} · 来源：{{ item.source }} · 有效期至 {{ item.expires_at?.slice(0, 10) || '未设置' }}</span>
        </div>
        <div class="studio-actions">
          <button class="btn tiny ghost" @click="open(item.id)">预览</button>
          <button v-if="item.status !== 'published'" class="btn tiny soft" :disabled="busy"
            @click="setStatus(item.id, 'published')"><Check :size="13" />发布</button>
          <button v-if="item.status === 'published'" class="btn tiny ghost" :disabled="busy"
            @click="setStatus(item.id, 'expired')"><X :size="13" />下线</button>
        </div>
      </article>
    </div>

    <section v-if="sources.length" class="panel">
      <div class="panel-head"><div><span class="section-kicker">来源登记 · 管理员可见</span><h3 class="panel-title">内容来源与授权</h3></div><ShieldCheck :size="18" /></div>
      <div class="source-list">
        <div v-for="source in sources" :key="source.id" class="source-row">
          <b>{{ source.name }}</b>
          <span class="chip muted">{{ source.publisher }}</span>
          <p>{{ source.license }}</p>
          <p class="tiny-text">{{ source.note }}</p>
          <a v-if="source.url" :href="source.url" target="_blank" rel="noreferrer">查看来源 <ExternalLink :size="12" /></a>
        </div>
      </div>
    </section>

    <Sheet v-if="article" :title="article.title" :subtitle="`${article.category_label} · ${statusLabel(article.status)} · 审核 ${article.reviewer}`" wide @close="article = null">
      <div class="preview">
        <div class="row"><span class="chip" :class="article.tone">{{ article.category_label }}</span><span class="chip" :class="statusTone(article.status)">{{ statusLabel(article.status) }}</span><span v-for="tag in article.tags" :key="tag" class="chip muted">{{ tag }}</span></div>
        <div class="article-blocks">
          <template v-for="(block, index) in article.blocks" :key="index">
            <h3 v-if="block.type === 'h'">{{ block.text }}</h3>
            <ul v-else-if="block.type === 'list'"><li v-for="entry in block.items" :key="entry">{{ entry }}</li></ul>
            <p v-else-if="block.type === 'note'" class="note">{{ block.text }}</p>
            <p v-else>{{ block.text }}</p>
          </template>
        </div>
        <div class="source-box">
          <b>来源：{{ article.source_detail.name }}</b>
          <p>{{ article.source_detail.note }}</p>
          <p class="tiny-text">审核：{{ article.reviewer }} · 有效期至 {{ article.expires_at?.slice(0, 10) || '未设置' }}</p>
          <a v-if="article.external_url" :href="article.external_url" target="_blank" rel="noreferrer">阅读官方原文 <ExternalLink :size="12" /></a>
        </div>
      </div>
      <template #footer>
        <button class="btn ghost" @click="article = null">关闭</button>
        <button v-if="article.status !== 'published'" class="btn primary" :disabled="busy" @click="setStatus(article.id, 'published')">审核发布</button>
        <button v-else class="btn ghost" :disabled="busy" @click="setStatus(article.id, 'expired')">下线过期</button>
      </template>
    </Sheet>

    <Sheet v-if="importOpen" title="导入官方健康内容" subtitle="只抓取标题、摘要和短摘录，生成待审核草稿；不会直接展示给老人。" wide @close="importOpen = false">
      <div class="import-form">
        <label class="field"><span>官方文章链接（HTTPS）</span>
          <input v-model="importUrl" class="input" maxlength="1000"
            placeholder="例如 https://www.nhc.gov.cn/..."/>
        </label>
        <label class="field"><span>分类</span>
          <select v-model="importCategory" class="select">
            <option v-for="item in content.categories" :key="item.id" :value="item.id">{{ item.label }}</option>
          </select>
        </label>
        <div class="import-policy">
          <b>仅允许以下官方域名：</b>
          <p>{{ content.import_policy?.domains?.join('、') || 'nhc.gov.cn、cnsoc.org、chinacdc.cn 等' }}</p>
          <p>系统只保存摘要/短摘录和原文链接，不复制全文；抓取结果一律进入待审核队列。</p>
        </div>
      </div>
      <template #footer>
        <button class="btn ghost" @click="importOpen = false">取消</button>
        <button class="btn primary" :disabled="importing || !importUrl.trim()" @click="importOfficial">
          <LoaderCircle v-if="importing" class="spin" :size="15" /><Globe2 v-else :size="15" />
          {{ importing ? '正在抓取…' : '抓取并生成草稿' }}
        </button>
      </template>
    </Sheet>
  </section>
</template>

<style scoped>
.content-studio { display: flex; flex-direction: column; gap: 13px; }
.workhead { display: flex; justify-content: space-between; gap: 16px; align-items: flex-end; flex-wrap: wrap; }
.workhead h2 { font-family: var(--font-display); font-size: 27px; margin-top: 2px; }
.workhead p { margin-top: 3px; }
.studio-head-actions { display: flex; align-items: flex-end; gap: 9px; flex-wrap: wrap; justify-content: flex-end; }
.studio-stats { display: flex; gap: 7px; flex-wrap: wrap; }
.studio-stats span { background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: 7px 10px; font-size: 10.5px; color: var(--muted); display: flex; flex-direction: column; align-items: center; min-width: 58px; }
.studio-stats b { font-size: 19px; color: var(--ink); }
.studio-tabs { align-self: flex-start; }
.studio-table { display: flex; flex-direction: column; gap: 0; padding: 4px 16px; }
.studio-row { display: flex; align-items: flex-start; gap: 10px; padding: 12px 0; border-top: 1px dashed var(--line); }
.studio-row:first-child { border-top: 0; }
.studio-art { width: 38px; height: 38px; border-radius: 10px; display: grid; place-items: center; background: var(--green-soft); color: var(--green-deep); flex: 0 0 auto; }
.studio-art.amber { background: var(--amber-soft); color: #7b4e0d; }
.studio-art.blue { background: var(--blue-soft); color: #28536b; }
.studio-art.coral { background: var(--coral-soft); color: #8c352c; }
.studio-art.purple { background: var(--purple-soft); color: #4e4176; }
.studio-copy { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.studio-copy b { font-size: 14px; }
.studio-copy p { color: var(--muted); font-size: 11.5px; line-height: 1.45; }
.studio-actions { display: flex; gap: 4px; align-items: center; flex-wrap: wrap; justify-content: flex-end; }
.source-list { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px; }
.source-row { border: 1px solid var(--line); border-radius: 10px; padding: 10px; display: flex; flex-direction: column; gap: 3px; font-size: 11.5px; }
.source-row b { font-size: 13px; }
.source-row p { color: var(--muted); }
.source-row a { color: var(--green-deep); display: inline-flex; align-items: center; gap: 3px; font-size: 11px; }
.preview { display: flex; flex-direction: column; gap: 12px; }
.preview .article-blocks { max-width: 760px; display: flex; flex-direction: column; gap: 9px; line-height: 1.75; }
.preview .article-blocks h3 { font-size: 17px; }
.preview .article-blocks p, .preview .article-blocks li { font-size: 13.5px; }
.preview .article-blocks ul { padding-left: 20px; list-style: disc; display: flex; flex-direction: column; gap: 5px; }
.note { background: var(--amber-soft); color: #6b4a16; border-radius: 8px; padding: 9px; }
.source-box { background: var(--surface-2); border-radius: 9px; padding: 10px; display: flex; flex-direction: column; gap: 3px; font-size: 11.5px; color: var(--muted); }
.source-box b { color: var(--ink-soft); }
.source-box a { color: var(--green-deep); display: inline-flex; align-items: center; gap: 3px; }
.import-form { display: flex; flex-direction: column; gap: 13px; }
.import-policy { background: var(--surface-2); border-radius: 10px; padding: 11px; font-size: 11.5px; color: var(--muted); line-height: 1.55; }
.import-policy b { color: var(--ink-soft); }
@media (max-width: 900px) { .source-list { grid-template-columns: 1fr; } .studio-row { flex-wrap: wrap; } .studio-actions { width: 100%; justify-content: flex-start; padding-left: 48px; } }
</style>
