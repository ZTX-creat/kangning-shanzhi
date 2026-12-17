import {parse} from '@vue/compiler-sfc'
import {readFileSync,writeFileSync} from 'node:fs'
import {dirname,join} from 'node:path'
import assert from 'node:assert/strict'

const seen=new Set(),controls=[],calls=[]
const load=file=>readFileSync(file,'utf8')
function inspect(file){
  if(seen.has(file))return
  seen.add(file)
  const source=load(file)
  const entry=(line,tag,title)=>controls.push([file,line,tag,title.trim().replace(/\s+/g,' ').slice(0,90)])
  if(file.endsWith('.vue')){
    const {descriptor,errors}=parse(source,{filename:file})
    assert.equal(errors.length,0,file)
    function walk(node){
      if(['button','input','select','textarea','a','form','summary','video'].includes(node.tag)){
        const prop=k=>node.props.find(p=>p.name===k)?.value?.content
        const label=prop('aria-label')||prop('placeholder')||node.loc.source.replace(/<[^>]*>/g,'')||prop('id')||node.props.find(p=>p.exp)?.exp.content||'动态'
        entry(node.loc.start.line,node.tag,label)
      }
      node.children?.forEach(walk)
    }
    walk(descriptor.template.ast)
    for(const match of source.matchAll(/from\s+['"](\.[^'"]+\.vue)['"]/g))inspect(join(dirname(file),match[1]).replaceAll('\\','/'))
  }
  source.split('\n').forEach((line,i)=>{
    if(file.endsWith('accountForms.js'))for(const m of line.matchAll(/<(button|input|select|textarea|a|form|summary)\b([^>]*)>([^<]*)/g))
      entry(i+1,m[1],m[3].trim()||m[2])
    for(const m of line.matchAll(/\b(?:req|read|write|fetch)\(\s*['"`](\/[^'"`?+$\s]+)/g))calls.push([file,i+1,m[1]])
  })
}
for(const file of ['Account.vue','accountForms.js','lib/voiceTasks.js','lib/serviceTasks.js','lib/assistantActions.js','lib/mealQuestions.js'])inspect('src/'+file)
const table=rows=>rows.map(cols=>'| '+cols.map(v=>String(v).replaceAll('|','\\|')).join(' | ')+' |').join('\n')
const report=`# 老人端静态检查清单

从账号入口及直接引用的页面和助手业务文件中发现 ${controls.length} 处控件定义、${calls.length} 处带路径的业务调用。动态生成的选项、运行时路径和不同权限的操作分支仍需人工核对。这里的数量不代表独立功能数或已完成数。验收结果见 [7.0 验收记录](ai7-coverage.md)。

| 文件 | 行 | 控件 | 文字或绑定 |
| --- | --- | --- | --- |
${table(controls)}

| 文件 | 行 | 业务路径前缀 |
| --- | --- | --- |
${table(calls)}
`
const path='docs/ai7-inventory.md'
if(process.argv.includes('--update'))writeFileSync(path,report)
else assert(load(path)===report,'操作清单已变化，请更新并复核代办覆盖情况')
console.log(seen.size,'sources',controls.length,'controls',calls.length,'calls')
