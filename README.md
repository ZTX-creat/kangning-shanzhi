# 膳知 · 康宁颐养院智慧膳食与照护协同

[![CI](https://github.com/ZTX-creat/kangning-shanzhi/actions/workflows/ci.yml/badge.svg)](https://github.com/ZTX-creat/kangning-shanzhi/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-2f6b4f)](https://www.python.org/)
[![Vue 3](https://img.shields.io/badge/vue-3.5-42b883)](https://vuejs.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-2f6b4f)](LICENSE)

面向养老机构与家庭日常膳食服务的本地演示系统：以**临床安全为底线、老人自主意愿为优先、照护协同为支撑**，把“推荐什么菜”推进到“老人能不能安全吃到、吃对”。

v2.0.0 起默认入口为账号登录：个人用户安排三餐、记录实际饮食、按项授权家人协助，并按需选择送餐到家或社区就餐；供餐机构、营养师、管理员使用各自工作台。原六角色演示外壳仍然保留，用 `SHANZHI_ACCOUNT_PORTAL=0` 启动。产品设计见 [docs/user-v2.0-plan.md](docs/user-v2.0-plan.md)，变更与验证记录见 [docs/audit.md](docs/audit.md)。

默认账号入口：

| 入口 | 核心能力 |
| --- | --- |
| 个人端（长者 / 家属） | 首次进入选择标准 / 长辈模式；长辈模式支持一餐一屏大图选餐、图片换菜、换一份、语音听读、一步步选菜、超大字与快捷问膳知；居家 / 院内首页与简洁首页、自动定位下一可订日；三餐计划与实际饮食记录；院内选餐的推荐理由与「只看推荐」筛选；菜谱与菜谱详情；健康知识、小课堂；家人协助与三级授权（日常关注 / 辅助管理 / 代为选餐）、家人协助记录与消息授权；送餐 / 社区助餐与取餐码；关怀留言与心愿；问膳知支持语音 / 打字 / 拍照，可查餐价与截止时间、换菜、记饮食、口味记忆、提醒与买菜清单、提前安排多餐、家庭厨房、请家人和营养师帮助；AI 7.0 支持核对后真实办理订餐 / 改餐 / 退餐、未来三天批量订餐、多件事拆分与续办、页面朗读 / 安全点击 / 有限填写，以及家人授权、营养师授权、绑定申请、特殊配餐留言和健康补充等服务任务，并在办理后回查结果；营养师服务与机构绑定；可分组、置顶、搜索和语音查找的全部功能入口 |
| 养老院 / 供餐机构端 | 机构入驻申请；菜品、每日菜单、订单与供餐统计；养老院另有高级护理与特殊配餐、特殊餐双标签、未选餐与配餐核对、住户心愿回复、营养师关联；工作台提供「问膳知 AI」供餐安排助手 |
| 营养师端 | 营养师注册；服务用户授权；健康补充审核；菜品信息核对；菜单适配评估（整餐营养分析与每日目标对照）；知识与小课堂；「问膳知 AI」工作助手（工作摘要、服务咨询收件箱与回复） |
| 管理端 | 平台概览；账号与角色；营养师资质与机构入驻审核；机构管理与绑定申请；分类、内容治理与操作日志；「问膳知 AI」平台运营助手 |

> 长者首次登录先选择「长辈模式 · 大图选餐」或「标准模式 · 完整首页」，之后可在「我的」切换；家人授权分为日常关注、辅助管理、代为选餐三级，本人在「消息与授权」确认权限级别并可随时调整。个人端「问膳知」支持语音、打字与拍照；照片结果只提供候选食材或文字，过敏原、质地与治疗饮食仍由安全规则判定并由本人核对；实际办理先核对、再确认、后回查，核对结果约 3 分钟内有效。

演示角色切换入口（`SHANZHI_ACCOUNT_PORTAL=0`）保留六个角色工作台：

| 角色 | 核心能力 |
| --- | --- |
| 长者端 | 完全自主 / 半自主 / 代选分层；大图菜单；语音搜索“想吃什么”；AI 问菜单/安全/知识；想吃但被排除时发起加菜请求；餐后反馈；小课堂；健康知识、菜谱百科、收藏/历史；私密关怀留言 |
| 家属端 | 查看长者餐单与照护记录；AI 问菜单/安全/知识；私密关怀留言；提交“老人爱吃什么”进入护理审核；不直接下单 |
| 护理端 | 八维评估档案；逐道查看排除原因；陪同/代选并记录意愿来源；未选餐看板与告警；截止后配餐调整；弹性配额确认；视频/文章推送；AI 交班查询；私密关怀回复 |
| 配餐端 | 菜单发布前适配标注与高风险警告；加菜请求处理；特殊餐独立流程与双标签扫码核对；按餐食类型分层汇总份数与库存；出餐/配送状态 |
| 营养师端 | 营养缺口分析；菜单覆盖与配餐备注；营养相近替代规则审核；治疗饮食弹性配额；重点长者档案复核；知识/菜谱审核 |
| 管理端 | 安全/业务 KPI；推荐治理与模型切换；ALS/BPR/NCF 离线实验；配额与菜单参数；官方内容导入、来源/审核/过期治理；审核日志 |

## 功能展示

> 以下 86 张截图来自本地演示环境；姓名、订单与业务数据均为虚构示例。

### 账号入口与个人端

| 登录入口 | 机构入驻申请 |
| --- | --- |
| ![登录入口](docs/screenshots/account-login.png) | ![机构入驻申请](docs/screenshots/account-supplier-apply.png) |

| 营养师注册申请 | 个人首页 · 居家饮食 |
| --- | --- |
| ![营养师注册申请](docs/screenshots/account-nutrition-apply.png) | ![个人首页](docs/screenshots/account-home-desktop.png) |

| 首次进入 · 选择使用方式 | 长辈模式 · 一餐一屏选餐 |
| --- | --- |
| ![首次进入选择使用方式](docs/screenshots/account-mode-choose.png) | ![长辈模式一餐一屏选餐](docs/screenshots/account-senior-home.png) |

| 长辈模式 · 问膳知语音与拍照 | 家属协助视图 · 手机 |
| --- | --- |
| ![长辈模式问膳知语音与拍照](docs/screenshots/account-senior-assistant.png) | ![家属协助视图](docs/screenshots/account-assist-mobile.png) |

| 家人能帮我做什么 · 三级授权 | 消息与授权 · 确认家人权限 |
| --- | --- |
| ![家人能帮我做什么](docs/screenshots/account-family.png) | ![消息与授权](docs/screenshots/account-family-messages.png) |

| 绑定养老院首页 · 自动推荐下一可订日 | 简洁首页模式 |
| --- | --- |
| ![绑定养老院首页](docs/screenshots/account-home-bound.png) | ![简洁首页模式](docs/screenshots/account-home-simple.png) |

| 三餐日历与计划 | 实际饮食记录 |
| --- | --- |
| ![三餐日历与计划](docs/screenshots/account-calendar.png) | ![实际饮食记录](docs/screenshots/account-records.png) |

| 我的膳食计划 | 分类菜谱 |
| --- | --- |
| ![我的膳食计划](docs/screenshots/account-plans.png) | ![分类菜谱](docs/screenshots/account-recipes.png) |

| 菜谱详情、收藏 / 点赞与限制核对 | 院内选餐 · 智能推荐与推荐理由 |
| --- | --- |
| ![菜谱详情](docs/screenshots/account-recipe-detail.png) | ![院内选餐](docs/screenshots/account-menu.png) |

| 院内推荐 · 只看推荐 | 机构助餐与就餐方式选择 |
| --- | --- |
| ![院内推荐只看推荐](docs/screenshots/account-menu-recommended.png) | ![机构助餐选择](docs/screenshots/account-service.png) |

| 助餐订单、送餐进度与取餐码 | 健康档案、过敏与禁忌补充 |
| --- | --- |
| ![助餐订单](docs/screenshots/account-orders.png) | ![健康档案](docs/screenshots/account-health.png) |

| 饮食知识 | 饮食小课堂 |
| --- | --- |
| ![饮食知识](docs/screenshots/account-knowledge.png) | ![饮食小课堂](docs/screenshots/account-lessons.png) |

| 问膳知 AI 安全问答 | 关怀留言 |
| --- | --- |
| ![问膳知 AI](docs/screenshots/account-ai.png) | ![关怀留言](docs/screenshots/account-care.png) |

| 我的心愿与院方回复 | 营养师服务授权 |
| --- | --- |
| ![我的心愿](docs/screenshots/account-wish.png) | ![营养师服务](docs/screenshots/account-nutrition-services.png) |

| 机构查询与绑定 | 全部功能 · 分组、置顶与搜索 |
| --- | --- |
| ![机构查询与绑定](docs/screenshots/account-institutions.png) | ![全部功能](docs/screenshots/account-all.png) |

| 全部功能 · 搜索「订餐」 |
| --- |
| ![全部功能搜索](docs/screenshots/account-all-search.png) |

### 问膳知 · 语音与生活工具

> 账号端「问膳知」采用语音优先入口，也支持打字、连续语音和拍照；工具覆盖口味记忆、提醒与买菜清单、提前安排多餐、家庭厨房、请人帮忙和营养师咨询。照片识别只给出候选食材或文字，需本人核对，不替代过敏原、质地或营养判断；本地识别模型文件说明见 [models/README.md](models/README.md)。

| 问膳知 · 工具入口 | 问膳知 · 拍照识别食材 |
| --- | --- |
| ![问膳知工具入口](docs/screenshots/account-assistant-tools.png) | ![问膳知拍照识别食材](docs/screenshots/account-assistant-photo.png) |

| 问膳知 · 记住口味 | 问膳知 · 提醒与买菜清单 |
| --- | --- |
| ![问膳知口味记忆](docs/screenshots/account-assistant-memory.png) | ![问膳知提醒与买菜清单](docs/screenshots/account-assistant-tasks.png) |

| 问膳知 · 提前安排三餐 | 问膳知 · 家庭厨房 |
| --- | --- |
| ![问膳知提前安排三餐](docs/screenshots/account-meal-planner.png) | ![问膳知家庭厨房](docs/screenshots/account-assistant-kitchen.png) |

### 问膳知 · AI 7.0 核对、办理与回查

> AI 7.0 把「问」推进到可核对、可办理、可回查：订餐 / 改餐 / 退餐先生成带有效期的核对结果，本人确认后执行并回查订单；多日批量逐餐办理，多件事先拆开选择，页面助手只做朗读、滚动、安全按钮和有限填写，服务请求保留本人确认。已验证范围与尚未覆盖的真实手机、方言、系统推送等边界见 [AI 7.0 验收记录](docs/ai7-coverage.md)；老人端静态控件与业务调用清单见 [老人端静态检查清单](docs/ai7-inventory.md)。

| 订餐核对 | 已核实订单 |
| --- | --- |
| ![问膳知订餐核对](docs/screenshots/account-assistant-review.png) | ![问膳知已核实订单](docs/screenshots/account-assistant-verified.png) |

| 三天批量核对 | 逐餐办理结果 |
| --- | --- |
| ![问膳知三天批量核对](docs/screenshots/account-assistant-batch.png) | ![问膳知逐餐办理结果](docs/screenshots/account-assistant-batch-result.png) |

| 多件事拆分 | 页面助手 |
| --- | --- |
| ![问膳知多件事拆分](docs/screenshots/account-assistant-queue.png) | ![问膳知页面助手](docs/screenshots/account-assistant-guide.png) |

| 服务请求核对 |
| --- |
| ![问膳知服务请求核对](docs/screenshots/account-assistant-service.png) |

### 养老院 / 供餐机构端

| 今日供餐工作台 · 订单、餐次与菜品需求 | 管理菜品 |
| --- | --- |
| ![今日供餐工作台](docs/screenshots/supplier-workbench.png) | ![管理菜品](docs/screenshots/supplier-products.png) |

| 发布每日菜单 | 处理订单 · 接单、备餐、出餐、取餐核销 |
| --- | --- |
| ![发布每日菜单](docs/screenshots/supplier-menu.png) | ![处理订单](docs/screenshots/supplier-orders.png) |

| 高级护理与特殊配餐 · 特殊餐筛选 | 特殊餐双标签打印与核对 |
| --- | --- |
| ![高级护理与特殊配餐](docs/screenshots/supplier-care-special.png) | ![特殊餐双标签](docs/screenshots/supplier-special-labels.png) |

| 未选餐看板 | 配餐核对 · 午餐订单与餐食要求 |
| --- | --- |
| ![未选餐看板](docs/screenshots/supplier-ward.png) | ![配餐核对](docs/screenshots/supplier-ward-orders.png) |

| 住户心愿与回复 | 营养师关联确认 |
| --- | --- |
| ![住户心愿](docs/screenshots/supplier-wishes.png) | ![营养师关联](docs/screenshots/supplier-nutrition-link.png) |

### 营养师端

| 专业服务工作台 | 服务用户 |
| --- | --- |
| ![营养师工作台](docs/screenshots/nutrition-workbench.png) | ![服务用户](docs/screenshots/nutrition-people.png) |

| 健康补充审核 | 菜品信息核对 |
| --- | --- |
| ![健康补充审核](docs/screenshots/nutrition-submissions.png) | ![菜品信息核对](docs/screenshots/nutrition-dishes.png) |

| 菜单适配评估 · 整餐营养分析（实际饮食与计划） | 菜单适配评估 · 整餐营养分析（已订餐食与计划） |
| --- | --- |
| ![整餐营养分析 · 实际饮食与计划](docs/screenshots/nutrition-assessment.png) | ![整餐营养分析 · 已订餐食与计划](docs/screenshots/nutrition-assessment-orders.png) |

| 饮食知识与小课堂 | 养老院服务关系 |
| --- | --- |
| ![饮食知识与小课堂](docs/screenshots/nutrition-content.png) | ![养老院服务关系](docs/screenshots/nutrition-institutions.png) |

### 管理端

| 平台概览 | 账号与角色 |
| --- | --- |
| ![平台概览](docs/screenshots/admin-overview.png) | ![账号与角色](docs/screenshots/admin-users.png) |

| 营养师资质审核 | 机构入驻审核 |
| --- | --- |
| ![营养师资质审核](docs/screenshots/admin-nutrition.png) | ![机构入驻审核](docs/screenshots/admin-suppliers.png) |

| 机构管理 | 绑定申请审核 |
| --- | --- |
| ![机构管理](docs/screenshots/admin-institutions.png) | ![绑定申请审核](docs/screenshots/admin-bindings.png) |

| 内容审核与违规处理 | 操作日志 |
| --- | --- |
| ![内容审核与违规处理](docs/screenshots/admin-content.png) | ![操作日志](docs/screenshots/admin-logs.png) |

### 问膳知 · 工作助手（供餐机构 / 营养师 / 管理员）

> 三个工作台右上角的「问膳知 AI」入口会先读取当前日期、授权服务对象与实时统计，再生成工作摘要；管理员、供餐机构可继续生成工作建议，营养师还可在此查看并回复服务咨询。

| 供餐机构 · 供餐安排 | 营养师 · 营养工作与咨询 |
| --- | --- |
| ![供餐机构工作助手](docs/screenshots/supplier-assistant.png) | ![营养师工作助手](docs/screenshots/nutrition-assistant.png) |

| 管理员 · 平台运营 |
| --- |
| ![管理员工作助手](docs/screenshots/admin-assistant.png) |

### 院内六角色演示模式（`SHANZHI_ACCOUNT_PORTAL=0`）

默认账号入口下的养老院端已整合护理、特殊配餐与心愿处理；这里保留原六角色演示外壳的界面。

| 居家膳食首页 · 手机 | 居家膳食首页 · 桌面 |
| --- | --- |
| ![居家膳食首页手机](docs/screenshots/daily-home-mobile.png) | ![居家膳食首页桌面](docs/screenshots/daily-home-desktop.png) |

| 长者端 · 能力分层与完整菜单 | 护理端 · 未选餐与协同看板 |
| --- | --- |
| ![长者选餐](docs/screenshots/elder-menu.png) | ![护理总览](docs/screenshots/care-overview.png) |

| 配餐端 · 份数与库存分层 | 管理端 · ALS / BPR / NCF 离线实验与安全审计 |
| --- | --- |
| ![配餐汇总](docs/screenshots/kitchen-demand.png) | ![算法实验](docs/screenshots/experiment.png) |

| 健康知识与菜谱 | 护理端 · 健康教育推送 |
| --- | --- |
| ![健康知识](docs/screenshots/health-knowledge.png) | ![护理教育](docs/screenshots/care-education.png) |

| 菜谱详情与安全校验 | 管理端 · 内容审核与违规处理 |
| --- | --- |
| ![菜谱详情](docs/screenshots/health-recipe.jpg) | ![内容治理](docs/screenshots/content-governance.png) |

| 问膳知 AI 菜单与安全问答 | 私密关怀留言 |
| --- | --- |
| ![AI 助手](docs/screenshots/assistant.jpg) | ![私密留言](docs/screenshots/care-messages.png) |

| 管理端 · 官方内容受控导入 |
| --- |
| ![官方内容受控导入](docs/screenshots/content-import.jpg) |

## 快速启动

需要 Python 3.10+、Node.js 20+。在项目根目录运行：

```powershell
git clone https://github.com/ZTX-creat/kangning-shanzhi.git
cd kangning-shanzhi
python -m pip install -r requirements.txt
npm install
npm run build
.\start.cmd
```

访问 <http://127.0.0.1:8060>（如果 8060 已被旧进程占用，启动器会自动选择 8061、8062… 并在终端打印实际地址）。SQLite 默认写入 `data/kangning.sqlite3`；可用环境变量 `KANGNING_DB` 指向隔离数据库。

首次启动默认进入账号登录页，可使用以下演示账号：

| 账号 | 密码 | 身份 |
| --- | --- | --- |
| zhang | 123456 | 长者（张阿姨） |
| wang | 123456 | 长者（王伯伯） |
| admin | admin123 | 系统管理员 |

完整演示账号（含机构、营养师、家属与批量院内用户）及跨角色演示说明见 [docs/demo-accounts.md](docs/demo-accounts.md)。该清单对应作者本地演示数据库；仓库不包含该数据库，克隆后默认只初始化基础种子账号（`admin`、`nurse01`、`cater01`、`zhang`、`wang`），机构、营养师等账号可通过注册审核流程创建。

供餐机构在登录页点「机构入驻」、营养师点「营养师注册」提交申请，由管理员在管理端审核。`data/`、`dist/`、`.tmp/`、`.env`、旧原型 `yishan/` 与设计工作目录 `codex006/` 均不入库；账号、密码与默认 JWT 密钥仅用于本地演示。

### DeepSeek AI 配置

```powershell
Copy-Item .env.example .env
notepad .env
# 填入 DEEPSEEK_API_KEY=sk-...
```

或 `setx DEEPSEEK_API_KEY "sk-..."` 后重启。没有 Key 时自动进入确定性演示模式，菜单/安全/知识查询仍可使用；Key 只放服务端 `.env`/环境变量，不写入仓库或前端。详见 [docs/assistant.md](docs/assistant.md)。

### 图片识别与提醒

账号端「问膳知」的拍照入口有三条路径：Windows 本机系统 OCR（食品标签、菜单、通知等文字，不需要大模型）；本地食材候选模型（将 `models/food-clip.onnx` 与 `models/tokenizer.json` 放入本地后可用；模型文件较大，不随仓库分发，见 [models/README.md](models/README.md)）；或在 `.env` 配置 `VISION_BASE_URL` / `VISION_API_KEY` / `VISION_MODEL` 使用 OpenAI 兼容的外部图片识别服务（HTTPS）。照片只在本次识别时使用，不写入业务数据库；识别结果必须由本人核对，不能替代过敏原、质地或营养判断。

提醒功能读取账号库中的口味记忆与任务清单，页面打开时可显示；开启 Windows 桌面提醒后，服务运行期间即使关闭网页也可由本机通知提醒，仅供本人在运行服务的 Windows 本机使用，不发送短信、微信或电话。

### 运行参数

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `KANGNING_DB` | `data/kangning.sqlite3` | 主 SQLite 数据库；账号与旧数据同库 |
| `SHANZHI_ACCOUNT_PORTAL` | `1` | `1` 为账号登录入口；`0` 为六角色演示外壳（旧版 `/api/state`、`/api/daily` 等接口只在 `0` 下开放） |
| `YISHAN_JWT_SECRET` | 本地演示默认值 | JWT 签名密钥；非本地演示必须替换，默认值见 `backend/accounts/config.py` |
| `DEEPSEEK_API_KEY` / `DEEPSEEK_BASE_URL` / `DEEPSEEK_MODEL` | 空 / `https://api.deepseek.com` / `deepseek-chat` | AI 助手，详见 [docs/assistant.md](docs/assistant.md) |
| `VISION_BASE_URL` / `VISION_API_KEY` / `VISION_MODEL` | 空 | 可选的 OpenAI 兼容图片识别服务；用户明确选择“外部识别”后才发送压缩后的照片 |

`DEEPSEEK_*` 与 `VISION_*` 可由 `.env` 读取；`KANGNING_DB`、`SHANZHI_ACCOUNT_PORTAL`、`YISHAN_JWT_SECRET` 从进程环境变量读取（`start.ps1` 会设置 `KANGNING_DB`）。如果本机存在旧原型数据库 `yishan/var/yishan.db`，账号模式首次启动会先备份到 `data/backups/` 再合并旧库；旧原型目录不入库。

> Windows 提示“在此系统上禁止运行脚本”时，这是 PowerShell 执行策略限制，不是项目错误。请使用 `start.cmd`（推荐，双击或 `cmd /c start.cmd`），或执行 `powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1`。`npm.ps1` 同样受该策略影响，构建时请使用 `npm.cmd run build`。
>
> 如果旧演示服务仍占用 8060，新启动器会自动换端口；也可以关闭旧终端或结束旧 uvicorn 进程后再用 8060。

### Windows 命令写法对照

PowerShell 中 `cd` 是 `Set-Location` 的别名，**不支持 cmd 的 `/d` 参数**。下面两种方式都可以：

```powershell
# PowerShell（注意没有 /d）
cd kangning-shanzhi
.\start.cmd
```

```cmd
:: cmd.exe
cd /d kangning-shanzhi
start.cmd
```

如果 PowerShell 提示无法加载 `start.ps1`，优先用 `start.cmd`；它不需要修改执行策略。

开发模式：

```powershell
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8060
npm run dev
```

## 演示路径

### 账号入口（默认）

1. 用 `zhang / 123456` 登录：首次进入先选择「长辈模式 · 大图选餐」或「标准模式 · 完整首页」（之后可在「我的」切换）。首页可查看今日三餐与下一步；长辈模式在首页展示一餐一屏推荐，支持听一听、说一说、换一份、换菜、一步步选菜、整餐营养核对和快捷问膳知；标准模式可安排膳食计划、记录实际饮食；在「菜谱 / 健康」查看菜谱与已审核知识；在「家人」邀请家人、调整三级权限并查看家人协助记录，在「消息与授权」确认权限级别；在机构助餐中选择送餐到家或社区就餐并查看订单进度。
2. 用 `admin / admin123` 登录：审核机构入驻与营养师注册申请，查看机构、绑定申请、内容治理与操作日志。
3. 登录页可自助注册供餐机构 / 营养师账号；演示数据与角色权限均为虚构示例和本地演示实现。
4. 「全部功能」支持分组、置顶、按关键词与语音查找；院内选餐可点「只看推荐」查看推荐理由；绑定养老院的首页会自动展示下一可订餐日的院内推荐；营养师端「菜单适配评估」会汇总实际饮食、订餐和计划的整餐营养，并与每日目标对照。
5. 个人端「问膳知」支持点按说话、连续语音、打字和拍照；「更多问题」进入口味记忆、提醒与买菜清单、家庭厨房、提前安排三餐、请人帮忙和营养师咨询。供餐机构、营养师和管理员工作台右上角提供「问膳知 AI」工作助手，营养师可在其中回复服务咨询。照片识别只提供候选食材或文字，需本人核对；本地模型说明见 [models/README.md](models/README.md)。
6. 「问膳知」支持核对后办理：例如说“帮我订明天午饭”，核对菜品、金额与地点后确认订餐，完成后会回查订单；说“帮我订未来三天的饭”可逐餐核对批量办理；说“这里能做什么”进入页面助手。订餐 / 改餐 / 退餐、批量、提醒、记录、页面助手和服务请求的实际验证范围与未覆盖边界见 [AI 7.0 验收记录](docs/ai7-coverage.md)；所有实际办理都保留“先不办”，核对结果 3 分钟内有效。

### 演示角色切换模式（`SHANZHI_ACCOUNT_PORTAL=0`）

首页即居家膳食首页：

- 点「切换演示身份」选择居家 / 院内身份；在「今日三餐」安排计划、记录实际饮食；在「全部功能」打开健康知识、养生菜谱、小课堂、关怀留言、心愿等；在「家人」页添加家人、处理协助申请并按项授权；「机构助餐」可模拟社区就餐 / 送餐到家并生成取餐码，再由配餐端推进进度与核验取餐。
- 点「明日院内选餐」进入院内服务后可切换护理、配餐、营养师、管理端角色，继续以下院内演示路径。

以下为院内六角色工作台演示路径：

1. **长者端**默认王秀兰（完全自主、低盐）。查看明日午餐 15 道菜，每道标注“适合您 / 需调整口味或份量 / 需护理确认配额 / 不适合”；点“搜索菜品或营养需求”，输入“想补维生素”体验四步营养翻译；输入“想吃饺子”体验第三档加菜请求；输入“想吃红烧肉”体验质地/口味调整。打开「健康」查看已审核知识、按分类筛选、收藏文章；在「养生菜谱」点“我能吃吗”查看安全校验，或提交加菜请求。点右下角「问膳知」问“明天有什么适合我的菜”“我对鱼过敏能吃清蒸鱼吗”；在「关怀留言」给护理留一句私密关心。
2. **护理端**切换李建国（半自主）或赵淑芬（代选）；查看八维档案、逐道排除原因、未选餐看板、待确认陪同选餐；对今天晚餐（已截止）发起配餐调整；在「健康教育」把已审核文章推给当前长者并查看已读状态；在「关怀留言」回复家属。
3. **配餐端**体验菜单发布预览（高风险警告与放行理由）、加菜请求回复、特殊餐双标签扫码（先输错再输对）、份数/库存汇总。
4. **营养师端**查看菜单营养来源、创建营养缺口备注、审核替代规则；在「内容库」审核/下线健康知识，或导入官方链接生成待审核草稿。
5. **管理端**查看安全指标（硬约束违反=0）、推荐治理、ALS/BPR/NCF 实验、内容来源/官方导入与审核、全量审计日志。

账号登录与角色切换均不是生产身份认证；所有姓名、菜谱、营养值、过敏原、订单和视频分镜均为示例或估算。

## 安全架构

推荐链路严格分层，协同过滤**不能**越过安全边界：

```
八维档案/医嘱/过敏/宗教禁忌
        ↓  硬约束过滤（fail-closed）
每位长者“可食菜品集合”
        ↓  护理干预（代选/特殊餐/截止后调整）
待推荐或已确认列表
        ↓  协同过滤排序（仅完全自主、证据≥5、护理未代选）
合规候选集内的推荐顺序
        ↓  语音/大模型交互层（理解、查询、转述；写操作先核对、确认、回查）
```

- **硬约束零容忍**：过敏原、宗教/民族禁忌、管饲、与质地等级冲突的菜品绝不进入排序；数据缺失时按“排除”处理。
- **质地替代**：吞咽/咀嚼受限时可选择软食、细碎、糊化、流食，并记录 IDDSI 等级；安全改良不会隐藏菜品，而是给出替代或加菜请求。
- **弹性配额**：仅对营养师预设的治疗饮食限制开放，例如糖尿病长者每周一次中高升糖菜品；必须由护理确认并记录，不能绕过过敏/吞咽/禁忌。
- **特殊餐独立**：软食、糊化、流食、糖尿病餐、低嘌呤餐、肠内营养不经推荐算法，由护理下医嘱；配餐端双标签（姓名 + 饮食类型码）扫码核对，失败记录为差错。
- **截止后协同**：截止后不可直接改单，由护理发起调整，配餐端即时返回库存/排程影响；接受后写入餐单并留审计。
- **算法评测**：Food.com 只做离线预训练/冷启动基线；机构安全审计单独记录硬约束违反=0，不使用公开数据宣称养老场景效果。
- **AI 办理边界**：模型不能直接下单或改单；AI 7.0 的订餐/改餐/退餐、提醒、记录和服务请求先由服务端重新核对并签发约 3 分钟有效的确认凭据，本人或获授权人明确确认后才执行，执行后回查；结果不确定时停止自动提交，只提示核对。页面助手只做读取、滚动、安全按钮和有限填写，敏感提交仍由本人完成。

## 项目结构

```
backend/
  app.py           FastAPI 路由与请求模型（账号/演示入口切换）
  service.py       角色化状态、下单/代选/协同/特殊餐/KPI 业务
  safety.py        八维硬约束、菜单审计、搜索三档、营养翻译
  recommender.py   合规候选集内的 ItemCF/UserCF/混合排序
  domain.py        菜品库、质地/饮食/禁忌标准、餐次与配额目标
  storage.py       SQLite JSON 文档存储
  seed.py          13 位示例长者、菜单、订单、反馈、请求、审计
  content.py       饮食小课堂分镜库与误区推送
  health_content.py  已审核知识文章、菜谱做法/质地变体、来源登记
  content_service.py 角色化内容状态、收藏/历史/推送、审核
  web_import.py     官方域名白名单、HTTPS 抓取、摘要/摘录草稿、防 SSRF
  assistant.py      DeepSeek 网关、角色化上下文、安全前置/后置、AI 历史
  companion.py      账号端问膳知工具：口味记忆、提醒、照片识别、咨询与工作摘要
  meal_alerts.py    任务、供餐和选餐截止的本机定时检查与通知
  food_photo.py     本地食材候选模型加载与校验
  photo_reader.py / ReadPhoto.cs  Windows 本机文字识别（WinRT OCR）
  care_messages.py  私密关怀留言与未读状态
  audit.py         院区安全候选集审计（写入实验报告）
  experiment.py    Food.com ALS/BPR/NCF/ItemCF/UserCF/Popular 评测
  daily.py         居家三餐计划/实际记录/家人授权/助餐进度
  unified.py       账号模式与 AI/私密留言/护理看板/旧库迁移的整合路由
  accounts/        账号、JWT、机构、供餐、营养师、家属与管理端（SQLAlchemy）
  accounts/demo_week.py  本地演示数据刷新（8 天菜单、演示用户、订单与营养授权）
  accounts/services/meal_analysis.py  整餐营养分析（实际饮食、订餐、计划与每日目标）
src/
  main.ts          按 /api/health 选择账号入口或演示入口
  Account.vue      默认账号入口：登录/注册与个人端
  accountForms.js  个人端页面（三餐、菜谱、家人、健康、机构等）
  senior.css       长辈模式大字号、底部导航与触控样式
  management.js / nutrition.js / supplier.js  管理端 / 营养师端 / 机构端
  App.vue          六角色演示外壳（`SHANZHI_ACCOUNT_PORTAL=0`）
  views/           Personal / Daily / Meals / MealDeck / FamilyAccess / SeniorAssistant / AssistantTools /
                   MealPlanner / WorkBrief / Letters / HealthHub / Assistant / Care / Kitchen / Governance 等
  components/      DailyNav、DishCard、TrayPanel、SupplyDesk、Sheet、VideoPlayer、TrendChart
  lib/             API、格式化、语音、daily 数据类型、问膳知意图与办理（mealQuestions / companionDay /
                   assistantActions / voiceTasks / serviceTasks / pageGuide）
models/
  README.md        本地食材识别模型的文件名、大小、SHA-256 校验与未入库说明
docs/
  user-v2.0-plan.md  用户端 v2.0 改版方案
  demo-accounts.md  本地演示账号与跨角色演示说明
  experiment.md    模型协议、指标、公平性与局限
  photos.md        菜品图片来源与新增菜品图片复用说明
  contract.md      API/状态契约
  content.md       知识/菜谱/收藏/内容治理与角色可见性
  assistant.md     问膳知、DeepSeek 配置、账号端工具、安全边界、API 与测试
  ai7-coverage.md  AI 7.0 验收记录、证据与未覆盖边界
  ai7-inventory.md 老人端控件与业务调用静态清单
  clinical-boundaries.md  临床边界与上线清单
  references.md    参考的高星开源项目与采用边界
  screenshots/     各角色主要功能截图（见上方“功能展示”）
tests/
  test_api.py      角色权限、下单/代选/调整/特殊餐/搜索/配额/发布
  test_daily.py    居家计划/订单/记录、供货、授权与复核、居家 AI 历史
  test_content.py  知识可见性、菜谱安全、收藏/历史/推送、审核权限
  test_assistant.py AI 降级/安全拦截/DeepSeek mock、私密留言权限
  test_web_import.py 官方域名/SSRF、导入草稿、重复链接、发布权限
  test_safety.py   硬约束、菜单审计、营养翻译、标签码
  test_recommender.py  安全候选内排序、冷启动/代选/停用/规则
  test_audit.py    院区安全审计与报告一致性
  test_experiment.py   BPR/NCF/ALS 可复现性与报告核对
  browser.mjs      演示外壳的 Playwright 验收
  account.mjs / care.mjs / shanzhi.mjs  账号端人工验收脚本（需本地账号清单）
  meal-flow.mjs    推荐理由、整餐营养分析与订单履约端到端验收（需本地账号清单）
  assistant_intents.mjs  问膳知常见餐食问法、提醒与敏感语句拦截验收
  voice_tasks.mjs  AI 7.0 批量、换菜、提醒、过期、权限与失败回查验收
  assistant_inventory.mjs  老人端控件与业务调用清单同步检查
  senior.mjs / meal-deck.mjs  长辈模式、问膳知 AI 7.0 与一餐一屏选餐的 Playwright 验收
  senior_flow.py   三级家属授权、AI 7.0 核对/过期/并发、家属协助与营养分析验收
  senior_live.py / senior_live.mjs  长辈模式在线流程验收（临时演示库 + 浏览器）
```

## 检查

```powershell
npm run check
npm run build
$env:TEMP = "$PWD\.tmp"; $env:TMP = "$PWD\.tmp"
python -B -m unittest discover -s tests -p "test_*.py" -v
node tests/browser.mjs
node tests/assistant_intents.mjs
node tests/voice_tasks.mjs
node tests/assistant_inventory.mjs
```

浏览器测试使用本机 Chrome/Edge、Playwright 和独立临时数据库；需要可写临时目录。若在受限沙箱中运行，需允许 Playwright 启动浏览器子进程。

长辈模式与一餐一屏的补充验收（构建前端后直接运行；会使用本机 Chrome）：

```powershell
node tests/senior.mjs dist
node tests/meal-deck.mjs dist

# 三级家属授权、问膳知偏好/提醒与并发订餐（在演示库副本上运行）
$env:PYTHONPATH = "$PWD"
python -B tests/senior_flow.py data\kangning.sqlite3
```

`node tests/assistant_intents.mjs` 不依赖浏览器，覆盖 576 种查三餐、金额、截止时间、取餐码、口述饮食问法与敏感/含糊语句拦截；`node tests/voice_tasks.mjs` 覆盖预算、跨日期、换菜、提醒解析、对象/过期校验、批量部分失败与只读回查；`node tests/assistant_inventory.mjs` 校验老人端控件/业务调用清单与 `docs/ai7-inventory.md` 同步（`--update` 可重建清单）。`tests/senior.mjs` 与 `tests/meal-deck.mjs` 不启动后端，而是对最新构建的页面做 320 / 390 / 1280 宽度的交互与无溢出验收，覆盖问膳知语音、拍照、提醒、口味记忆、提前安排三餐、家庭厨房、真实办理和批量核对等交互。`tests/senior_flow.py` 直接复制演示库到临时目录，校验助手偏好、提醒计算、家属协助、服务咨询、价格变化、核对过期/重复确认与并发订餐。`tests/senior_live.py` 与 `tests/senior_live.mjs` 可进一步用临时演示库启动服务验证在线流程：例如 `python -B tests/senior_live.py data\kangning.sqlite3 node`，运行前需确保 `dist` 是最新构建；其覆盖边界见 [docs/ai7-coverage.md](docs/ai7-coverage.md)。

对应的 npm 脚本为 `npm run test:api` 与 `npm run test:ui`。账号端的 `tests/account.mjs`、`tests/care.mjs`、`tests/shanzhi.mjs` 是针对独立测试库（默认 `http://127.0.0.1:8197`）的人工脚本，需要传入本地账号清单文件（不入库）并自行启动服务；`node tests/browser.mjs` 会自动使用隔离数据库并覆盖演示入口流程。

账号端新增的 `tests/meal-flow.mjs` 同样使用独立测试库（默认 `http://127.0.0.1:8197`）和本地账号清单，清单需要包含 `养老院用户`、`康宁颐养院`、`陈营养师` 三类标签；它覆盖健康补充审核、推荐理由、订餐与履约、整餐营养分析、实际饮食记录以及「全部功能」搜索和「只看推荐」界面。运行前需要已补齐未来菜单的演示数据。

演示数据刷新（仅修改本机 `data/` 下的本地演示库）：

```powershell
python -m backend.accounts.demo_week
```

该脚本补齐未来 8 天菜单、示例居家 / 院内用户、膳食计划、饮食记录、演示订单与营养授权；它依赖已准备好的演示机构与营养师账号（`kangning`、`nuanxin`、`yingyang02-04` 等），不会为全新克隆创建基础账号。全新克隆可先通过「机构入驻 / 营养师注册」和管理端审核创建演示机构、营养师，再使用基础种子账号。

离线实验（需要自行准备 Food.com CSV；运行 Web 服务不需要）：

```powershell
python -m pip install -r requirements-experiment.txt
python -m backend.experiment --data "<path-to-foodcom-data>"
python -m backend.audit --report backend/experiment_report.json
```

Food.com 数据不随仓库分发；只需准备 `RAW_interactions.csv`、`RAW_recipes.csv`、`PP_recipes.csv`、`interactions_train.csv`、`interactions_test.csv` 等文件。公开数据只用于离线预训练/冷启动基线，不能用于养老场景效果宣称。

## 数据与边界

- 菜品照片来自 Wikimedia Commons / HowToCook 等开放素材；新增菜品使用同类照片的派生裁切图，详见 `docs/photos.md`。
- 营养值、质地等级、疾病饮食分类、过敏原、清真/素食约束均为演示估算；**不能作为临床处方**。
- 账号、JWT、机构/家属授权、订单与审核是本地演示实现，默认 JWT 密钥与演示密码必须替换；没有真实短信/微信推送、医疗设备或生产级审计；演示角色切换仅用于演示。
- 仓库不包含 `data/`、`.env`、`dist/`、`.tmp/`、`models/` 中的模型权重、`yishan/`、`codex006/` 等本地数据与工作产物；克隆后由种子数据初始化。`models/README.md` 记录可选本地食材模型的文件名与校验值。
- 小课堂为本地分镜演示，默认不依赖外网视频；生产可替换为权威存量视频或院内实拍，并沿用同一触发元数据。
- 健康知识与菜谱为演示科普/做法示意；只展示已审核且未过期内容，来源、审核人和有效期可在管理端查看。**不提供药品速查、条码扫描或用药建议。**
- AI 只根据服务端给定的档案/菜单/安全/已审核内容回答，不自由联网、不自由调用工具、不改医嘱；模型输出会经过过敏原/排除菜品/用药/空回答后置检查。
- 问膳知的真实写操作（订餐 / 改餐 / 退餐、批量、提醒、记录、服务请求等）必须先由服务端重新核对并生成约 3 分钟有效的确认凭据，本人或获授权人明确确认后才执行，执行后回查订单 / 记录 / 列表。结果不确定或部分失败时进入待核实，只允许回查，不自动重试或宣称全部成功。
- 页面助手只读取当前页面、滚动、聚焦安全按钮和填写允许的字段，敏感提交仍由本人完成；小课堂视频的语音控制只影响播放/切换，不替代内容复核。
- 「问膳知」拍照识别只输出候选食材或文字，不给出过敏原、质地或营养结论；结果需用户核对后才会进入后续操作。本地食材模型权重不入库，未安装时会提示手动输入；可由本人明确选择配置的外部图片识别服务处理。照片不写入业务数据库。
- 口味记忆、任务、买菜清单、提醒与服务咨询保存在账号库；Windows 桌面提醒仅在本人账号、运行服务的 Windows 本机且主动开启后生效，不发送短信、微信或电话。
- 工作助手只读取当前账号权限范围内的实时统计；只有用户输入问题并点击“生成建议”时才将统计与问题提交给 DeepSeek，请勿填写个人资料。
- 官方链接导入只抓取摘要/短摘录和原文链接，不复制全文；只允许白名单官方域名，导入后一律进入待审核草稿，审核前老人不可见。
- 如果官方链接提示“解析到非公网地址”，是本机 DNS/加速器把域名映射到保留地址；请换正常网络/可信 DNS 重试，不要关闭 SSRF 校验。
- 上线前必须由营养师、护理、配餐、感染控制和法务逐项复核，并完成真实身份认证、数据治理、临床验证、过敏原交叉污染控制和应急流程。

## 参考的开源项目

本项目的业务模型借鉴了以下高星开源项目的成熟做法，**没有复制其代码**；许可证与采用边界见 `docs/references.md`：

- [Mealie](https://github.com/mealie-recipes/mealie) / [Tandoor Recipes](https://github.com/TandoorRecipes/recipes)：菜谱、餐单、膳食计划的数据组织；
- [Grocy](https://github.com/grocy/grocy)：库存、份数、采购的单位与分层思路；
- [HowToCook](https://github.com/Anduin2017/HowToCook)：开放菜谱与菜品照片素材；
- [implicit](https://github.com/benfred/implicit) / [Microsoft Recommenders](https://github.com/microsoft/recommenders)：ALS/BPR/NCF 的算法与评测参考（本项目用 NumPy/SciPy 独立实现）；
- [IDDSI](https://iddsi.org/)：吞咽质地分级参考；
- [HealthGuard](https://github.com/yihaoBeta/HealthGuard)：健康知识/养生菜谱/收藏历史的信息架构参考；该仓库未声明许可证，本项目未复制其代码、图片或数据，且不采用其 Android/天狗云架构；
- [elderdiet-app](https://github.com/dreamingwill/elderdiet-app)：AI 对话、档案上下文、私密家庭关怀的产品思路参考；该仓库未声明许可证，本项目未复制其 Java/Expo 代码，且不采用其公开分享墙、用药或 LLM 直接生成整份膳食计划的做法；
- [FastAPI](https://github.com/fastapi/fastapi)、[Vue](https://github.com/vuejs/core)、[lucide](https://github.com/lucide-icons/lucide)：运行时与界面基础。

## 版本记录与已知边界

- **v2.0.0**：默认账号入口与居家/院内膳食协同；家人协助与按项授权、送餐/社区助餐与取餐码、机构与营养师注册审核、管理端。设计与验证见 [docs/user-v2.0-plan.md](docs/user-v2.0-plan.md) 与 [docs/audit.md](docs/audit.md)。
- **v1.3.0 / v1.2.0 / v1.1.0**：官方健康内容受控导入、DeepSeek AI 助手与私密关怀留言、健康知识/菜谱库/内容治理。
- **2026-12-15**：居家首页增加「简洁首页」切换、院内推荐自动定位下一可订日、推荐理由与「只看推荐」筛选；「全部功能」支持分组搜索；营养师端增加整餐营养分析与每日目标对照；新增 `demo_week` 演示数据刷新脚本和 `meal-flow.mjs` 端到端验收；README 补充各角色主要功能截图。
- **2026-12-16**：新增首次进入的标准 / 长辈模式选择与长辈模式（一餐一屏大图选餐、图片换菜、换一份、语音听读与语音换菜、一步步选菜、问膳知快捷操作与快捷记录）；「全部功能」支持置顶与语音查找；家人授权增加日常关注 / 辅助管理 / 代为选餐三级和协助记录，并可在确认申请时选择权限；订餐与计划增加预期版本并发校验，特殊餐或暂停供餐订单不可直接退餐，快速记录支持「没有吃」并在营养分析中排除；新增 `senior_flow.py`、`senior.mjs`、`meal-deck.mjs` 等验收脚本，README 补充相关截图。
- **2026-12-16 · 问膳知升级**：账号端「问膳知」改为语音优先的全屏助手，新增连续语音、打字与拍照、查餐价/截止时间、换菜、口述记饮食、口味记忆、提醒与买菜清单、提前安排多餐、家庭厨房、请家人与营养师咨询、超大字与朗读控制；支持普通生活问题且与餐食安全上下文隔离。管理员、供餐机构、营养师工作台增加实时统计与建议的「问膳知 AI」工作助手，营养师可回复服务咨询；订餐提交增加价格与机构预期校验、自动核对最新订单与选项；新增 `assistant_intents.mjs` 等验收。
- **2026-12-17 · AI 7.0 核对与办理**：问膳知新增带约 3 分钟有效期的核对—确认—回查流程，支持订餐 / 改餐 / 退餐、未来三天批量订餐、提醒 / 饮食记录 / 收藏等真实办理且结果可回查；新增多件事拆分与续办、页面朗读与安全点击/有限填写、家属授权/营养师授权/绑定申请/特殊配餐留言/健康补充等服务任务；小课堂视频支持语音播放控制；新增 `voice_tasks.mjs`、`assistant_inventory.mjs` 与 AI 7.0 验收记录、老人端静态检查清单。
- 基线版本存在实验模型覆盖不足、测试临时目录权限失败、长者端缺少搜索三档/视频/配额、护理与配餐协同流程缺失等问题。本版本已补齐上述能力；详细变更和验证结果见 `docs/audit.md`。

## 许可证与致谢

- 代码采用 [MIT License](LICENSE)。
- `backend/accounts/` 与部分前端工作台脚本移植自本地的“颐膳 YiShan”原型（MIT），版权与许可全文见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 菜品照片、参考标准和其他第三方素材不适用 MIT：来源、署名、许可与新增菜品派生关系见 [docs/photos.md](docs/photos.md) 与 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 业务模型与算法参考了 Mealie、Tandoor Recipes、Grocy、HowToCook、implicit、Microsoft Recommenders、IDDSI 等开源项目/标准，采用边界见 [docs/references.md](docs/references.md)。
- 安全报告方式见 [SECURITY.md](SECURITY.md)，贡献指南见 [CONTRIBUTING.md](CONTRIBUTING.md)。
