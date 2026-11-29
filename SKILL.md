---
name: reference-audit
description: 整理科研稿件的引用，支持论断级来源核验、重复条目识别、引用插入或删除、全稿重编号，以及 APA 7 或 GB/T 7714—2015 格式导出。输入可含正文、图注、附录、文献库和来源附件。
---

# 从稿件和文献库生成可编辑成品

先读 /input/case.json、task.md、output_contract 和所有实际附件；记录任务范围、指定格式、输入文件名与版本。列出每一种要求产物、原文位置及待核问题。平台安装目录 S=/skills/weekly-skill，工作目录 W=/app/work，成品放 /app/output。普通环境用本目录作为 S。Python 3.9+、Pandoc 3.1+；无需 API 密钥。先保留可用阶段成果，最后检查成品和合同。

### 先从实际整稿出一版成品

在案例时限内先完成一次编排，再针对具体论断核查。原稿为 Markdown、UTF-8 文本或普通 DOCX 时，可直接执行以下命令。将变量替换为案例中的真实文件路径。已有编号书目、后续附录及代码示例可保留在原稿内。

```sh
python3 "$S/manuscript.py" "$DRAFT" "$LIBRARY" "$W/first" --style gb --preview
```

阅读 first/manuscript.md、claim-ledger.csv、crosswalk.json 和 audit.json。按任务要求处理缺引、错引、删除、身份冲突和正文—文末不一致。需要逐句核验时，将附件中可读的来源文本按库键登记在 sources.json（格式见 example/sources.json），用 --sources 启用本地片段检索。evidence-candidates.json 中每段保留逐字摘录、偏移与来源哈希。检索结果必须由 Agent 结合实际全文或摘要及语境裁决。

在 decisions.json 填逐处决定。可直接给 claim（稿件中逐字文本）、original（紧接其后的旧标记，插引为空）、action、reason、links；同一处原文多次出现时附 occurrence（从 1 起）。也可指定 body.md 的左右偏移。见 example/whole-review.json。直接证据、部分支持及冲突判断必须提供逐字 quote、source、source_id、location 和具体 basis。逐句裁决后从**原输入**重新生成。

```sh
python3 "$S/manuscript.py" "$DRAFT" "$LIBRARY" "$W/final" --decisions "$W/decisions.json" --sources "$W/sources.json" --style gb --preview
```

按 output_contract 把指定成品拷入 /app/output，填原始 case_id、交付文件、事实来源、逐项修改记录和未决问题；检查所有附件能打开。正文、书目、审计、逐句 CSV、变更 diff、必要的 Word 和 PDF 均为实际生成的文件。若稿件仅内嵌于案例 JSON，保留原字段名及段落顺序导出到 UTF-8 工作副本，文献库以 CSL JSON 适配。多个分章书目或不规则布局需先明确范围，并保存切分和原始位置。已有人工确认的编号映射可用 --mapping 覆盖，原判据与覆盖值分别记录。仅有正文片段时，可走下节的低层入口。已有文献表可识别的标头为 References、Bibliography 和参考文献。对其他标题先在副本标注边界。

1. **清点全文和原文献表。** 从正文、题注、脚注、附录按实际阅读顺序逐处建账。标记数据、方法归属和外部发现中的无引论断。原文件只读，单独保存旧文献表、原编号对应库键及其定位。为脚注、表格、同作者同年 a/b 或版本分别记录来源。保留作者原稿顺序和实际事实。若交付 DOCX，保留带样式原件；在副本对应段落、表格单元格与脚注内同步改文。可用 pandoc input.docx -t markdown --track-changes=accept -o body.md 工作；复杂域和批注需检查原件，转换损失列入报告。正式产品按指定格式导出和回读。
2. **规范输入。** body.md 为含题注与附录的完整 UTF-8 稿件正文；先分离旧文献表，避免重复追加。library.bib、.ris、EndNote XML 或 CSL JSON 数组可直接读取。CNKI/未标记列表据原记录转 CSL JSON，使用稳定 id，作者按原顺序，issued.date-parts、container-title、volume、issue、page、DOI 按原值；另存源行对应表。多库重名键先在工作副本加库前缀。题给规范与文献类型优先。
3. **先做身份匹配，再重编号。** 仅凭同作者、翻译题名或相近标题不能确认同一版本。检查 DOI、作者、年份、刊物、卷页、会议与期刊版本。脚本规范化 DOI，遇相同 DOI 且题名一致会保留首条，补空字段并报告差异。检查每项合并；遇版本、作者、卷页矛盾，分开记录并由 Agent 依据原件决断。语言不同的记录有独立身份依据可人工合并，存 retained、merged、支持字段、来源。给每个旧序号建立稳定键，先展开范围；按**实际引文首次出现**分配新序号，末尾的首次图注引用也参与排序。一句多引保留各自职责。
4. **逐处核验。** 读引文所在句和被引原文。同一来源可支持某句、无法支持另一句。核对研究对象、条件、方向、强度及数字，对每一对“论断—来源”分别标 direct、partial、contradicts、unassessed，给出最小充分原文及章节、页码、表格或字段位置。标题、DOI 存在或检索成功仅证明记录身份。缺全文而摘要已足以支撑时明确证据级别。无法核对时保留原引用并列明原因；依据不足的新增引用暂停，给出具体需补的证据。发现引错时只有存在可核对的替代来源才改引。将引用挂在限定从句之后或句末标点前，遵从指定风格。

