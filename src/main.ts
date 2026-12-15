import { createApp } from 'vue'

async function start(){
  const health = await fetch('/api/health').then(r=>r.json())
  if(health.accounts){
    if(location.search) history.replaceState(null,'','/'+location.hash)
    createApp((await import('./Account.vue')).default).mount('#app')
    return
  }
  await import('./styles.css')
  await import('./daily.css')
  createApp((await import('./App.vue')).default).mount('#app')
}
start().catch(()=>{document.getElementById('app')!.textContent='服务暂时不可用，请刷新重试。'})
