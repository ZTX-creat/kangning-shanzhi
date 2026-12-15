# 贡献指南

欢迎提交问题、改进建议和代码。由于本项目涉及养老机构膳食安全，涉及临床规则、过敏原、质地等级、治疗饮食或特殊餐流程的改动需要额外谨慎。

## 开发环境

```bash
python -m pip install -r requirements-experiment.txt
npm install
npm run check
npm run build
python -B -m unittest discover -s tests -p "test_*.py" -v
```

浏览器验收需要本机 Chrome/Edge：

```bash
node tests/browser.mjs
```

## 提交前检查

- 不提交 `data/`、`dist/`、`.tmp/`、`.env`、`node_modules/`、`yishan/`、`codex006/` 或任何真实机构/长者数据；账号清单、截图等本地测试产物也不要入库；
- 涉及安全过滤的改动必须补充 `tests/test_safety.py` 或 `tests/test_api.py` 的回归用例；
- 涉及 AI 助手、提示词、上下文或私密留言的改动必须补充 `tests/test_assistant.py`，并验证急症/用药/过敏/越权拦截；
- 涉及模型/候选集/指标的改动必须同步 `docs/experiment.md` 与 `backend/experiment_report.json`；
- 涉及照片、视频或开源项目的改动必须更新 `docs/photos.md` 或 `docs/references.md`；
- 不要用公开数据宣称临床效果；所有演示数据必须明确标注为非真实数据。

## Pull Request

请说明：变更目的、影响的角色/流程、安全边界、已运行的测试。临床、食品安全、隐私或授权相关改动建议附上营养师/护理人员的复核意见。
