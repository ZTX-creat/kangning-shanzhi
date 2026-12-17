# 老人端静态检查清单

从账号入口及直接引用的页面和助手业务文件中发现 411 处控件定义、138 处带路径的业务调用。动态生成的选项、运行时路径和不同权限的操作分支仍需人工核对。这里的数量不代表独立功能数或已完成数。验收结果见 [7.0 验收记录](ai7-coverage.md)。

| 文件 | 行 | 控件 | 文字或绑定 |
| --- | --- | --- | --- |
| src/Account.vue | 177 | form | 膳知 账号 密码 {{error}} {{busy?'正在登录':'登录'}} 机构入驻营养师注册 |
| src/Account.vue | 179 | input | username |
| src/Account.vue | 180 | input | password |
| src/Account.vue | 182 | button | {{busy?'正在登录':'登录'}} |
| src/Account.vue | 183 | button | 机构入驻 |
| src/Account.vue | 183 | button | 营养师注册 |
| src/Account.vue | 190 | button | 膳知 |
| src/Account.vue | 192 | button | 首页 |
| src/Account.vue | 193 | button | 问膳知 |
| src/Account.vue | 194 | button | 我的 |
| src/Account.vue | 197 | button | 大字 |
| src/Account.vue | 197 | button | {{reading?'停止':'朗读'}} |
| src/Account.vue | 197 | button | 消息与授权 |
| src/Account.vue | 203 | button | 返回首页 |
| src/Account.vue | 206 | button | 长辈模式 · 大图选餐 |
| src/Account.vue | 207 | button | 标准模式 · 完整首页 |
| src/Account.vue | 212 | select | {{p.name}} |
| src/Account.vue | 218 | a | 健康 |
| src/Account.vue | 219 | button | 刷新进度 |
| src/Account.vue | 221 | button | 重试 |
| src/Account.vue | 221 | button | 退出登录 |
| src/Account.vue | 223 | button | {{data.family?'协助'+person.name+' · ':''}}问膳知 AI · 语音与拍照 |
| src/Account.vue | 229 | button | 帮{{person.name}}切换到{{person.display==='senior'?'标准':'长辈'}}模式 |
| src/Account.vue | 233 | select | 舒适大字超大字 |
| src/Account.vue | 237 | button | 切换到{{senior?'标准':'长辈'}}模式 |
| src/Account.vue | 238 | select | 慢一些正常快一些 |
| src/Account.vue | 239 | a | 我的订单 |
| src/Account.vue | 239 | a | 我的三餐 |
| src/Account.vue | 240 | a | 我的身体情况 |
| src/Account.vue | 240 | a | 我的家人 |
| src/Account.vue | 246 | button | {{v.title}} · {{v.duration}} 秒 |
| src/Account.vue | 252 | a | 全部功能 |
| src/Account.vue | 254 | a | 健康服务 |
| src/Account.vue | 255 | a | {{label}} |
| src/views/FamilyAccess.vue | 24 | summary | 家人协助记录 |
| src/views/FamilyAccess.vue | 33 | button | {{name}} |
| src/views/AssistantPanel.vue | 207 | button | 打开问膳知 AI 助手 |
| src/views/AssistantPanel.vue | 219 | button | 清空对话 |
| src/views/AssistantPanel.vue | 220 | button | 关闭问膳知 |
| src/views/AssistantPanel.vue | 237 | button | {{ command ? (cite.kind === 'video' ? '视频' : cite.kind === 'article' ? '文章' : '菜品') : cite |
| src/views/AssistantPanel.vue | 247 | button | 朗读回答 |
| src/views/AssistantPanel.vue | 257 | button | {{ prompt.label }} |
| src/views/AssistantPanel.vue | 259 | button | {{ moreQuestions ? '返回常用操作' : '更多问题' }} |
| src/views/AssistantPanel.vue | 264 | button |  |
| src/views/AssistantPanel.vue | 268 | textarea | 输入问题 |
| src/views/AssistantPanel.vue | 270 | button | 发送问题 |
| src/views/SeniorAssistant.vue | 411 | button | {{data.rows?.find(r=>r.key==='lunch')?.order?'午餐已订好 · ':''}}继续准备两人晚饭 |
| src/views/SeniorAssistant.vue | 412 | button | {{data.family?person:tools.progress[0].name}} · 用餐协助{{tools.progress[0].status}} |
| src/views/SeniorAssistant.vue | 415 | button | 到时间了 · {{tools.current.text}} |
| src/views/SeniorAssistant.vue | 420 | button | 返回 |
| src/views/SeniorAssistant.vue | 422 | button | 切换大字 |
| src/views/SeniorAssistant.vue | 423 | button | 关闭问膳知 |
| src/views/SeniorAssistant.vue | 430 | button | {{i+1}} · {{job}} |
| src/views/SeniorAssistant.vue | 431 | button | 清空待办建议 |
| src/views/SeniorAssistant.vue | 439 | button | {{listening?'停止并核对':'点一下，直接说'}} |
| src/views/SeniorAssistant.vue | 443 | button | 取消录音 |
| src/views/SeniorAssistant.vue | 445 | button | 打字问 |
| src/views/SeniorAssistant.vue | 446 | button | 拍照问我 |
| src/views/SeniorAssistant.vue | 450 | button | {{pending.title}} · 继续办理 |
| src/views/SeniorAssistant.vue | 451 | button | 连续对话 |
| src/views/SeniorAssistant.vue | 452 | button | 今天吃什么？ |
| src/views/SeniorAssistant.vue | 453 | button | 我的饭订好了吗？ |
| src/views/SeniorAssistant.vue | 454 | button | 更多问题 |
| src/views/SeniorAssistant.vue | 459 | textarea | 输入问题 |
| src/views/SeniorAssistant.vue | 460 | button | 发送问题 |
| src/views/SeniorAssistant.vue | 464 | button | 问答记录 |
| src/views/SeniorAssistant.vue | 465 | button | 连续语音对话 |
| src/views/SeniorAssistant.vue | 466 | button | {{name}} |
| src/views/SeniorAssistant.vue | 470 | button | {{item}} |
| src/views/SeniorAssistant.vue | 482 | button | 确认{{answer.task.action}} |
| src/views/SeniorAssistant.vue | 483 | button | 核实结果 |
| src/views/SeniorAssistant.vue | 484 | button | 结束核对 |
| src/views/SeniorAssistant.vue | 485 | button | 收藏 |
| src/views/SeniorAssistant.vue | 485 | button | 换一篇 |
| src/views/SeniorAssistant.vue | 486 | button | 先不办 |
| src/views/SeniorAssistant.vue | 487 | button | 在对话里确认 |
| src/views/SeniorAssistant.vue | 488 | button | 核对这份餐 |
| src/views/SeniorAssistant.vue | 489 | button | 便宜一点 |
| src/views/SeniorAssistant.vue | 489 | button | 看看营养 |
| src/views/SeniorAssistant.vue | 490 | button | 核对提醒 |
| src/views/SeniorAssistant.vue | 491 | button | tools.start('kitchen'))">准备两人晚餐 |
| src/views/SeniorAssistant.vue | 492 | button | 退出对话，保留原安排 |
| src/views/SeniorAssistant.vue | 493 | button | 拍下冰箱食材 |
| src/views/SeniorAssistant.vue | 494 | button | 准备晚饭 |
| src/views/SeniorAssistant.vue | 495 | button | 去厨房看做法 |
| src/views/SeniorAssistant.vue | 496 | button | 核对三餐安排 |
| src/views/SeniorAssistant.vue | 497 | button | 结束连续语音 |
| src/views/SeniorAssistant.vue | 498 | button | {{answer.button}} |
| src/views/SeniorAssistant.vue | 499 | button | 撤销换菜 |
| src/views/SeniorAssistant.vue | 501 | button | {{reading?'停止':'听回答'}} |
| src/views/SeniorAssistant.vue | 502 | button | {{listening?'停止并核对':'接着说'}} |
| src/views/SeniorAssistant.vue | 504 | button | 继续打字问 |
| src/views/SeniorAssistant.vue | 506 | button | {{c.title}} |
| src/views/SeniorAssistant.vue | 515 | button | {{reading?'停止':'朗读'}} |
| src/views/SeniorAssistant.vue | 516 | button | {{c.title}} |
| src/views/SeniorAssistant.vue | 518 | button | 清空对话 |
| src/views/AssistantTools.vue | 375 | select | 早餐午餐晚餐 |
| src/views/AssistantTools.vue | 384 | input | item.servings |
| src/views/AssistantTools.vue | 386 | button | typeof x.servings!=='number'\|\|x.servings10)" @click="saveJournal(row)">保存{{row.label}} |
| src/views/AssistantTools.vue | 388 | button | 核对并记住口味 |
| src/views/AssistantTools.vue | 390 | button | 给餐厅反馈 |
| src/views/AssistantTools.vue | 391 | button | 请营养师复核 |
| src/views/AssistantTools.vue | 395 | button | 核对已有饮食记录 |
| src/views/AssistantTools.vue | 400 | input | draft.enabled |
| src/views/AssistantTools.vue | 401 | textarea | draft.preferences |
| src/views/AssistantTools.vue | 402 | input | draft.temporary |
| src/views/AssistantTools.vue | 403 | input | draft.until |
| src/views/AssistantTools.vue | 404 | input | draft.family_first |
| src/views/AssistantTools.vue | 405 | button | 确认保存 |
| src/views/AssistantTools.vue | 406 | button | 清除口味记忆 |
| src/views/AssistantTools.vue | 407 | button | 重新载入 |
| src/views/AssistantTools.vue | 412 | button | {{notes.desktop?'关闭桌面提醒':'开启 Windows 桌面提醒'}} |
| src/views/AssistantTools.vue | 414 | input | 买鸡蛋、准备午餐… |
| src/views/AssistantTools.vue | 416 | input | due |
| src/views/AssistantTools.vue | 417 | input | daily |
| src/views/AssistantTools.vue | 418 | button | 确认添加 |
| src/views/AssistantTools.vue | 422 | button | {{t.done?'恢复':'完成'}} |
| src/views/AssistantTools.vue | 423 | button | x!==t)})">移除 |
| src/views/AssistantTools.vue | 425 | button | 重新载入 |
| src/views/AssistantTools.vue | 430 | select | 营养师 |
| src/views/AssistantTools.vue | 434 | textarea | 咨询内容 |
| src/views/AssistantTools.vue | 435 | button | 核对并发送 |
| src/views/AssistantTools.vue | 451 | button | 受理请求 |
| src/views/AssistantTools.vue | 452 | button | 帮{{person.name}}安排三餐 |
| src/views/AssistantTools.vue | 453 | textarea | 给家人回复 |
| src/views/AssistantTools.vue | 454 | button | 确认回复 |
| src/views/AssistantTools.vue | 457 | input | institution |
| src/views/AssistantTools.vue | 460 | select | 选择家人 |
| src/views/AssistantTools.vue | 464 | button | 查看家人授权 |
| src/views/AssistantTools.vue | 465 | textarea | 留言内容 |
| src/views/AssistantTools.vue | 466 | button | 核对并发送 |
| src/views/AssistantTools.vue | 467 | button | 查看留言和回复 |
| src/views/AssistantTools.vue | 471 | select | 照片内容 |
| src/views/AssistantTools.vue | 475 | input | 拍照或选择图片 |
| src/views/AssistantTools.vue | 477 | button | 本地识别文字 |
| src/views/AssistantTools.vue | 478 | button | 本地识别食材 |
| src/views/AssistantTools.vue | 479 | button | 使用外部识别服务 |
| src/views/AssistantTools.vue | 481 | textarea | words |
| src/views/AssistantTools.vue | 483 | button | error=m})">读给我听 |
| src/views/AssistantTools.vue | 486 | button | error=m})">听配料核对结果 |
| src/views/AssistantTools.vue | 488 | button | 用这些食材找菜谱 |
| src/views/AssistantTools.vue | 489 | button | 核对饮食记录 |
| src/views/AssistantTools.vue | 490 | button | 请膳知解释 |
| src/views/AssistantTools.vue | 495 | button | 拍下冰箱食材 |
| src/views/AssistantTools.vue | 496 | button | 结束晚饭提醒 |
| src/views/AssistantTools.vue | 497 | input | 鸡蛋、白菜 |
| src/views/AssistantTools.vue | 498 | button | 查找家常菜谱 |
| src/views/AssistantTools.vue | 505 | button | 上一步 |
| src/views/AssistantTools.vue | 506 | button | 再说一遍 |
| src/views/AssistantTools.vue | 507 | button | 下一步 |
| src/views/AssistantTools.vue | 508 | button | {{handsFree?'停止连续语音':'开启连续语音'}} |
| src/views/AssistantTools.vue | 509 | button | 语音控制 |
| src/views/AssistantTools.vue | 513 | button | {{seconds?'取消计时':'知道了'}} |
| src/views/AssistantTools.vue | 516 | input | minutes |
| src/views/AssistantTools.vue | 517 | button | =1&&minutes确认开始计时 |
| src/views/AssistantTools.vue | 519 | input | count |
| src/views/AssistantTools.vue | 522 | button | 核对买菜清单 |
| src/views/AssistantTools.vue | 523 | button | 20" @click="rememberDish">记住这道菜 |
| src/views/AssistantTools.vue | 524 | button | 清除厨房记忆 |
| src/views/AssistantTools.vue | 526 | button | {{d.name}} |
| src/views/MealPlanner.vue | 110 | input | date |
| src/views/MealPlanner.vue | 111 | select | 天数 |
| src/views/MealPlanner.vue | 112 | input | 不限 |
| src/views/MealPlanner.vue | 113 | button | 重新搭配 |
| src/views/MealPlanner.vue | 117 | input | !r.status |
| src/views/MealPlanner.vue | 121 | button | 核实这一餐 |
| src/views/MealPlanner.vue | 123 | select | {{d.name}}{{menu?' · '+d.unit_price+'元':''}} |
| src/views/MealPlanner.vue | 131 | button | r.unknown)\|\|menu&&budget!==''&&total>Number(budget)" @click="submit"> 核对{{chosen.length}}餐 |
| src/views/WorkBrief.vue | 57 | button | 关闭 |
| src/views/WorkBrief.vue | 59 | select | 全部授权对象 {{p.name}} · {{p.institution}} |
| src/views/WorkBrief.vue | 64 | input | day |
| src/views/WorkBrief.vue | 67 | textarea | 请整理今天的待办事项 |
| src/views/WorkBrief.vue | 69 | button | 刷新 |
| src/views/WorkBrief.vue | 70 | button | 生成建议 |
| src/views/WorkBrief.vue | 78 | textarea | 回复咨询 |
| src/views/WorkBrief.vue | 80 | button | 受理 |
| src/views/WorkBrief.vue | 81 | button | 确认回复 |
| src/components/DailyNav.vue | 10 | button | {{name}} |
| src/views/Meals.vue | 350 | button | 重新核对 |
| src/views/Meals.vue | 351 | button | 查看最新安排 |
| src/views/Meals.vue | 353 | button | 听今日安排 |
| src/views/Meals.vue | 354 | button | {{alertMeal.text}} |
| src/views/Meals.vue | 356 | button | {{r.label}}{{status(r)}} |
| src/views/Meals.vue | 360 | button | 健康信息待审核 · 查看进度 |
| src/views/Meals.vue | 372 | button | {{i.eligible===false?'需重新核对：':''}}{{(i.dish\|\|i).name}} |
| src/views/Meals.vue | 379 | button | 修改饮食记录 |
| src/views/Meals.vue | 383 | button | {{f[0]}} |
| src/views/Meals.vue | 384 | button | 分别记录 |
| src/views/Meals.vue | 384 | button | 稍后再说 |
| src/views/Meals.vue | 386 | button | 记录吃了多少 |
| src/views/Meals.vue | 387 | button | {{served?.status==='delivering'?'查看配送':'查看订单'}} |
| src/views/Meals.vue | 388 | button | 去选餐 |
| src/views/Meals.vue | 389 | button | 修改这餐 |
| src/views/Meals.vue | 394 | button | 恢复选餐 |
| src/views/Meals.vue | 398 | button | 请家人帮我 |
| src/views/Meals.vue | 399 | button | 我想自己选 |
| src/views/Meals.vue | 404 | button | 保留原安排 |
| src/views/Meals.vue | 413 | button | 联系餐厅 |
| src/views/Meals.vue | 415 | a | {{person.restaurant}} |
| src/views/Meals.vue | 417 | button | 去选{{nextMeal.label}} |
| src/views/Meals.vue | 418 | button | 查看明天的餐食 |
| src/views/Meals.vue | 419 | button | 给机构留言 |
| src/views/Meals.vue | 425 | button | 安排明天{{s.tomorrow.label}} |
| src/views/Meals.vue | 426 | button | 查看明天的餐食 |
| src/views/Meals.vue | 429 | button | 请家人帮我 |
| src/views/Meals.vue | 430 | button | 我的订单 |
| src/views/Meals.vue | 433 | summary | 更多服务与设置 |
| src/views/Meals.vue | 435 | button | {{label(s.day)}} · 三餐日历 |
| src/views/Meals.vue | 436 | button | 提前安排三餐 |
| src/views/Meals.vue | 437 | button | 这顿我自己安排 |
| src/views/Meals.vue | 438 | button | {{menu?'自己做饭':'机构助餐'}} |
| src/views/Meals.vue | 439 | button | 送餐到家 |
| src/views/Meals.vue | 440 | button | 社区就餐 |
| src/views/Meals.vue | 441 | button | {{autoBrief?'关闭自动播报':'开启自动播报'}} |
| src/views/Meals.vue | 442 | button | 记一餐 |
| src/views/Meals.vue | 443 | button | 健康知识 |
| src/views/Meals.vue | 443 | button | 全部功能 |
| src/views/Meals.vue | 451 | button | {{label(s.day)}} |
| src/views/Meals.vue | 452 | button | {{s.bound?s.institution:'居家饮食'}} |
| src/views/Meals.vue | 453 | button | 全部功能 |
| src/views/Meals.vue | 456 | button | 前一天 |
| src/views/Meals.vue | 457 | input | 用餐日期 |
| src/views/Meals.vue | 458 | button | 后一天 |
| src/views/Meals.vue | 459 | button | 今天 |
| src/views/Meals.vue | 463 | button | 查看档案 |
| src/views/Meals.vue | 465 | button | {{s.featureDay!==s.day?label(s.featureDay):'今天'}} · {{s.mealLabel}}{{s.bound?'选餐':'搭配'}} |
| src/views/Meals.vue | 477 | button | feature.length" @click="turn++">换一组 |
| src/views/Meals.vue | 481 | button | {{s.bound?'院内选餐':'挑选菜谱'}} |
| src/views/Meals.vue | 482 | button | 看详情 |
| src/views/Meals.vue | 483 | button | 看明天 |
| src/views/Meals.vue | 488 | button | 看明天 |
| src/views/Meals.vue | 489 | button | {{d===s.today?'今天':label(d).slice(-1)}}{{Number(d.slice(-2))}} |
| src/views/Meals.vue | 490 | button | s.today" @click="show(records?'记一餐':'用餐安排',r.key)"> {{r.label}} 计划 · {{r.plan}} {{r.status |
| src/views/Meals.vue | 502 | button | 记一餐 |
| src/views/Meals.vue | 503 | button | {{home?'三餐日历':'订餐订单'}} |
| src/views/Meals.vue | 504 | button | 膳食计划 |
| src/views/Meals.vue | 509 | button | {{s.bound?'我的订单':'我的计划'}} |
| src/views/Meals.vue | 511 | button | 自己做饭 |
| src/views/Meals.vue | 512 | button | 送餐到家 |
| src/views/Meals.vue | 513 | button | 社区就餐 |
| src/views/Meals.vue | 515 | button | 明日选餐 |
| src/views/Meals.vue | 516 | button | 健康知识 |
| src/views/Meals.vue | 517 | button | 问膳知 AI |
| src/views/Meals.vue | 520 | button | 饮食安排 |
| src/views/Meals.vue | 521 | button | 订单进度 |
| src/views/Meals.vue | 522 | button | 健康服务 |
| src/views/Meals.vue | 523 | button | 关怀留言 |
| src/views/Meals.vue | 524 | button | 我的心愿 |
| src/views/Meals.vue | 526 | button | {{simple?'恢复完整首页':'简洁首页'}} |
| src/views/Meals.vue | 536 | button | {{r.label}} |
| src/views/Meals.vue | 537 | button | {{menu?'订餐订单':'膳食计划'}} |
| src/views/Meals.vue | 542 | button | 去选{{nextMeal.label}} |
| src/views/Meals.vue | 543 | button | 查看次日菜单 |
| src/views/Meals.vue | 545 | button | 选择机构与就餐方式 |
| src/views/Meals.vue | 547 | button | 整餐推荐 |
| src/views/Meals.vue | 548 | button | 自己选菜 |
| src/views/Meals.vue | 554 | input | 搜索菜谱 |
| src/views/Meals.vue | 554 | button | listen |
| src/views/Meals.vue | 557 | button | {{recommendedOnly?'查看全部菜品':'只看推荐'}} |
| src/views/Meals.vue | 559 | button | {{s.categories[c]\|\|c\|\|'全部'}} |
| src/views/Meals.vue | 562 | summary | 查看不适合的菜品及原因 |
| src/views/Meals.vue | 570 | button | 为您推荐 {{s.categories[d.category]}} {{d.name}} {{d.nutrition?.energy_kcal??'待核对'}} 千卡 {{menu |
| src/views/Meals.vue | 579 | button | =5&&!chosen.includes(d.id))" @click="toggle(d)">{{chosen.includes(d.id)?'已选 · 移除':'加入这餐'}} |
| src/views/Meals.vue | 585 | button | {{menu?'确认订餐':'保存计划'}} |
| src/views/Meals.vue | 590 | button | 关闭 |
| src/views/Meals.vue | 593 | button | {{row.status}} · {{row.order}} |
| src/views/Meals.vue | 594 | button | 计划 · {{row.plan}} |
| src/views/Meals.vue | 596 | button | 自己做饭 |
| src/views/Meals.vue | 597 | button | {{s.bound?'院内选餐':'机构菜单'}} |
| src/views/Meals.vue | 598 | button | 送餐到家 · 社区就餐 |
| src/views/Meals.vue | 600 | button | {{row.actual?'修改饮食记录':'记一餐'}} |
| src/views/Meals.vue | 602 | form | 实际吃了什么 · 份数 {{note}} 确认记录 =20" @click="items.push({name:'',servings:1})">添加食物 感受喜欢一般不喜欢 备注 |
| src/views/Meals.vue | 606 | button | 确认记录 |
| src/views/Meals.vue | 608 | input | 食物名称 |
| src/views/Meals.vue | 609 | input | 实际份数 |
| src/views/Meals.vue | 610 | button | 移除食物 |
| src/views/Meals.vue | 612 | button | =20" @click="items.push({name:'',servings:1})">添加食物 |
| src/views/Meals.vue | 613 | select | 喜欢一般不喜欢 |
| src/views/Meals.vue | 614 | input | note |
| src/views/Meals.vue | 626 | button | 查看最新安排 |
| src/views/Meals.vue | 628 | button | 核实提交结果 |
| src/views/Meals.vue | 629 | button | {{busy?'保存中':kind==='记一餐'?'保存实际饮食':menu?'提交订单':'确认保存'}} |
| src/views/MealDeck.vue | 296 | button | {{reading?'停止':'听一听'}} |
| src/views/MealDeck.vue | 297 | button | {{listening?'在听':'说一说'}} |
| src/views/MealDeck.vue | 302 | button | 1}" :aria-label="d.name+'详情'" @pointerdown="down" @pointerup="up" @pointercancel="start=nu |
| src/views/MealDeck.vue | 308 | button | 换 |
| src/views/MealDeck.vue | 313 | button | {{existing?'修改这餐':menu?'就吃这一份':'加入三餐计划'}}{{price}} |
| src/views/MealDeck.vue | 315 | button | 上一份 |
| src/views/MealDeck.vue | 316 | button | {{index===count-1?'回第一份':'换一份'}} |
| src/views/MealDeck.vue | 318 | button | 撤销 |
| src/views/MealDeck.vue | 319 | button | 查看做法 |
| src/views/MealDeck.vue | 321 | summary | 保留喜欢的菜 · 对比套餐 |
| src/views/MealDeck.vue | 322 | input | locked |
| src/views/MealDeck.vue | 323 | button | 仅换没勾选的菜 |
| src/views/MealDeck.vue | 324 | button | 记住这一份 |
| src/views/MealDeck.vue | 325 | button | {{v.names}} {{menu?v.price:''}} · 选这份 |
| src/views/MealDeck.vue | 328 | summary | 整餐营养 · {{totals.energy_kcal==null?'数据待补充':totals.energy_kcal+' 千卡'}} |
| src/views/MealDeck.vue | 335 | button | 自己选菜 |
| src/views/MealDeck.vue | 336 | button | 一步步选菜 |
| src/views/MealDeck.vue | 341 | button | 返回 |
| src/views/MealDeck.vue | 345 | button | 返回 |
| src/views/MealDeck.vue | 345 | button | 剩下帮我选 |
| src/views/MealDeck.vue | 346 | button | {{d.name}}{{d.unit_price}} 元 |
| src/views/MealDeck.vue | 351 | button | 关闭 |
| src/views/MealDeck.vue | 353 | button | {{d.name}}{{d.unit_price}} 元 |
| src/views/MealDeck.vue | 356 | button | 不换了 |
| src/views/FeatureIndex.vue | 44 | input | 搜索功能 |
| src/views/FeatureIndex.vue | 44 | button | 语音查找 |
| src/views/FeatureIndex.vue | 48 | a | {{item.label}}{{data.pending}} 条待处理 |
| src/views/FeatureIndex.vue | 50 | button | pins.includes(item.key) |
| src/views/FeatureIndex.vue | 53 | button | 显示全部 |
| src/views/Letters.vue | 34 | select | {{p.family_name}} · {{p.relationship}} |
| src/views/Letters.vue | 38 | form | 发送 刷新 |
| src/views/Letters.vue | 39 | textarea | text |
| src/views/Letters.vue | 40 | button | 发送 |
| src/views/Letters.vue | 41 | button | 刷新 |
| src/views/Letters.vue | 43 | a | 查看家人协助 |
| src/components/VideoPlayer.vue | 167 | button | 关闭小课堂 |
| src/components/VideoPlayer.vue | 170 | button | {{hearing?'正在听 · 停止':'语音控制'}} |
| src/components/VideoPlayer.vue | 173 | video |  |
| src/components/VideoPlayer.vue | 194 | button | 上一段 |
| src/components/VideoPlayer.vue | 195 | button |  |
| src/components/VideoPlayer.vue | 198 | button | 下一段 |
| src/components/VideoPlayer.vue | 199 | button |  |
| src/accountForms.js | 68 | button | × |
| src/accountForms.js | 73 | input | id="diningDate" type="date" value="${DINING.date}" |
| src/accountForms.js | 77 | a | 查看院内菜单 |
| src/accountForms.js | 79 | form | id="serviceForm" |
| src/accountForms.js | 79 | select | ${options.map(i=>` |
| src/accountForms.js | 79 | select | id="serviceMode" |
| src/accountForms.js | 79 | input | id="serviceAddress" maxlength="250" value="${esc(ctx.address\|\|'')}" placeholder="小区、楼栋、门牌号 |
| src/accountForms.js | 79 | input | id="serviceContact" maxlength="80" value="${esc(ctx.contact\|\|'')}" placeholder="方便配送人员联系" |
| src/accountForms.js | 79 | button | 保存用餐方式 |
| src/accountForms.js | 88 | a | 选择机构和就餐方式 → |
| src/accountForms.js | 88 | form | data-meal="${m.meal_type}" |
| src/accountForms.js | 88 | button | ${n} |
| src/accountForms.js | 88 | input | type="checkbox" name="dish" value="${d.id}" ${!m.open?'disabled':''} |
| src/accountForms.js | 88 | button | 确认${MEAL_CN[m.meal_type]}选餐 |
| src/accountForms.js | 88 | summary | 查看因饮食限制排除的菜品（${m.excluded.length}） |
| src/accountForms.js | 97 | button | 取消此餐 |
| src/accountForms.js | 97 | a | 去选择餐食 → |
| src/accountForms.js | 103 | input | ${esc(x.name)} |
| src/accountForms.js | 104 | form | id="healthForm" |
| src/accountForms.js | 104 | textarea | id="healthNote" maxlength="1000" placeholder="如既往反应、需核实的情况；不会直接删除已确认的限制" |
| src/accountForms.js | 104 | button | 提交专业核实 |
| src/accountForms.js | 108 | input | id="personalDay" type="date" value="${PERSONAL.day}" |
| src/accountForms.js | 116 | button | 查看详情 |
| src/accountForms.js | 116 | button | 加入${MEAL_CN[PERSONAL.meal]}计划 |
| src/accountForms.js | 117 | form | id="recipeSearch" class="personal-toolbar" |
| src/accountForms.js | 117 | input | id="recipeQuery" value="${esc(PERSONAL.query)}" placeholder="例如：粥、鸡肉" |
| src/accountForms.js | 117 | select | id="recipeCategory" |
| src/accountForms.js | 117 | input | id="recipeDate" type="date" value="${PERSONAL.day}" min="${dateKey()}" |
| src/accountForms.js | 117 | select | ${Object.entries(MEAL_CN).map(([v,n])=>` |
| src/accountForms.js | 117 | button | 查找食谱 |
| src/accountForms.js | 117 | button | ${esc(n)} |
| src/accountForms.js | 117 | button | 查看全部分类 |
| src/accountForms.js | 117 | summary | 查看因饮食限制排除的菜品（${data.excluded.length}） |
| src/accountForms.js | 129 | a | 挑选推荐食谱 |
| src/accountForms.js | 129 | button | 移除 |
| src/accountForms.js | 129 | button | 继续调整 |
| src/accountForms.js | 129 | button | 选择食谱 |
| src/accountForms.js | 135 | a | 查看机构订餐记录 |
| src/accountForms.js | 135 | button | dateKey()?'disabled':''}>修改饮食记录 |
| src/accountForms.js | 135 | button | dateKey()?'disabled':''}>记录这餐吃了什么 |
| src/accountForms.js | 136 | form | id="actualForm" |
| src/accountForms.js | 136 | textarea | ${esc(r?.items.map(i=>i.name).join('、')\|\|'')} |
| src/accountForms.js | 136 | select | id="actualFeeling" |
| src/accountForms.js | 136 | textarea | ${esc(r?.note\|\|'')} |
| src/accountForms.js | 136 | button | 保存实际饮食 |
| src/accountForms.js | 138 | a | 查看健康档案 → |
| src/accountForms.js | 138 | a | 查看院内菜单 → |
| src/accountForms.js | 138 | a | 查看机构助餐 → |
| src/accountForms.js | 138 | button | 退出登录 |
| src/accountForms.js | 143 | form | id="directorySearch" class="personal-toolbar" |
| src/accountForms.js | 143 | input | id="directoryQuery" value="${esc(INSTITUTIONS_UI.q)}" maxlength="100" placeholder="输入机构名称， |
| src/accountForms.js | 143 | select | id="directoryKind" |
| src/accountForms.js | 143 | button | 查询机构 |
| src/accountForms.js | 143 | button | 查看详情 |
| src/accountForms.js | 143 | button | 申请绑定 |
| src/accountForms.js | 143 | a | 选择助餐 → |
| src/accountForms.js | 143 | button | 查看全部机构 |
| src/accountForms.js | 143 | button | 刷新结果 |
| src/accountForms.js | 143 | button | 撤销申请 |
| src/accountForms.js | 154 | form | id="institutionBindForm" |
| src/accountForms.js | 154 | input | id="bindingResident" required maxlength="80" value="${esc(personalName())}" |
| src/accountForms.js | 154 | input | id="bindingContact" required maxlength="80" placeholder="本人或家属联系电话" |
| src/accountForms.js | 154 | textarea | id="bindingNote" maxlength="500" placeholder="入住楼栋、房间或供核实的入住信息" |
| src/accountForms.js | 154 | button | 提交绑定申请 |
| src/accountForms.js | 154 | a | 查看院内菜单 |
| src/accountForms.js | 154 | a | 选择助餐服务 |
| src/accountForms.js | 159 | a | ${'管理'} → |
| src/accountForms.js | 162 | button | 为这位家人提供协助 |
| src/accountForms.js | 162 | button | 解除授权 |
| src/accountForms.js | 162 | form | id="familyInviteForm" |
| src/accountForms.js | 162 | input | id="familyTarget" required maxlength="64" placeholder="填写本人使用的账号" |
| src/accountForms.js | 162 | select | id="familyRelation" |
| src/accountForms.js | 162 | button | 发送授权申请 |
| src/accountForms.js | 162 | a | 查看消息与授权申请 → |
| src/accountForms.js | 177 | select |  |
| src/accountForms.js | 178 | button | 同意授权 |
| src/accountForms.js | 179 | button | 拒绝申请 |
| src/accountForms.js | 181 | a | 查看关联与授权 |
| src/accountForms.js | 195 | button | 退出登录 |
| src/accountForms.js | 218 | a | 查看来源 ↗ |
| src/accountForms.js | 218 | button | ▷ 朗读 |
| src/accountForms.js | 218 | button | 停止 |
| src/accountForms.js | 219 | button | 查看详情 |
| src/accountForms.js | 219 | button | 取消${kind==='favorite'?'收藏':'点赞'} |
| src/accountForms.js | 219 | a | 去看看饮食知识 → |
| src/accountForms.js | 229 | a | ← 返回我的 |
| src/accountForms.js | 229 | button | ${active?'解除服务授权':'确认授权服务'} |

