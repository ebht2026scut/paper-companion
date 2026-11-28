---
name: paper-companion
description: 根据论文PDF制作或更新离线伴读网页，提供译文、逐段讲解、必要基础、研究评价和原页核对。用户要求论文伴读网页、中文全文伴读或调用 $paper-companion 时使用；普通论文摘要或仅讨论论文无需制作网页时不触发。
---

# 论文伴读网页制作

默认制作完整中文伴读，覆盖所给版本正文及附录；节选、语言和更新范围服从用户要求。先读取目标项目规则、索引与输出约定；已有足够输入时直接执行，缺PDF或范围冲突时才询问。

## 工作流程

1. **确定来源**：核对PDF内容、版本、页数和SHA-256，选定输出目录，只读原件。项目特有规则优先；
2. **准备材料**：运行 `prepare`，读取[内容格式与命令](references/content-format.md)。工具只提取原页、文本和空白骨架，不翻译。扫描件或提取不可靠时使用可用OCR并逐页核对，不得用空白提取代替阅读。
3. **依据原文整理**：建立稳定段落ID，逐段写译文及对应讲解。区分原文报告、译文、助手解释、教学示例、研究评价及待验证假设。概念先讲输入、输出和用途，再举例及讲必要公式。不能把助手已讲过记成用户已掌握。
4. **覆盖与证据**：登记正文、附录、图表、公式、算法和参考文献对象清单。数字保留规模、对照、预算和证据页码。对照原页核对符号、图表与结论，记录不确定处。完成逐项核对才填写 `review.status=reviewed`；脚本结构检查不证明语义或全文覆盖。
5. **生成和核验**：运行 `build`、`verify`。公式使用本地KaTeX与Node，路径通过参数或环境变量传入，不用CDN；缺依赖明确报告。浏览器检查离线、宽窄屏、目录、字号、讲解显隐、基础展开、原页切换及长公式/表格滚动，修正后复查。
6. **交付**：提供HTML入口、覆盖范围、核验和未解决问题；按目标项目约定更新索引、进度和Git。网页成果、实际阅读、用户理解及科研验收分别记录。全文与原图的分发和版本管理遵守来源许可和项目规则。

## 工具入口

使用当前skill下的 `scripts/companion.py`，不要依赖安装位置或工作目录。Python需 `pypdf`、`pypdfium2`、`Pillow`；公式另需Node与本地KaTeX。先检查现有环境，缺包报告，勿静默全局安装。

```text
python <skill>/scripts/companion.py prepare --pdf <论文.pdf> --out <新目录> --document-id <稳定slug> --title <标题>
python <skill>/scripts/companion.py build --manifest <目录/manifest.json> --katex <本地katex.js> --node <node可执行文件>
python <skill>/scripts/companion.py verify --manifest <目录/manifest.json>
python <skill>/scripts/companion.py preview --manifest <目录/manifest.json> --port 0
```

`prepare`拒绝非空目录；`build`拒绝覆盖陌生或被手工修改的生成文件。`verify`只读；`preview`仅绑定127.0.0.1，精确白名单只读，不暴露内容JSON或任意路径。预览结束终止自己的进程。

示例：`使用 $paper-companion，把这份PDF做成完整中文伴读网页，包含附录，面向熟悉启发式但初学强化学习的读者。`

第一版不含个人高亮或批注存储，不自动修改已有项目网页。更新时保留稳定ID，核对新增和删改段落来源。
