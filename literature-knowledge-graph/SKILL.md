---
name: evidence-linked-literature-graph
description: 从一批科研文献构建可追溯知识图谱。提取研究对象、方法、任务、指标与有条件的关系，区分跨篇别名和同名实体，生成 JSON、GraphML 及带原文证据的查询结果。适用于文献知识图谱构建、关系查询、冲突复核和增量更新。
---

# 文献知识图谱构建

运行 Agent 负责理解科研主题、抽取候选实体与关系及复核语义。脚本建立位置索引、验证逐字证据、执行跨篇对齐、更新图并回答查询。以题给论文和实际任务为依据。

## 优先运行整批构建

先读真实 case.json、task.md、原文和输出约定。将问题里的对象、对照组、数据集、指标和未决假设逐一对应到材料。为每篇输入确定一个短 ID，保留实际文件和研究范围。案例给出内嵌文本时，可原样保存为 UTF-8 文件并记录原字段；已有 PDF 直接传文件。根据原文准备一个 corpus.json，格式见 example-corpus.json 内的 manifest。不要使用示例中的名称填充新案例。

```sh
S=/skills/weekly-skill
W=/app/work/graph
python3 "$S/corpus.py" "$W/corpus.json" "$W/result"
```

papers 的每项含 id、file、terms；terms 是 Agent 在原文中核实的主题词，含 key、type、label，可带 aliases 与 evidence。file 相对于清单。可选 pages 指任务明确要求的物理页；全文任务省略。脚本为出现的实体取可复核片段，识别同一子句中明确的使用、测试和度量关系；自动阶段优先处理两端唯一的英文主动/被动句和支持的中文句式。打开 review-queue.json；多实体句、否定、推测、转述、表头与数据格跨区块时由 Agent 回原文补判。需要精确边或未被规则覆盖的事实时，补写 relations 后换一个输出目录重新运行。跨文献 align 用 local、with（形如 ["前文ID","实体key"]）、shared、reason。先收齐论文再确认等价，因此可引用清单次序靠后的材料。无依据的同名实体保留独立编号。

relations 的 evidence 支持逐字引文字符串，或含 quote、page、anchor、start 的对象；唯一引文自动回查位置，重复片段必须消歧。直接比较要写条件。由两行数值推导优劣时，comparison 含 metric、unit、better（higher/lower）、left、right。证据同时给出条件、带“越高/低越好”等方向的指标表头和含两端名称及数值的行；无从判定优劣时只报告原数值。普通转述用 reported，论证性推理用 inference 并写明 rationale。结果不能越过所引材料的范围。

queries 填写题目原问题及参数。用 entity、relation、target（可选对端）、direction、condition、basis 限定一跳查询；用 entity、target、path（1 至 3 个有序关系类型）回答跨论文路径，每一步分别出示证据。未指定科学问题时，可给证据能支持的正向、反向与范围受限的问题。至少就实际材料复跑三项查询，保存有答案、待消歧、缺乏材料支持等各自的依据。

**多指标结果表。** 需要回答某个方法的具体指标或条件差值时，给对应 paper 加 tables。每项含物理 page、行名列 row_header、指标列名数组 columns 和 rows（本篇实体 key → 表上逐字行名）；可用 table_id 在同页多表间消歧。见 table-example.json。程序用原文行列交点生成 has_result 边，存表头、数据行、单元格原值、三个字符区间、页与区块。可读取 PDF 表格行和 Markdown 管道表格。合并表头、重复行名、缺字符号、复合值会进入复核清单。遇这些结构，应从原页补充手工定位的证据，并标注裁决范围。

查询可写 {"question":"题给问题","measurement":{"entity":"实际方法名","column":"实际列名"}}。加入 relative_to 可求左对象减右对象；两个值必须位于同一篇论文同一张表的同一列。保留原有精度与单位，区分数值差、性能优劣和显著性。answers.md 为便于阅读的逐问答案，queries.json 和完整图保留机器可读事实与偏移。跨篇路径支持指定条件、方向和证据层。对跨多篇的实体同一性，整组已确认标识必须相容；相同名称或缩写遇不同 DOI 时分开并保留原因。

