# 英文论文 PDF → 中文伴读网页

`paper-companion` 是给 Codex 使用的论文伴读技能。提供英文 PDF 后，它会生成可离线打开的 `index.html`，把中文译文、难点讲解和原文页码放在一起。网页支持目录跳转、字号调整、讲解显隐、基础概念展开和原页查看。

## 安装并开始

1. 在本仓库点 **Code → Download ZIP**，解压后把整个 `paper-companion` 文件夹放到个人技能目录。Windows 用 `%USERPROFILE%\.agents\skills\`，macOS 或 Linux 用 `~/.agents/skills/`。也可以放到单个 Codex 项目的 `.agents/skills/`。确认文件结构为 `skills/paper-companion/SKILL.md`。技能未显示时重启 Codex。[Codex 官方技能说明](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)
2. 在 Codex 打开存有英文 PDF 的本地项目或目录，发送下面的提示词。Windows 上把 PDF 与输出目录放在同一盘。首次使用可先做摘要和方法部分，把提示词中的范围改成实际 PDF 页码。
3. 打开生成的 `index.html`，用“原页”核对图表与公式。移动网页时保留生成目录及其中的资源结构。若还要保留“打开原始 PDF”链接，原 PDF 与生成目录之间的相对位置也要保留。

```text
使用 $paper-companion，把当前目录的《论文.pdf》整理为离线中文伴读网页，输出到 ./论文伴读/。
读者背景：熟悉本专业，初次阅读这篇论文的方法。
范围：正文与附录。逐段给出中文译文和讲解，标注 PDF 页码，保留图表、公式和算法编号。
解释主要变量、方法的输入与输出、实验结论及适用边界。对难以辨认或核实的内容注明页码和疑点。
完成后给出网页入口、覆盖范围及待核对项。
```

## 工具和核对

Codex 阅读 PDF 并撰写译文和讲解。随包的 Python 脚本负责提取、渲染与检查，工作流为 `prepare`（提取文本和原页、创建内容框架）→ 整理译文与讲解 → `build`（生成 HTML）→ `verify`（检查来源、页码、链接及本地资源）。`preview` 提供仅绑定本机的预览。详细命令见[内容格式与核对说明](paper-companion/references/content-format.md)。

生成需要能运行 `pypdf`、`pypdfium2`、`Pillow` 的 Python 环境。缺包时可在虚拟环境中运行 `python -m pip install pypdf pypdfium2 Pillow`。构建含公式的网页还需要 Node.js 和本地 KaTeX，可在工作目录安装 `npm install --prefix .paper-companion-deps katex`，再把 `.paper-companion-deps/node_modules/katex/dist/katex.js` 传给 `build --katex`。成品的阅读只需支持 MathML 的现代浏览器。

扫描版 PDF 可能需要额外 OCR。自动检查通过后，仍需对照原页确认译文、公式、单位和关键实验数值。如果要分享某篇成品网页，确认论文的许可允许分发译文和原页图像。本仓库仅包含技能、工具、模板、合成测试脚本和使用说明。

如果你使用其他能读取 PDF、运行本地脚本并写文件的工具，可以解压后让它先读取 `paper-companion/SKILL.md`，然后用上面的提示词交办任务。
