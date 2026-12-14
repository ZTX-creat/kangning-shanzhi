# 参考项目与采用边界

本项目是面向养老机构场景的独立实现。下列高星开源项目用于业务建模、算法参考或素材来源；除明确标注的素材外，**没有复制其源代码**。各项目的许可证以其仓库为准。

## 业务与数据模型

- [HealthGuard](https://github.com/yihaoBeta/HealthGuard)（仓库未声明许可证）：健康知识、养生菜谱、收藏/历史的信息架构参考。我们只借鉴“分类内容 + 收藏/历史 + 详情页”的产品组织方式，未复制其 Android/Java 代码、截图、图片或天狗云数据；本项目使用 Vue/FastAPI 重新实现，并增加审核、来源、有效期与菜谱安全校验。HealthGuard 的药品速查模块未采用。
- [elderdiet-app](https://github.com/dreamingwill/elderdiet-app)（仓库未声明许可证）：AI 对话、档案上下文、私密家庭关怀的产品思路参考。我们未复制其 Java/Expo 代码、图片或数据；本项目只借鉴“对话 + 档案 + 家庭关怀”的交互，并用确定性安全引擎、已审核内容和角色隔离重新实现，不采用公开分享墙、点赞排行或 LLM 直接生成整份膳食计划。
- [Mealie](https://github.com/mealie-recipes/mealie)（AGPL-3.0）：菜谱、餐单、膳食计划、家庭共享的组织方式。我们借鉴“菜谱—餐单—计划”分层和家庭协作的概念，未复制代码或数据。
- [Tandoor Recipes](https://github.com/TandoorRecipes/recipes)（AGPL-3.0）：食谱、采购、餐单排程。我们借鉴“计划—采购—份数”的拆解方式，用于配餐端分层汇总。
- [Grocy](https://github.com/grocy/grocy)（MIT）：库存、数量单位、最低库存与采购。我们借鉴“按份数/类型分层、库存缺口提示”的概念。
- [Open Food Facts](https://github.com/openfoodfacts/openfoodfacts-server)（ODbL）：食品营养字段与过敏原标注的公共数据模型。我们只参考字段组织，不复制其数据；本演示的营养值为估算。
- [HowToCook](https://github.com/Anduin2017/HowToCook)（Unlicense）：开放中文菜谱与菜品照片。菜品图片的具体来源和许可见 `docs/photos.md`。

## 算法参考

- [implicit](https://github.com/benfred/implicit)（MIT）：ALS、BPR 等隐式反馈推荐算法。我们的 ALS/BPR 用 NumPy/SciPy 独立实现，未调用该库。
- [Microsoft Recommenders](https://github.com/microsoft/recommenders)（MIT）：推荐系统评测、NCF/NeuMF 结构、数据处理与指标口径参考。我们的 NCF 同样为独立 NumPy 实现，按本项目的数据划分与候选集评测。
- Food.com 公开数据：仅用于离线预训练/冷启动基线；不是养老机构数据，不能用于宣称机构接受度或健康效果。

## 标准与临床参考

- [IDDSI](https://iddsi.org/)：国际吞咽障碍饮食标准化框架，用于质地等级（7 普食 / 6 软食 / 5 细碎 / 4 糊化 / 3 流食等）的展示与讨论；本项目不是 IDDSI 官方产品，质地等级需机构按标准验证。
- 国家卫健委老龄健康司老年健康教育系列科普视频：生产环境可接入的权威存量视频来源；本演示的小课堂为本地分镜，不是官方视频。
- 中国老年人膳食指南、肌少症与营养不良筛查相关共识：用于营养目标和风险提示的业务背景；本演示不提供临床诊断。

## 运行时与界面

- [FastAPI](https://github.com/fastapi/fastapi)（MIT）、[Vue](https://github.com/vuejs/core)（MIT）、[Vite](https://github.com/vitejs/vite)（MIT）、[lucide](https://github.com/lucide-icons/lucide)（ISC）为运行时/构建/图标基础。

## 采用边界

1. **AGPL 项目只借鉴业务概念**：没有复制 Mealie/Tandoor 的代码、数据库结构或前端资源。
2. **开源算法为参考实现**：ALS/BPR/NCF 的公式和常见默认值来自公开论文/社区实践；本项目代码独立编写，便于审计和替换。
3. **素材许可单独记录**：HowToCook/ Wikimedia 图片的许可与新增菜品复用说明在 `docs/photos.md`；如再分发，请保留原许可与署名。
4. **不把公开数据当临床证据**：Food.com 只用于离线评测；机构上线前必须在真实供餐、授权反馈和营养师审核下重新验证。
5. **大模型交互层**：方案允许用大模型理解老人语音、调用封装查询、转述理由；当前演示使用确定性的中文意图解析与模板化解释，避免让模型直接生成临床判定。接入大模型时应保留“只理解/查询/转述、不生成安全结论”的边界。
6. **无许可证项目不复用**：HealthGuard 未声明许可证，本项目不复制其代码/素材/内容；仅参考信息架构，且不实现其药品速查、广告和移动网络设置。