交付时读取 run.json、graph.json、entities.json、queries.json、graph.graphml、indexes 和 annotations。entities.json 将确认对齐的来源节点归为同一实体，保留各出处与 ID；queries.json 返回符合条件的事实、证据子图和无解范围。给案例读者写出具体答案、适用条件及原文定位，附可执行查询。为 case.json 的每一个原 output_contract 字段填写实际值，保留 case_id、状态、材料缺口和证据。Agent 应把正式 result.json 与指定附件实际写入 /app/output，并打开 GraphML、JSON，按页复查关键边。下面是需要细粒度增量维护时的底层接口。

## 读取范围与建立索引

先读 /input/case.json、task.md、实际论文与可用附件，记录 case_id、指定主题、实体与关系范围、问题、输出合同和附件名。在 /app/work 创建目录，每篇文献分别建索引，保留文件名、SHA-256 和物理页号。对应印刷页码可另记。示例命令中的路径均替换为本案路径。

```sh
S=/skills/weekly-skill
W=/app/work/graph
mkdir -p "$W" /app/output
python3 "$S/index_paper.py" "/input/论文A.pdf" "$W/a-index.json"
python3 "$S/find.py" "$W/a-index.json" --outline
python3 "$S/find.py" "$W/a-index.json" "关键词"
python3 "$S/locate.py" "$W/a-index.json" "逐字短引"
```

读取 index.issues。定位信息含来源文件、物理页、区块和左上角 point 坐标；文本用换页符和段落 ID。区分论文作者本实验、综述引用的其他研究及作者推测。检查正文、图表题注、表头、脚注和附录。数值关系需要把数据格、单位、分组、指标方向和比较基准分别写清楚。疑似 OCR 字形、跨栏错序、缺少表头时查看原页。无权限、缺页、加密、模糊扫描或单位难辨时写出受影响的查询与位置。

## 抽取与对齐

为每篇论文生成一个 UTF-8 JSON 对象，含 sha256、entities、relations、可选 align。完整可运行的生成例见 demo.py。先找回答题目所需的对象和关系，再补充相关邻接节点。不得用学科常识补造图中的关系。按下表生成候选输入。

| 字段 | 定义和判定 |
|---|---|
| entities[].key、label、type | key 为该文献内稳定且唯一的标识；label 取材料中的真实表述。type 为 method、dataset、task、metric、material、person、result、concept、instrument 或 paper。保留抽取层级，如架构与具体训练权重分别建节点。 |
| aliases、evidence | aliases 列出来源实际给出的全称或别名，保留大小写。evidence 数组含 anchor、quote；quote 是能支持该实体或边的连续原文。按 NFC 与空白规范化后核对；重复短引须另给 start（从零计的 Unicode 字符位置）。补充释义可另写在正式结果中。 |
| relations[].from、to、type | from/to 填该文献内实体 key；uses 从使用者指向所用方法，evaluated_on 从方法指向任务或数据，measured_by 指向指标，has_result 指向带数值和单位的结果。compared_with 表示比较，outperforms 表示有条件的优势。其他类型包括 supports、contradicts、reported_by、associated_with。 |
| condition、basis、rationale、derivation、evidence | condition 记录数据集、指标、单位、实验条件与基线；使用统一表述以支持跨篇比较。basis 为 direct、reported 或 inference；推断写明依据。遇“可能”“相关”“文献称”应保留限定。由表推导时附表头与数据行并在 derivation 写公式和方向。每条边保存自身证据，核对其是否支持关系动词和两个端点。数值大小本身不能说明哪个结果更好。|
| align[] | local 指本篇的 key，existing 指已有图中的 n- 开头 ID，shared 填有来源支持的共同全称，reason 说明核对过的定义、引文或稳定标识以及对象粒度。先用 query 检查候选。不自动合并同名或大小写相似项；极短缩写单独不足以对齐。含义、实体类型或粒度有疑义时分别保留。|