| 文件 | 行 | 业务路径前缀 |
| --- | --- | --- |
| src/views/FamilyAccess.vue | 8 | /family/connections |
| src/views/FamilyAccess.vue | 9 | /family/activity/ |
| src/views/FamilyAccess.vue | 17 | /family/scope/ |
| src/views/MealPlanner.vue | 35 | /dining/orders/ |
| src/views/MealPlanner.vue | 36 | /personal/plans/ |
| src/views/MealPlanner.vue | 37 | /dining/menus/ |
| src/views/MealPlanner.vue | 50 | /personal/recommendations/ |
| src/views/MealPlanner.vue | 93 | /dining/orders/ |
| src/views/MealPlanner.vue | 94 | /personal/plans/ |
| src/views/AssistantTools.vue | 149 | /personal/records/ |
| src/views/AssistantTools.vue | 150 | /dining/orders/ |
| src/views/AssistantTools.vue | 151 | /personal/plans/ |
| src/views/AssistantTools.vue | 166 | /personal/recommendations/ |
| src/views/AssistantTools.vue | 201 | /family/connections |
| src/views/AssistantTools.vue | 223 | /personal/records/ |
| src/views/AssistantTools.vue | 226 | /personal/records/ |
| src/views/AssistantTools.vue | 245 | /api/account/letters/ |
| src/views/AssistantTools.vue | 284 | /personal/recommendations/ |
| src/views/SeniorAssistant.vue | 385 | /api/account/companion/interpret/ |
| src/views/WorkBrief.vue | 12 | /api/account/companion/inbox/ |
| src/views/WorkBrief.vue | 30 | /api/account/companion/inbox |
| src/views/WorkBrief.vue | 32 | /nutrition/people |
| src/views/WorkBrief.vue | 35 | /api/account/companion/brief |
| src/views/Meals.vue | 72 | /dining/orders/ |
| src/views/Meals.vue | 158 | /personal/recommendations/ |
| src/views/Meals.vue | 314 | /personal/records/ |
| src/views/Meals.vue | 317 | /dining/orders/ |
| src/views/Meals.vue | 319 | /personal/plans/ |
| src/views/Letters.vue | 13 | /family/connections |
| src/Account.vue | 53 | /family/display/ |
| src/Account.vue | 102 | /api/account/classroom |
| src/Account.vue | 141 | /auth/me |
| src/Account.vue | 142 | /auth/login |
| src/Account.vue | 165 | /api/account/classroom |
| src/accountForms.js | 76 | /dining/institutions |
| src/accountForms.js | 84 | /dining/preferences/ |
| src/accountForms.js | 87 | /dining/menus/ |
| src/accountForms.js | 93 | /dining/orders/ |
| src/accountForms.js | 96 | /dining/orders/ |
| src/accountForms.js | 98 | /dining/orders/ |
| src/accountForms.js | 102 | /dining/health/ |
| src/accountForms.js | 102 | /dict/allergen |
| src/accountForms.js | 102 | /dict/restriction |
| src/accountForms.js | 102 | /dining/profile/ |
| src/accountForms.js | 105 | /dining/health/ |
| src/accountForms.js | 113 | /personal/recommendations/ |
| src/accountForms.js | 124 | /personal/plans/ |
| src/accountForms.js | 124 | /personal/plans/ |
| src/accountForms.js | 128 | /personal/plans/ |
| src/accountForms.js | 131 | /personal/plans/ |
| src/accountForms.js | 131 | /personal/plans/ |
| src/accountForms.js | 134 | /personal/records/ |
| src/accountForms.js | 136 | /personal/records/ |
| src/accountForms.js | 138 | /dining/profile/ |
| src/accountForms.js | 141 | /institutions/directory |
| src/accountForms.js | 141 | /institutions/binding-requests/ |
| src/accountForms.js | 150 | /institutions/binding-requests/ |
| src/accountForms.js | 153 | /institutions/directory/ |
| src/accountForms.js | 155 | /institutions/binding-requests/ |
| src/accountForms.js | 159 | /family/connections |
| src/accountForms.js | 161 | /family/connections |
| src/accountForms.js | 163 | /family/invitations |
| src/accountForms.js | 168 | /family/connections/ |
| src/accountForms.js | 171 | /family/messages |
| src/accountForms.js | 188 | /family/invitations/ |
| src/accountForms.js | 198 | /library/marks |
| src/accountForms.js | 199 | /library/marks/ |
| src/accountForms.js | 207 | /dishes/ |
| src/accountForms.js | 218 | /library/articles |
| src/accountForms.js | 219 | /library/marks/ |
| src/accountForms.js | 226 | /library/marks |
| src/accountForms.js | 226 | /library/marks/ |
| src/accountForms.js | 229 | /nutrition/directory |
| src/accountForms.js | 229 | /nutrition/services/ |
| src/accountForms.js | 229 | /nutrition/services/ |
| src/accountForms.js | 258 | /personal/plans/ |
| src/accountForms.js | 259 | /dining/orders/ |
| src/accountForms.js | 260 | /personal/records/ |
| src/accountForms.js | 261 | /dining/menus/ |
| src/accountForms.js | 262 | /personal/recommendations/ |
| src/accountForms.js | 263 | /personal/intake/ |
| src/accountForms.js | 275 | /dining/menus/ |
| src/accountForms.js | 302 | /dining/orders/ |
| src/accountForms.js | 303 | /personal/plans/ |
| src/accountForms.js | 304 | /dining/menus/ |
| src/accountForms.js | 313 | /personal/recommendations/ |
| src/accountForms.js | 334 | /dining/people |
| src/accountForms.js | 334 | /governance/categories |
| src/accountForms.js | 334 | /family/messages |
| src/accountForms.js | 374 | /api/account/classroom |
| src/accountForms.js | 381 | /dining/orders/ |
| src/accountForms.js | 468 | /api/account/ask/ |
| src/accountForms.js | 469 | /api/account/ask/ |
| src/accountForms.js | 470 | /api/account/ask/ |
| src/lib/voiceTasks.js | 22 | /dining/assistant/ |
| src/lib/voiceTasks.js | 44 | /personal/plans/ |
| src/lib/voiceTasks.js | 44 | /dining/menus/ |
| src/lib/voiceTasks.js | 54 | /personal/recommendations/ |
| src/lib/voiceTasks.js | 146 | /dining/menus/ |
| src/lib/voiceTasks.js | 192 | /personal/plans/ |
| src/lib/voiceTasks.js | 223 | /dining/assistant/ |
| src/lib/serviceTasks.js | 25 | /family/messages |
| src/lib/serviceTasks.js | 39 | /nutrition/directory |
| src/lib/serviceTasks.js | 51 | /institutions/directory |
| src/lib/serviceTasks.js | 61 | /family/connections |
| src/lib/serviceTasks.js | 73 | /dining/orders/ |
| src/lib/serviceTasks.js | 73 | /personal/plans/ |
| src/lib/serviceTasks.js | 73 | /api/account/companion/notes/ |
| src/lib/serviceTasks.js | 103 | /family/connections |
| src/lib/serviceTasks.js | 108 | /dining/institutions |
| src/lib/serviceTasks.js | 113 | /dining/context/ |
| src/lib/serviceTasks.js | 119 | /api/account/letters/ |
| src/lib/serviceTasks.js | 136 | /family/connections |
| src/lib/serviceTasks.js | 152 | /dining/orders/ |
| src/lib/serviceTasks.js | 160 | /library/articles |
| src/lib/serviceTasks.js | 173 | /library/marks |
| src/lib/serviceTasks.js | 183 | /personal/recommendations/ |
| src/lib/serviceTasks.js | 215 | /family/invitations/ |
| src/lib/serviceTasks.js | 222 | /family/connections |
| src/lib/serviceTasks.js | 225 | /family/scope/ |
| src/lib/serviceTasks.js | 226 | /family/connections/ |
| src/lib/serviceTasks.js | 234 | /dining/context/ |
| src/lib/serviceTasks.js | 238 | /library/marks/ |
| src/lib/serviceTasks.js | 251 | /family/messages |
| src/lib/serviceTasks.js | 263 | /family/connections |
| src/lib/serviceTasks.js | 279 | /library/marks |
| src/lib/assistantActions.js | 41 | /family/messages |
| src/lib/assistantActions.js | 45 | /dining/health/ |
| src/lib/assistantActions.js | 50 | /api/account/companion/notes/ |
| src/lib/mealQuestions.js | 51 | /personal/recommendations/ |
| src/lib/mealQuestions.js | 98 | /dining/orders/ |
| src/lib/mealQuestions.js | 99 | /personal/plans/ |
| src/lib/mealQuestions.js | 100 | /personal/records/ |
| src/lib/mealQuestions.js | 101 | /dining/menus/ |
| src/lib/mealQuestions.js | 143 | /personal/intake/ |
| src/lib/mealQuestions.js | 151 | /dining/people |
| src/lib/mealQuestions.js | 168 | /personal/records/ |
| src/lib/mealQuestions.js | 185 | /personal/intake/ |
