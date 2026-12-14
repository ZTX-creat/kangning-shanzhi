import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { existsSync } from 'node:fs'
import { mkdir, rm } from 'node:fs/promises'
import { createServer } from 'node:net'
import path from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'
import { chromium } from 'playwright-core'

const root = process.cwd()
const tmp = path.join(root, '.tmp')
await mkdir(tmp, { recursive: true })
process.env.TMP = process.env.TMP || tmp
process.env.TEMP = process.env.TEMP || tmp
assert.ok(existsSync(path.join(root, 'dist', 'index.html')), '请先执行 npm run build')

const portProbe = createServer()
portProbe.listen(0, '127.0.0.1')
await once(portProbe, 'listening')
const { port } = portProbe.address()
await new Promise(resolve => portProbe.close(resolve))
const url = `http://127.0.0.1:${port}`
const db = path.join(tmp, `browser-${process.pid}-${Date.now()}.sqlite3`)
const service = spawn(process.env.PYTHON || 'python', [
  '-B', '-m', 'uvicorn', 'backend.app:app', '--host', '127.0.0.1', '--port', String(port),
  '--log-level', 'warning',
], {
  cwd: root, windowsHide: true,
  env: { ...process.env, KANGNING_DB: db },
  stdio: ['ignore', 'inherit', 'inherit'],
})
const exited = once(service, 'exit')
const errors = []
let browser
let page

const executablePath = [
  process.env.CHROME_PATH,
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/usr/bin/chromium', '/usr/bin/google-chrome',
].find(candidate => candidate && existsSync(candidate))
const button = (name, scope = page) => scope.getByRole('button', { name, exact: typeof name === 'string' })
const text = value => page.getByText(value, { exact: true }).first().waitFor()
const dialog = () => page.getByRole('dialog')

async function scrollTop() {
  await page.evaluate(() => window.scrollTo(0, 0))
  await page.waitForTimeout(150)
}
async function shot(name, width, height = 900) {
  await page.setViewportSize({ width, height })
  await scrollTop()
  await page.screenshot({ path: path.join(tmp, `browser-${name}.png`), fullPage: true })
  const layout = await page.evaluate(() => ({
    viewport: window.innerWidth,
    document: document.documentElement.scrollWidth,
    clipped: [...document.querySelectorAll('dialog[open], .topbar-inner, .menu-toolbar, .tray-panel')]
      .filter(el => el.clientWidth && el.scrollWidth > el.clientWidth + 1)
      .map(el => el.className),
  }))
  assert.ok(layout.document <= layout.viewport, `页面横向溢出 ${name}: ${JSON.stringify(layout)}`)
  assert.deepEqual(layout.clipped, [], `控件横向溢出 ${name}: ${JSON.stringify(layout)}`)
}
async function switchRole(name) {
  await page.locator('.role-switch').click()
  await dialog().getByRole('button', { name: new RegExp(name) }).first().click()
  await dialog().waitFor({ state: 'hidden' })
  await page.waitForTimeout(700)
}
async function openDialogFrom(name) {
  await button(name).first().click()
  await dialog().waitFor()
}