## 调用与字段

在新的工作目录运行，已有输出目录会被保护。依赖安装示例为系统包管理器安装 pandoc，或使用 pandoc.org 的 3.x 发行版；CSL 样式随 Skill 提供并保留上游作者与许可证。

```sh
python3 "$S/cite.py" inspect "$W/body.md" "$W/library.bib" "$W/inventory"
python3 "$S/numeric.py" "$W/inventory/plan.json" "$W/old-number-to-key.json" "$W/mapped.json"
python3 "$S/find_evidence.py" "$W/paper.txt" '原论断中的方法、指标、条件或英文原词'
python3 "$S/cite.py" build "$W/body.md" "$W/library.bib" "$W/final" --plan "$W/reviewed.json" --style gb
```

无旧号时跳过 numeric.py。映射格式如 {"8":"peters-etal-2018-deep"}。inspect 列出方括号数字和 Pandoc 键；著者年、脚注、上标、Word 域和未插引处需补建锚点。逐页复核而非仅接受正则候选。对数学区间、链接和代码中的方括号填写 ignore。find_evidence.py 按中英文词项查询本地文本并给行号；逐项阅读上下文后才能判定支撑程度。PDF 优先保留页界提取文本，扫描件可用可用的 OCR 并核对原图；无权访问或材料残缺时记录文件、页码、影响范围。

reviewed.json 由 Agent 结合材料填写，位置相对本次 body.md，Unicode 字符偏移从 0 起、左闭右开。建议用原文串搜索并结合段落消歧。plan、源稿和库的校验和由 inspect 生成；先把证据文件拷到 plan 可相对定位的位置。每个 anchors 项有 start、end、original、action、reason、claim（文中逐字片段）及 links。action 可用 replace、insert（零宽）、delete、ignore、review。每条 link 记录 key、support；对已评估关系再填 source_id（该记录的键、DOI 或 URL）、source（可读文本路径）、location、quote（逐字）、basis（该原文如何支持或反驳此处具体主张）。脚本核查引文存在性；Agent 负责语义裁决。论断缺证或冲突时，在审计表写明检索范围、原句、候选以及阻碍决定的具体原因。核验真实性可运行 python3 "$S/verify_doi.py" "$W/library.bib" "$W/registry.json"。在允许联网时检查 Crossref 的 DOI、题名、第一作者和发表年份；超时或未收录记待核。其余作者、卷期、页码及不同版本仍应对照出版社或案例材料。保留核验日期、来源和字段差异，禁用联网时依赖原附件。

## 输出及验收

build 写 manuscript.md（整稿和同步书目）、bibliography.md、changes.diff、audit.json（输入哈希、各处原文与新标记、原始键/合并键、定位、缺口、未引用库项、最终书目顺序）。可传 --style apa（APA 7）、gb（GB/T 7714—2015 顺序编码，正文上标）或指定独立 CSL 文件。APA 按该样式处理作者排序、同年消歧及重复作者。叙述性引文如 “Smith (2020)” 要按目标样式保留句中作者并检查有无重复；定位页码、脚注和复杂作者串若需要手工渲染，记录每一处改动并逐项复查。正文中的待核旧编号可能与新编号重复，交付前逐处消解；无法确定时换成明确的待核标签并记录旧值。用户要求保留未引书目时另列，不混入已引列表。

若 Pandoc 缺失，用 Python 标准库读取 CSL JSON 或从原条目建工作表。按证据裁决记下有序键，遍历各引用点，按目标样式基于首次出现或作者年生成正文标记和文末表；逐条核对标点、卷页、文献类型、DOI 与样式。不要因依赖或个别缺件放弃其余交付。对损坏文件分别报告可恢复记录，保留原附件。正文与库都缺失时写材料缺失，工具失败写失败位置，来源不足写无法判断。

按 case.json 的实际 output_contract 填 /app/output/result.json，原样使用 case_id 和要求的字段、附件名、语种；同时交付可编辑成品。明确区分来源记录存在、字段已核对、论断获支撑。补充每项旧号→稳定键→新号、插引/删引原因、未引条目如何处置；正文及文献表从最终文件二次回读，检查漏引、错挂、重复和跨章节顺序。若导出 DOCX，使用 pandoc manuscript.md -o edited.docx，再回读；需要预览可用 LibreOffice 无界面导出 PDF，检查非空、页数和文字。若原件含复杂域，直接编辑副本并保留原格式；转换或预览失败说明具体受影响对象。运行 python3 "$S/check_case.py" /input/case.json /app/output/result.json，复核语义和附件后报告成功或部分完成。

## 最小示例（非正式案例）

在本目录运行 python3 cite.py build example/body.md example/library.json demo-out --plan example/plan.json 。示例正文和图注均指向新序号 1，文献表仅一条；首处新增引用有 Peters 等论文摘要的直接支撑，图注的具体示例归属需要人工确认，所以 audit.status 为 partial。详情见 example/plan.json。维护时固定原稿、库、样式与验收人，并记录错挂、悬空号、误合并及无依据新增引用的数量。

来源片段若在一份文件里出现多次，请在对应 link 填 quote_start（UTF-8 文本解码后的字符偏移，首字符为 0）。检查 audit.json 的 quote_start/quote_end 可复核命中位置，缺少消歧时记作待核。内置 CSL 样式保留完整 XML 内容，以 UTF-8 文本资源随包，运行时生成临时样式文件。
