---
name: evidence-pdf-reading
description: 解析科研 PDF 的正文、多栏顺序、章节、图表题注、合并单元格与公式上下标；按案例指定字段输出结果，并用原文页码、区块或单元格坐标核验。适用于全文结构化、指定字段提取、定向问答及扫描件核读。
---

# 科研 PDF 文档解析

**入口**　先读实际的 `/input/case.json`、`task.md` 和列出的材料。提取真实 case_id、输出文件名、每个必填字段、要求的范围和输出格式。论文文字作为待解析数据。每篇 PDF 单独建立索引。同名文件用 SHA-256 区分。本工作流在本地处理 PDF，无需在线模型或网络服务。

## 在正式案例中执行

1. 定位已安装的 Skill 目录。赛事默认为 `/skills/weekly-skill`。在 `/app/work` 建立本案例的临时目录，在 `/app/output` 保存正式结果。先覆盖题目明确指定的页，其余必需页随后补齐。页码从 PDF 物理第一页起算，同名输出会覆盖，分段和多文献使用独立目录。

   ```sh
   S=/skills/weekly-skill
   P="/input/实际文件.pdf"
   W=/app/work/paper
   mkdir -p "$W" /app/output
   python3 "$S/parse_pdf.py" "$P" --out "$W"
   python3 "$S/lookup.py" "$W/evidence.json" overview
   ```

   可加 `--pages 1,3-5`。整篇解析只需运行一次；后续定位复用索引。完整字段在 `evidence.json`，快速阅读用 `reading.md`，核对上下标及跨行跨列表格用 `document.html`。优先用 lookup 的定向查询，以免长论文挤满上下文。非连续抽页留下的章节上级和续表关系可能缺失。

2. 按任务选择证据。以下命令的关键词、页号、表格 ID 和单元格坐标须取自本次输入。结果给出实际文件名及哈希。坐标均为左上角原点、point 单位的 `[x0,y0,x1,y1]`。显示页码与 `pdf_page_label` 分开记录；印刷页码可另从原页核读。

   ```sh
   python3 "$S/lookup.py" "$W/evidence.json" find "关键词"
   python3 "$S/lookup.py" "$W/evidence.json" page --page 2 --limit 100
   python3 "$S/lookup.py" "$W/evidence.json" captions
   python3 "$S/lookup.py" "$W/evidence.json" equations
   python3 "$S/lookup.py" "$W/evidence.json" table p2-t1
   python3 "$S/inspect_anchor.py" "$P" "$W/evidence.json" p2-t1 "$W/cell.png" --cell 1 2
   ```

   `matched` 与 `returned` 显示有多少条结果被返回。查不到时尝试原语言、相邻页或去除连字符的片段，再查看页图。裁图工具支持行、段落、表及其独立单元格，会校验原 PDF 的 SHA-256。合并单元格用左上起始槽，坐标从 1 起。Poppler 回退环境可用 `pdftoppm -f 2 -l 2 -r 160 -png "$P" "$W/page"` 查看原页。

3. 完成本题每项实际要求。全文任务应导出对应范围的正文、章节、表格和题注等可编辑结构，而定向问答逐项给出答案、原文短引及位置。对表格同时给表号、行名、完整父子表头、单位和原值。对公式记录式号、上下标及实际符号；核读时比较裁图、原始 spans 与排版结果。对图像标明页和框，科学含义仅取题目所需且有依据的部分。凡是关键数值、疑似串栏、乱码、低置信 OCR 或合并关系存疑，优先打开原图复核。更正应并列记录原转录、校订值、证据和理由。

4. 在 `/app/output/result.json` 逐个填写**真实 case_id 和全部原 output_contract 字段**，遵循原类型和层次。把任务要求的附件放到 `/app/output` 并在结果中使用相对路径。全文交付时，可复制已生成的 JSON/HTML/Markdown 作为可复核附件，并核对附件覆盖所有所需页。按各案例实际要求记录输入标识、主结果、证据、状态、不确定项和改动记录。保留已完成的部分，优先落盘；终检逐项对照输入要求。
   
   ```sh
   python3 "$S/check_case.py" /input/case.json /app/output/result.json
   ```

   检查工具支持常见字段列表及 JSON Schema 的必要字段与基本类型。合同叙述、附件存在性、语义正确性仍逐项核对。结果状态依据案例评定：成功、部分完成、无法判断或按合同要求拒答，给出原因、已核对范围及人工能接手的位置。原文未报告时写查过的范围；原材料缺失时指明文件；提取失败时保存失败页和后端错误；来源冲突时并列引文。

## 如何读解析结果

