# Streamlit Cloud 部署清单

请一次性把下列文件上传到 GitHub 仓库根目录，不要只替换 `web_calc.py`：

- `web_calc.py`：Streamlit Cloud 入口
- `calculator_core.py`：公式解析、安全校验与智能修复
- `handwriting_core.py`：受限 LaTeX 转换和识别结果结构
- `handwriting_component.py`：浏览器手写画板、图片预处理和 Texo 推理
- `advanced_tools.py`：不等式、多项式、几何、金融和程序员计算核心
- `engagement_core.py`：任务中心、闯关评分、成就和进度导入导出核心
- `extended_tools.py`：学习实验室、生活规划、程序员增强和化学轻工具核心
- `beginner_tools.py`：新手工具与中文任务搜索
- `ui_components.py`：公式编辑器、手写入口、快捷键盘和历史记录
- `tool_pages.py`：函数、统计、复数、数学应用、金融、单位和物理页面
- `units_core.py`：单位换算核心
- `physics_core.py`：物理公式与计算核心
- `requirements.txt`：固定 Python 依赖版本
- `LICENSE`：AGPL-3.0 完整许可证
- `THIRD_PARTY_NOTICES.md`：Texo、Transformers.js 和 ONNX Runtime 声明

`SimHei.ttf` 和模型权重都不是必需文件，不要上传。字体自动使用云端已有字体；手写模型由用户浏览器首次使用时按固定版本下载并缓存。

## Streamlit Cloud 设置

1. Repository 选择当前 GitHub 仓库。
2. Branch 选择 `main`。
3. Main file path 填写 `web_calc.py`。
4. 多文件更新必须放在同一次 Git 提交中，避免新旧模块混用。
5. 部署后若仍显示旧错误，进入 **Manage app** 并执行 **Reboot app**。

## 发布前检查

- 普通公式输入、中文全角符号修复和历史记录正常。
- 展开“手写或拍照识别公式”，确认画板、撤销、橡皮擦、裁边、旋转和图片选择可用。
- 首次识别显示模型下载进度；失败时普通键盘输入仍可使用。
- 识别结果必须点击“使用此公式”才会写入输入框；非法结果的按钮必须禁用。
- 检查中学数学应用、生活金融和程序员工具的所有子页面。
- 检查任务中心、学习实验室、生活规划、程序员增强和化学轻工具。
- 导出一份进度 JSON，再上传恢复一次；损坏 JSON 应显示中文错误而不是页面崩溃。
- 在 375px 手机宽度下确认无横向滚动，挂件不遮挡主要按钮。
- 确认 GitHub 仓库的许可证已从旧许可证替换为 AGPL-3.0。
