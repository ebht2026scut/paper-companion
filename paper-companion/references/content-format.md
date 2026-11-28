# 内容格式、命令与覆盖核对

## 命令

所有相对路径以manifest所在目录为基准，和调用工作目录无关。使用 `python scripts/companion.py --help` 或子命令 `--help` 查看参数。

- `prepare --pdf <路径> --out <空目录> --document-id paper-054 --title <展示标题>`：记录哈希/页数，生成原页图、提取文字和空内容骨架。PDF与输出须在同一盘；原件在其他盘时先按项目规则复制、登记来源。`--pages 1,3-5`限定节选；省略则完整PDF。可指定 `--language zh-CN --source-version <版本说明>`。
- `build --manifest <路径> [--katex <katex.js> --node <node>]`：从助手编写的JSON生成HTML。含数学时需要KaTeX JS入口（如本地 `katex/dist/katex.js`），可设 `PAPER_COMPANION_KATEX`、`PAPER_COMPANION_NODE`，不含数学无需Node。使用KaTeX的MathML输出，浏览器原生离线渲染；复杂或不支持的公式明确报错，检查原页后调整表达或单独采用原页图，不静默丢弃。
- `verify --manifest <路径>`：只读，结果输出JSON。检查来源、ID、页码、注释、对象清单、输入/产物哈希、锚点和运行资源。不做机器翻译准确性和语义覆盖判断。
- `preview --manifest <路径> --port 0`：随机空闲端口，仅127.0.0.1，输出URL；终止自己的进程关闭服务。只读精确白名单，JSON源文件不可访问，无目录浏览、写API或任意文件读取。

Python依赖：pypdf、pypdfium2、Pillow；维护测试另用reportlab。扫描件提取可能为空，工具不内置OCR。不要把提取文本当作可靠排版顺序。

## manifest.json

`prepare`生成基本字段。保留 `schemaVersion:1`、`documentId`、source路径/哈希/字节数/页数；来源改变先确认版本，重新准备到新目录，不直接改哈希冒充同一来源。`metadata`包含title、originalTitle、authors、language、audience、sourceLabel。可额外登记 `paperId:"054"`，不将其写成数字。程序不强制任何编号制度。

`scope.mode`为full或excerpt；pages为1起始PDF物理页码，区别于纸面页码。`contentPath`、`annotationsPath`为包内JSON路径。标题、语言、页数、章节和对象数全部来自输入。

`crops`元素如 `{"id":"fig-setup","page":2,"bbox":[40,100,550,360]}`。坐标以旋转后显示页面左上角为原点，单位PDF点；核对裁剪未截断图注或符号。图像由本地原页渲染，不随skill分发。

`inventory`按kind登记实际块ID，如 `{"figure":["fig-one"],"equation":["eq-loss"],"table":[],"algorithm":[],"references":["refs-main"]}`。非文本类型必须登记。正文/附录标题在sections中显式标出，附录不假定固定字母或页数。清单由阅读原文建立，不能从生成结果反推后就宣称完整。

`review:{"status":"pending","checkedPages":[],"notes":"未核对..."}`。完成对原文的逐段、图表公式、算法、参考文献检查后填写reviewed、全部核对页及范围/例外说明。缺补充材料、不可读符号等保留在notes中；不影响单独提供可用的已核对部分，但不得称未知部分完整。

## content.json与annotations.json

```json
{"sections":[{"id":"sec-intro","title":"1 引言","blocks":[
 {"id":"intro-p1","kind":"text","pages":[1],"label":"译文","text":"这里填写依据原文整理的译文。参见[[eq-loss|公式1]]。"},
 {"id":"eq-loss","kind":"equation","pages":[1],"label":"原文","latex":"L=\\sum_i x_i","number":"(1)"}
]}]}
```

```json
{"intro-p1":{"explain":"助手解释：这里说明本段输入输出与目的。","basics":[{"title":"必要概念","text":"直观解释；教学类比须标明。"}],"evaluation":"助手分析/待验证：明确证据和边界。"},"eq-loss":{"explain":"逐个解释符号，并联系原文用途。"}}
```

所有section、block、reference-item ID全局唯一，以英文字母开头，仅字母数字、连字符、下划线；重建和更新保持语义相同块的ID。每个块都有pages及label（译文/原文/教学示例），每块须有非空explain；旧注释ID会报错，防止错配。

块类型：

| kind | 专有字段 |
|---|---|
| text | text，逐段，不把整页压成一个摘要 |
| equation | latex、number；不支持的符号先核对，不伪造公式 |
| figure | crop（manifest裁剪ID）、caption |
| table | headers数组、rows二维等宽数组、caption；保留条件、单位、统计含义 |
| algorithm | text，用换行保留伪代码顺序 |
| references | items数组，每项id、text，可有官方http(s) url |

普通字段均转义，禁止插入原始HTML。`[[target-id|标签]]`生成内部链接，`\(x_i\)`生成行内数学；JSON内反斜杠写双反斜杠。不要把任意文献标题中的方括号误改成链接。公式本体直接填latex字段。解释、基础和评价可以使用相同标记。

## 更新与交付核验

编辑JSON后运行build，再verify。生成文件及原页哈希记录在 `.build-state.json`；陌生HTML/CSS/JS、手工改动或缺失的已生成文件会阻止重建。先保留自定义改动副本再有意处理；不要删除状态文件绕过保护。样式修改应在受维护模板中完成后重建，或改用独立目录，不直接覆盖未知网页。

结构通过后仍需人工核对：各节与附录是否逐段覆盖；图表及公式编号、符号、关键数值/单位/规模/预算是否准确；原文观点与解释是否清楚；缺口是否真实登记。浏览器核对宽窄屏、离线依赖、目录/锚点、长表/长公式滚动、原页、交互及键盘关闭弹窗。原页仅为核对工具，不能替代逐段内容。

源文件包含全文及原图时按本地管理；是否入Git/可分享由项目规则和版权许可决定。脚本不会提交Git、改变阅读状态、验收或向其他会话发送消息。