同篇同义词记在同一节点 aliases；跨篇等价以显式链接记录，保留两篇各自节点 ID、证据和对齐理由。查询可沿已确认的等价链接取结果。大小写差异或翻译名没有共同全称时先找材料中的全称对照；缺少充分依据时保留两个节点并向案例结果说明。手工核对同名长名称与同一研究系列的不同版本。数值、单位、正负极性和研究设计有差异的结果不得简单合并。

## 构建、查询与交付

```sh
python3 "$S/kg.py" "$W/a-index.json" "$W/a-input.json" "$W/graph-a.json"
python3 "$S/kg.py" "$W/b-index.json" "$W/b-input.json" "$W/graph-ab.json" --previous "$W/graph-a.json"
python3 "$S/export_graphml.py" "$W/graph-ab.json" "$W/graph.graphml"
```

每次成功写入图 JSON 采用原子替换。节点与关系含稳定 ID、文献版本、页、段落或表行、原文短引和偏移；documents 给文件名，alignments 给跨篇对齐，review 给拒收的候选及原因，conflicts 给同条件相反的比较边和两方依据。不同文献添加后旧 ID 保留，相同输入可重复运行。若重标同一文献，保留旧版图，用修订后的输入从首篇重建核对；不同时写入同一个输出文件。以 GraphML 查看拓扑，完整 JSON 为证据及查询的主要交付。

每个案例按题目提出至少三个有科学意义的问题，记录自然语言、查询参数、结果子图、原文短引、未决项。以下为查询方式，实体和条件使用实际抽取的值：

```sh
python3 "$S/query.py" "$W/graph-ab.json" "方法全称" --relation uses
python3 "$S/query.py" "$W/graph-ab.json" "指标名称" --relation measured_by --direction in
python3 "$S/query.py" "$W/graph-ab.json" "模型名称" --relation outperforms --condition "语料、划分及指标"
```

默认只查 direct，--basis any 可连同转述和推断返回。ambiguous_entity 给出候选及来源，使用明确节点 ID 消歧。no_supported_relation 表示在给定语料、方向、证据层和条件下未检得支持，不能推出反向结论。报告比较结果时核对同条件相反边的两端与度量单位，说明差异来自限制条件还是材料确有冲突。冲突标记是复核线索；文本不同但语义等价的条件、非比较类矛盾需运行 Agent 复查。

在 /app/output/result.json 写实际 case_id 及原 output_contract 的全部字段，交付可编辑图、查询结果、来源、不确定项、状态和修订记录。正式结果包含实际答案与位置；graph JSON 和 GraphML 放入 /app/output 并按题目要求引用相对路径。区分缺失材料、材料未报告、提取失败与冲突。逐条确认查询确实能从交付文件复跑，并用 python3 "$S/check_case.py" /input/case.json /app/output/result.json 自查。大规模材料优先完成题目指定查询再扩展相关子图，保留已完成部分与待处理范围。

## 最小调用示例和依赖

在 Skill 目录运行。样例为两份合成传感器方法说明，仅用于说明接口。

```sh
python3 demo.py demo
python3 kg.py demo/one-index.json demo/one-input.json demo/g1.json
python3 kg.py demo/two-index.json demo/two-input.json demo/g2.json --previous demo/g1.json
python3 query.py demo/g2.json "Adaptive Filter" --relation uses
python3 query.py demo/g2.json "AF"
python3 query.py demo/g2.json "Array Frame" --relation outperforms
python3 export_graphml.py demo/g2.json demo/graph.graphml
```

可运行 python3 -B selfcheck.py 新目录 生成完整示例并测试重跑、方向、同名与跨篇路径。加 --published 可下载两个按哈希锁定的论文 PDF 并复跑公开案例，参见 VALIDATION.md。

示例第一问返回 Adaptive Filter 使用 Sensor K 的证据；第二问返回两个 AF 候选；第三问返回 no_supported_relation。Python 3.9+。图编译、查询、文本索引、JSON 与 GraphML 均用标准库。PDF 首选 PyMuPDF 1.26.6，缺少时使用 Poppler 的 pdfinfo 和 pdftotext；扫描页需要 Tesseract 5 与相应语言包。可离线运行。维护时对相同输入同时测试正向、反向、别名冲突和空结果，并重跑跨文献更新。