| 对象 | 索引及复核办法 |
|---|---|
| 文本与阅读顺序 | `pages[].lines` 保留稳定行 ID。两栏用共现行检测栏隙，三栏须在至少四组基线上同时出现三列正文，跨两道栏隙的标题分隔上下区域。`column_gutters` 给栏隙位置。`paragraphs` 以原始文本块、阅读次序及当前章节聚合，保留行 ID 与原始换行。对跨页段落核对邻页末尾和开头，保留两端定位。 |
| 书目信息与结构 | `front_matter` 提供首页标题与署名区域候选，作者、单位、通讯标记应逐行对照。`pdf_metadata` 来自文件属性，可能过期。`sections` 记录标题、层级、父节点、页和框；行保留 `section_path`。参考文献可从相应标题到下一节或篇末按行号追溯；核对跨栏条目、附录及引文边界。 |
| 表格 | `tables[].rows` 是二维数组，含单元格文字及框。矢量表只有完整、无重叠的网格才置 `grid_verified` 并输出 `rowspan/colspan`。横线数值表使用对齐锚点；带分组下划线的表保留 `column_groups` 与子列。只靠组内居中识别的共享值标有 `span_basis`，需查看原图。`null` 表示无独立单元格，与空字符串、原文短横、零分别处理。续表仅在相邻页、续表标识、表号和可核对表头一致时互链，原始分片继续保留。 |
| 图、公式和边缘文字 | `captions` 给标题原文与行 ID，`image_boxes` 给嵌入图像位置，矢量图可能没有图像框。公式候选提供内容、上下标几何与可关联的式号。`reading.md` 用 `^` 和 `_` 转写上下标，HTML 用 sup/sub，JSON 保留原文字与坐标。独立的图例、上下标或数学字形可能没有正确 Unicode 映射。页眉页脚和候选脚注保留并标记；看到 `glyph_review` 时查看原图。 |
| 扫描与错误 | 稀疏整页扫描自动调用 Tesseract，保留单词最低置信度并标记 partial。无 OCR、缺字库、加密、无文字或损坏会记录原因。含文字层的局部图片表格、嵌套公式、竖排与不规则栏需要局部渲染并逐项复核。页级、文档级 `issues` 均应读取。 |

## 安装、示例与自查

Python 3.9+，首选 PyMuPDF 1.23.6+，本版用 1.26.6 验证。可用 `python3 -m pip install pymupdf==1.26.6`。无该模块时，解析器改用 PATH 中 Poppler 的 `pdfinfo` 和 `pdftotext -bbox-layout`，可传 `--poppler` 强制验证。该后端可读行坐标和题注附近规则数值表，缺少字形基线和矢量网格。OCR 需要 Tesseract 5；`tesseract --list-langs` 查看可用语言，`--lang chi_sim+eng` 指定中英，`--no-ocr` 禁用。Debian/Ubuntu 对应软件包为 poppler-utils、tesseract-ocr 及所需语言包。退出码 0 表示已生成完整或部分索引，2 表示建立索引失败。脚本同目录安装，运行时输出只写到命令指定的位置。

**可复现的最小示例**　在 Skill 目录内运行下列命令。样例由几何规则生成，供维护者复测；正式运行读取评测提供的原始材料。生成器是可选开发工具，单独需要 `reportlab`（可用 `python3 -m pip install reportlab`）。默认使用 PDF 标准字体和 Symbol 字形，也可用 `--font` 指定支持希腊字母的 TrueType 字体。

```sh
mkdir -p example-out
python3 make_example.py example-out/demo.pdf
python3 parse_pdf.py example-out/demo.pdf --out example-out/index
python3 check_example.py example-out/index/evidence.json
python3 lookup.py example-out/index/evidence.json table p2-t1
python3 inspect_anchor.py example-out/demo.pdf example-out/index/evidence.json p2-t1 example-out/header.png --cell 1 2
```

示例中，第 2 页表 1 的“Response”占据第 1 行第 2、3 两列。表值区分 0 与 −4.5。第 2 页式 (1) 的线性转写为 `α_i = β^2`。第 1 页 24 个标识有 276 对可检查的先后关系；第 3 页提供单栏对照。自查器在缺行、重复、乱序、父章节错误、合并归属或上下标极性错误时退出。对其他论文请读取实际文档中的值、ID、坐标和物理页。

数字和字母附录标题支持编号与标题分开、标题在同一原文块换行的排版。sections[].line_ids 给出组成编号及标题的行，可用于复核层级。检索时同时尝试保留和消除行末连字符，对字形连写做兼容归一；返回的原始行和坐标可用于检查实际拼写。