try {
  let ready = false
  for (let index = 0; index < 120 && service.exitCode === null; index += 1) {
    try {
      ready = (await fetch(`${url}/api/health`)).ok
    } catch {
      ready = false
    }
    if (ready) break
    await delay(100)
  }
  assert.ok(ready, '测试服务启动失败')

  browser = await chromium.launch({ executablePath, headless: true })
  page = await browser.newPage({ locale: 'zh-CN', viewport: { width: 1440, height: 900 } })
  page.setDefaultTimeout(12000)
  page.on('pageerror', error => errors.push(`PAGE ${String(error)}`))
  page.on('console', message => { if (message.type() === 'error') errors.push(`CONSOLE ${message.text()}`) })
  page.on('response', response => { if (response.status() >= 400) errors.push(`${response.status()} ${response.url()}`) })

  await page.goto(url, { waitUntil: 'networkidle' })
  await text('王奶奶，您好！')
  assert.equal(await page.locator('.dish-card').count(), 15)
  await shot('elder-1440', 1440, 950)

  await page.getByRole('button', { name: '打开问膳知 AI 助手' }).click()
  await page.locator('.assistant-panel').waitFor()
  await page.getByRole('button', { name: '明天有什么适合我的菜？' }).click()
  await page.locator('.assistant-message.assistant').first().waitFor()
  assert.ok(await page.locator('.assistant-message.assistant').count() >= 1)
  assert.ok(await page.locator('.assistant-cite').count() >= 1)
  await shot('assistant', 1440, 950)
  await page.getByRole('button', { name: '关闭问膳知' }).click()

  await button('健康').first().click()
  await page.locator('.health-hub').waitFor()
  assert.equal(await page.locator('.knowledge-card').count(), 15)
  await shot('elder-health', 1440, 950)
  await page.locator('.knowledge-card').first().locator('.knowledge-card-main').click()
  await page.locator('.article-reader').waitFor()
  assert.ok(await page.locator('.article-blocks p').count() >= 1)
  await page.getByRole('dialog').getByRole('button', { name: /收藏/ }).first().click()
  await page.waitForTimeout(500)
  await page.getByRole('dialog').getByRole('button', { name: '读完了' }).click()
  await button('养生菜谱').first().click()
  await page.locator('.recipe-grid').waitFor()
  assert.equal(await page.locator('.recipe-card').count(), 29)
  await page.locator('.recipe-card .btn', { hasText: '看做法' }).first().click()
  await page.locator('.recipe-reader').waitFor()
  assert.ok(await page.locator('.recipe-columns ol li').count() >= 3)
  await shot('elder-recipe', 1440, 950)
  await page.getByRole('dialog').getByRole('button', { name: '关闭', exact: true }).last().click()
  await button(/收藏与历史/).first().click()
  await page.locator('.saved-grid').waitFor()
  await shot('elder-saved', 1440, 950)
  await button(/关怀留言/).first().click()
  await page.locator('.care-circle').waitFor()
  await page.getByLabel('输入私密关怀留言').fill('妈妈今天午饭吃得好吗？')
  await page.getByRole('button', { name: '发送', exact: true }).click()
  await page.waitForTimeout(600)
  await page.getByText('妈妈今天午饭吃得好吗？', { exact: true }).first().waitFor()
  assert.ok((await page.locator('.care-circle').innerText()).includes('妈妈今天午饭吃得好吗'))
  await shot('elder-care-circle', 1440, 950)
  await button('选餐').first().click()
  await page.locator('.dish-card').first().waitFor()

  await openDialogFrom(/搜索菜品或营养需求/)
  await dialog().getByLabel('搜索菜品或营养需求').fill('想补维生素')
  await dialog().getByRole('button', { name: /^搜索/ }).click()
  await page.locator('.search-answer').waitFor()
  assert.match(await page.locator('.search-answer').innerText(), /维生素|营养需求/)
  assert.ok(await page.locator('.gap-card').count() >= 0)
  await shot('search', 1440, 950)
  await dialog().getByRole('button', { name: /关闭/ }).click()

  await page.locator('.dish-card').first().getByRole('button', { name: '加入' }).click()
  await button('确认选餐').first().click()
  await dialog().getByText('确认选餐').first().waitFor()
  await dialog().locator('textarea').first().fill('汤请分装')
  await dialog().getByRole('button', { name: /提交餐单|发送护理确认/ }).click()
  await page.waitForTimeout(700)
  const state = await (await page.request.get(`${url}/api/state?role=elder&resident=1&meal=lunch`)).json()
  assert.equal(state.order.status, 'confirmed')
  assert.equal(state.order.items.length, 1)
  await shot('elder-ordered', 1440, 950)

  await switchRole('家属端')
  await page.getByText(/家属协同入口/).first().waitFor()
  await page.locator('.family-guide').waitFor()
  assert.equal(await page.locator('.dish-card').first().getByText('护理代选', { exact: true }).count(), 0)
  assert.ok(await page.locator('.dish-card').first().getByRole('button', { name: '提交偏好' }).count() >= 1)
  assert.equal(await page.locator('.dish-card').first().getByRole('button', { name: '加入', exact: true }).count(), 0)
  assert.equal(await page.locator('.dish-card').first().locator('.fav').count(), 0)
  await shot('family-menu', 1440, 950)

  await switchRole('护理端')
  await text('护理工作台')
  await shot('care-overview', 1440, 950)
  await button(/档案与评估/).first().click()
  await page.waitForTimeout(300)
  await shot('care-residents', 1440, 950)
  await button(/陪同 \/ 代选/).first().click()
  await page.waitForTimeout(300)
  await shot('care-order', 1440, 950)
  await button(/协同通道/).first().click()
  await page.waitForTimeout(300)
  await shot('care-coord', 1440, 950)
  await button(/健康教育/).first().click()
  await page.locator('.care-education').waitFor()
  await button(/内容库/).first().click()
  await page.locator('.edu-card').first().waitFor()
  await shot('care-education', 1440, 950)
  await button(/关怀留言/).first().click()
  await page.locator('.care-circle').waitFor()
  await page.getByText('妈妈今天午饭吃得好吗？', { exact: true }).first().waitFor()
  assert.ok((await page.locator('.care-circle').innerText()).includes('妈妈今天午饭吃得好吗'))
  await shot('care-messages', 1440, 950)

  await switchRole('配餐端')
  await text('配餐工作台')
  await button(/特殊餐双标签/).first().click()
  await page.waitForTimeout(300)
  const labels = await page.locator('.label-card').count()
  assert.equal(labels, 3)
  await shot('kitchen-specials', 1440, 950)
  await button(/份数汇总/).first().click()
  await page.waitForTimeout(300)
  assert.ok(await page.locator('.type-card').count() >= 3)
  const demandGrid = await page.locator('.grid-2').first().evaluate(element => getComputedStyle(element).display)
  assert.equal(demandGrid, 'grid')
  await shot('kitchen-demand', 1440, 950)

  await switchRole('营养师端')
  await text('营养师工作台')
  await shot('dietitian', 1440, 950)
  await button(/内容库/).first().click()
  await page.locator('.content-studio').waitFor()
  await shot('dietitian-content', 1440, 950)

  await switchRole('管理端')
  await text('运营与治理')
  await button(/内容库/).first().click()
  await page.locator('.content-studio').waitFor()
  assert.ok(await page.locator('.source-row').count() >= 5)
  await shot('admin-content', 1440, 950)
  await button('导入官方链接').click()
  await page.getByRole('dialog').waitFor()
  await page.getByText(/仅允许以下官方域名/).waitFor()
  await shot('admin-import-official', 1440, 950)
  await page.getByRole('dialog').getByRole('button', { name: '取消' }).click()
  await button(/算法实验/).first().click()
  await page.waitForTimeout(900)
  await page.getByText('院区安全候选集审计').waitFor()
  await shot('admin-experiment', 1440, 950)
  await button(/运营总览/).first().click()
  await page.waitForTimeout(300)
  assert.ok(await page.locator('.trend-bar').count() >= 7)
  await shot('admin-dashboard', 1440, 950)

  await switchRole('长者端')
  for (const [width, height] of [[1024, 900], [768, 900], [390, 844], [320, 740]]) {
    await page.setViewportSize({ width, height })
    await scrollTop()
    await shot(`elder-${width}`, width, height)
  }
  await button('健康').first().click()
  await page.locator('.health-hub').waitFor()
  await page.setViewportSize({ width: 320, height: 740 })
  await shot('health-320', 320, 740)
  await button('养生菜谱').first().click()
  await page.locator('.recipe-grid').waitFor()
  await shot('health-recipes-320', 320, 740)
  assert.deepEqual([...new Set(errors)], [])
  console.log('All browser checks passed.')
} catch (error) {
  console.error('Browser check failed:', error)
  console.error([...new Set(errors)])
  await page?.screenshot({ path: path.join(tmp, 'browser-failure.png'), fullPage: true }).catch(() => {})
  throw error
} finally {
  await browser?.close()
  if (service.exitCode === null) service.kill()
  await exited
  await rm(db, { force: true }).catch(() => {})
}
