# Research Group Meeting Report Skill

> **西北工业大学 + 新加坡国立大学 软件缺陷检测组会** 会议总结报告自动化编写 Skill

![命苦组会秘书](assets/mingku-banner.jpg)

> *每周四下午 4 点开完组会，面对几万字语音转写纪要 + 一堆格式各异的 PDF / Word / Markdown 汇报，还要调模板、对编号、贴姓名、合订 PDF……把命苦组会秘书从重复劳动里解救出来。*

---

## 简介

本仓库是一个面向 AI Coding Agent（Cursor / Codex 等）的 Agent Skill，用于**西北工业大学 + 新加坡国立大学 软件缺陷检测课题组**每周研讨会总结报告的自动化整理与成稿交付。

只需提供当次会议信息、会议纪要（如元宝等工具生成的转写/纪要）以及各位汇报同学的原始报告，Agent 即可按课题组既定版式与填写约定，自动输出：

1. **可编辑 Word 总结报告**（如 `代码缺陷检测课题组总结报告51.docx`）
2. **附学生个人报告的合订 PDF**（如 `代码缺陷检测课题组总结报告51.pdf`）

---

## 核心能力

- **主动反问与快速勾选**：触发后自动按时间推算当次会议日期与第几次研讨会请用户确认，给出常见同学清单供勾选参会/汇报人与秘书（不强制追问汇报顺序），并提醒上传会议纪要与学生汇报文档。
- **纪要结构化提炼**：结合会议纪要与个人汇报，自动梳理「会议内容」「会议结论」「下周任务」三栏，逐人对齐进展与待办，按课题组规范添加编号与全角括号署名。
- **原位保留模板版式**：通过 `scripts/fill_summary.py` 复用内置 Word 模板的标题样式、自动编号、页眉水印与固定栏目，自动生成中文序号标题与阿拉伯数字文件名。
- **多格式报告自动合订**：通过 `scripts/compile_pdf.py` 将总结与学生提交的 `PDF` / `Word (.docx)` / `Markdown (.md)` 报告按顺序转换并拼接为完整合订 PDF，并在每份附件首页居中标注 `【姓名】`。

---

## 目录结构

```text
research-group-meeting-report/
├── SKILL.md                             # Skill 核心指令与工作流
├── README.md                            # 项目说明文档
├── references/
│   ├── group-conventions.md             # 课题组固定栏、姓名校对与填写约定
│   └── production.md                    # JSON 格式、脚本调用与成品验收说明
├── scripts/
│   ├── fill_summary.py                  # 按 JSON 数据填充 Word 总结模板
│   └── compile_pdf.py                   # 转换并合订 Word 总结与多格式学生报告
└── assets/
    ├── meeting-summary-template.docx    # 内置组会总结 Word 模板
    ├── example-43.pdf                   # 版式参考示例
    └── mingku-banner.jpg                # README 配图
```

---

## 运行环境依赖

内置自动化脚本需要以下环境（支持 `uv run` 自动解析 Python 依赖）：

- **Python** ≥ 3.9
- **Python 依赖**：`lxml >= 4.9`、`pymupdf >= 1.24.4`
- **Word 转 PDF**：`LibreOffice`（`soffice`）或本地 Microsoft Word 导出
- **Markdown 转 Word/PDF**（仅附件含 `.md` 时需要）：`pandoc` 或 `pypandoc-binary`

安装 Python 依赖示例：

```bash
pip install "lxml>=4.9" "pymupdf>=1.24.4" pypandoc-binary
```

---

## 安装与使用

### 1. 安装 Skill（推荐：直接发提示词给 Agent）

不需要手动配置目录，直接在 **Cursor / Codex / Claude Code** 等 AI Agent 对话框中复制发送下面任意一句提示词即可：

```text
请帮我从 GitHub 安装 https://github.com/lukadoncic12/research-group-meeting-report-skill 这个 Skill，安装完成后检查并安装运行所需的 Python 依赖（lxml、pymupdf、pypandoc-binary）。
```

如果你只想安装 Skill 本身、稍后再配置环境，也可以直接发送：

```text
从 GitHub 安装 https://github.com/lukadoncic12/research-group-meeting-report-skill
```

> Agent 会自动拉取仓库，并将 Skill 放入当前工具对应的 Skills 目录（如 Cursor 个人 Agent Store、`~/.cursor/skills/`、`~/.codex/skills/` 或 `~/.agents/skills/`）。安装完成后，**新开一个对话**即可生效。

### 2. 日常使用

新开对话后，直接呼叫该 Skill 即可（无需提前记齐所有字段，Agent 会自动推算次数并列出名单让你勾选、提醒上传文件）：

> 用 `research-group-meeting-report` 帮我写本周组会总结报告

确认信息并上传会议纪要与学生汇报文档后，Agent 会自动完成三栏撰写、Word 填表与 PDF 合订，并输出验收结果。
