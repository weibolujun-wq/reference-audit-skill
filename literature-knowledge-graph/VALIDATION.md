# 查询与证据复测

## 双论文段落、身份与查询交付复测

在同一份双论文材料上，上次提交 127640 的公开入口 index_paper.py 接到 material.json 返回零个区块。本次入口按论文来源分别读入，即使两篇都使用段号 p1，也能逐项核对 4 个节点、2 条边的 6 个原文区间。三个真实执行的查询分别返回第一篇的有向关系、第二篇的反向查找和一个没有支持证据的跨篇关系。单独检验了名称相同而样品批次不同、归属不明的段落、哈希不符、错误引文、条件偷换和把共现当关系。组织方三个案例及白板只在正式平台运行。

执行 `python3 -B check_native.py 新目录`。生成的原材料与 job、图和查询都可保留复用。`python3 -B audit_native.py 新目录 新目录/graph 审计.json` 重开原始材料逐条校验。两段短引来自 Wilson 等的两篇论文，alpha/beta 和 p1 是本演示分配的标识。可分别下载以下出版商 JATS 文件为 best.xml、good.xml，再加 `--publisher-dir 下载目录` 核对固定 SHA-256、文章 DOI 及正文短引。这里的实际 JATS 使用 XML 路径定位，示例没有将自建段号归给出版商。[Best Practices for Scientific Computing](https://doi.org/10.1371/journal.pbio.1001745) · [Good enough practices in scientific computing](https://doi.org/10.1371/journal.pcbi.1005510)

下游读回使用同一个本地 Qwen3-4B-Instruct-2507、相同问题、temperature 0、seed 73 和 200 token 上限。第一次从 Markdown 证据行取值时，模型把完整位置串作为两个 source_id。改为读取 compact-answers.json 后，两个 source_id 与“查无支持关系”的状态全部读对。这个实验只检验同一小例的字段传递，不测概念覆盖率、语义理解或官方使用增益。

`python3 -B selfcheck.py 新目录` 生成带两份材料、同名缩写、主动/被动句与否定的示例，写出图、规范实体表、GraphML 和可重放的查询。加 `--published` 会按固定 URL 下载公开 PDF 并检查 SHA-256。Python 3.9+ 可完成文本测试；PDF 使用随包解析代码及 PyMuPDF 或 Poppler。OCR 视输入质量和本地语言包而定。

## 同输入的关系错误

旧提交 118908 的平台总分为 60.666667/100；公开评语未列分项扣分。在固定的 7 条“候选边加原句”开发对照中，有 2 条成立、5 条不成立。旧版接纳全部 7 条；新版接纳 2 条成立的边并拒绝 5 条无充分支持的直接边。固定名称、证据和关系请求，只替换检验逻辑。具体句子在 selfcheck.py 的 cases 中，涵盖正向使用、反向误连、否定、转述、共现和被动句。该对照检验规则的判别能力，官方使用增益由平台另行测量。

## 已发表论文

使用 [Vaswani 等的 v7 原稿](https://arxiv.org/pdf/1706.03762v7) 的物理第 1、5 页和 [Devlin 等的 ACL 原稿](https://aclanthology.org/N19-1423.pdf) 的物理第 2、13 页。published-manifest.json 提供词表、确认证据粒度的跨篇对齐和查询。实际关系和引文位置由程序从指定 PDF 提取。

| 查询 | 复测结果 |
|---|---|
| Transformer 使用了哪些机制？ | 原稿第 1 页描述 attention mechanisms，第 5 页描述 multi-head attention。 |
| 哪个方法使用 Transformer？ | BERT 稿第 13 页明确写出使用双向 Transformer。 |
| BERT 如何沿已证实的两条边连到 attention mechanisms？ | BERT 文献第 13 页到 Transformer，再由 Transformer 文献第 1 页到 attention mechanisms。两个出处各自保留。 |
| 这些页是否直接支持 BERT 优于 Transformer？ | 指定页、实体和方向下未找到这种比较。 |

这次选页共 6 个来源节点、5 个规范实体、4 条关系。自动布局解析对部分页面产生提示，运行保留 partial 及受影响的具体页面。关系模式有语言和句式边界；跨句代词、复杂否定与多组多列表格需要核查原文。路径不表示因果传递。保留未决条目、真实条件和来源版本有助于后续加入新论文。对另一个学科开发词表时，可先选一条正例、一个方向反例、一个无法回答的问题复跑。

## 多列表格、复句与跨文献名称

新复测直接读取 BERT 论文 PDF 物理第 6 页的 Table 1，选择 BERTBASE、BERTLARGE、OpenAI GPT 三行及 RTE、Average 两列。上一版收到相同输入时未生成数值关系，三个问题均返回 cannot_determine。新版提供六组表头、行和单元格定位。RTE 为 66.4 和 70.1，按指定顺序相减为 3.7 个表列单位，OpenAI GPT 的 Average 为 75.1。该结果只描述所选表列。PDF 版本在测试中按 SHA-256 固定。[Devlin 等的正式稿](https://aclanthology.org/N19-1423.pdf)

另一组同输入对照含四条明示使用关系，其中两条写在由 and 连接的分句。旧版得到两对正确端点，新版得到四对。跨篇同名记录中，旧版允许两个不同 DOI 经无编号记录合并；新版在追加最后一项时保留歧义。另有回归覆盖同列差值、缺值、数值条件在否定分句、不同单位、反向路径、错误列名，以及可读答案与证据偏移。固定案例评分仍由平台运行。

`python3 -B check_tables.py 新目录 [--bert-pdf N19-1423.pdf]` 执行这些复测。table-example.json 可作为其他论文的参数模板。改变实体、表头、行名、范围和问题后重新运行，以实际材料为准。
