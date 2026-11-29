---
name: evidence-linked-introduction
description: 从给定事实底稿与文献写出可直接用于论文的引言、相关工作、研究空白和贡献；也支持补引用、修改已有段落、核对贡献与图表。交付可编辑正文、逐项证据和修改记录。
---

# 引言与相关工作写作

在 /input 读取 case.json、task.md 和材料本体。记录 case_id、output_contract、所需语言、篇幅、受众、章节、必须讨论的文献/路线、引文规范和交付文件。只改指定范围。工作文件置 /app/work，成品置 /app/output。下文 S 为 /skills/weekly-skill。离开平台可用本目录。优先完成可读初稿，再按剩余时间复核。正式材料缺失时切勿拿 example 代替。

## 从问题走到成稿

1. **先分来源。** 标识作者自己的底稿、方法、结果、图表和相关工作原件。将文献作者、年份、题名、来源与库记录逐项对应。区分实验原文、综述转述、仅摘要可读和只有题名。读实际图表的表头、条件、单位、图例和注释。对每个关键事实留最小充分摘录与文件页码/表号/段号。数字和统计比较连同对象、指标方向和基线记录。
2. **决定比较轴。** 做工作表：来源｜研究问题｜方法路线｜数据/条件｜比较指标｜材料明确支持的结论｜局限或未报告｜具体定位。只用能区分这些工作的维度。每段先写该组解决的技术问题，再比较机制及适用条件；篇末说明这种取舍为什么引向本文的问题。若任务或指标口径不同，只比较机制及适用范围，取消性能排序。关键、代表性、近期工作逐一登记采用位置或排除理由；以题给文献范围为边界。没有来源不补造作者或 DOI。
3. **写研究空白。** 先写引文各自确定的事实，再写它们共同留下的具体问题，例如“在相同划分下，两条路线如何取舍仍需直接比较”。检查原文是否已有这一实验，保存检索范围。材料之间有冲突时列出数据、样本、指标或设置差异，并保留无法解释的部分。用“在所给研究/上述设置中”限定推论；依据太少时转成本文要回答的问题。方法介绍和摘要沉默均不能证明整个领域从未做过。
4. **写贡献。** 问每条贡献属于“做了什么设计”“交付了什么资源”还是“观察到什么结果”。方法对应作者自己的章节，结果对应作者自己的图表/结果段。把对象、条件、数字和比较基线写在同一陈述中。研究计划用未来时或设计表述；作者无实验结果时仍可交付准确的研究目标和设计贡献。把待核事项放入审阅记录。最后按 writing.txt 的行文要求回读，正文连续自然，默认背景→比较→空白→本文回应，可按投稿体裁分成引言和相关工作两节。只请求一个片段时按该范围写。
5. **独立核对。** 一人/一轮执笔，另一次只看成稿和原件，逐句找反例：能否把同一引文挂到竞争路线而仍看似成立？是否把前人的模型写成本文的新方法？删去一份来源后哪些结论必须撤回？对这些位置重读，上标、作者年或编号引文须紧邻受支持的分句。一句话含不同工作的不同结论时拆句。解释性判断标清“据此我们认为”及推出它的条件。按要求保留修订前后的差异。

## 可执行路径

依赖 Python 3.9+ 标准库；PDF 文本抽取需要 Poppler 的 pdftotext，DOCX/ODT/LaTeX/HTML 转换需要 Pandoc。纯文本与 Markdown 可直接运行。无文本层、复杂表格和双栏错序页检查原始页面；可用 OCR 后手动核对字符和表头，将原文件、页码、OCR 版本写入 manifest 的 location 字段。外文原文引句保留原语，正文依目标语言改写。无附件提取工具时把可读材料复制为 UTF-8 工作快照并注明原定位。无法读取与文献未报告分别记录。

在 sources.json 写来源数组，每项 id、role（own/prior）、file（相对清单路径）、title，外部来源再含 author（正文引文显示名）、year、venue、identifier（若已知）。加 location 可指向表/章节；expected_sha256 可锁定已审材料。运行：
```sh
python3 "$S/compose.py" "$W/sources.json" "$W/index"
```
阅读 index/passages.json，按页/段 ID 找实际原文。以 example/plan.json 为字段示例，填写 case_id、evidence 和 sections。evidence 项为 id、passage、quote、kind（method/result/limitation 等），quote 从该段逐字摘取。每节有 title、paragraphs，段落内是按阅读顺序的句子数组。每句填 id、role（background/related/gap/contribution）、text、evidence（一个或多个 ID）、reason（同一来源为什么支持这一句）；gap 增填 scope，结果贡献增填 outcome:true。外部工作比较宜分句，各引各文。中文可设 joiner 为空、bibliography_heading 为“参考文献”。style 取 numeric 或 author-year；精确期刊样式或特定 GB/T、APA 版本需用案例给定模板/CSL 最终排版核对，作者显示名同年冲突区分 a/b。特定局部任务用 required_roles 声明实际要求。材料不足写入 uncertainties，并给出受影响段落和需要的补件。

```sh
python3 "$S/compose.py" "$W/sources.json" "$W/draft1" --plan "$W/plan.json"
```
打开 manuscript.md、audit.json。留意被隔离的句子，修正引用、措辞或证据边界后，在新目录重跑。以 --previous 原稿.md 输出 revision.diff。引言和相关工作应可直接粘贴；核对说明、未采纳的来源和材料缺口另附。脚本查引句位置、作者底稿归属、部分数字和结果用语、引文顺序；同义转述、统计含义、比较公平性需要读原件。一个句子能通过逐字定位，仍可能推论过强。不要为消除报错改弱证据分类。

## 交付与自查

按实际 output_contract 填 /app/output/result.json，包括原 case_id 及所有原字段。用真实段落和稿件路径填目标产物，交付稿件、事实与来源映射、分组维度、空白推导、贡献对照、未决项、运行状态与修改记录。可将正文与审计字段分别拷入合同或交附件；保留每条论断的原文、定位、解释和版本。成功、部分完成、无法判断与输入损坏分别说明。若要求 Word，用 pandoc manuscript.md -o manuscript.docx，并用 LibreOffice 无界面导出 PDF，回读检查中文、引文和页数。按原文件名与格式核对输出；python3 "$S/check_case.py" /input/case.json /app/output/result.json 只检查结构。交付前再次朗读首段与最后一段，确认本文的贡献确实回答前面提出的问题。

## 最小调用（示例）

在本目录执行 python3 compose.py example/sources.json demo-out --plan example/plan.json 。示例将两篇 ACL 论文的摘要摘录与一个虚构的情感分类实验设计分开。输出 manuscript.md 中先比较特征接入与微调，再提出同一划分下的研究问题，最后只陈述比较设计。audit.json 可从 c5 追到 pilot.txt 第一段；从 c2 可追到 Peters 等原文。示例来源 DOI 在 sources.json 中，均非正式赛题案例。新增学科时优先补充分组轴、指标定义及语义反例，不要将样例句作为生成模板。

成稿目录的 claim-source.csv 可用电子表格打开；按 claim_id 检查一句多引，按 source 检查同一文献的不同转述，按 section_role=gap/contribution 回读研究空白和贡献。若“效率、时延、内存”等检测报警，可在原文定位证实后增加该证据，或改写为材料实际研究的维度。表中 locator 为 sources.json 的来源键、物理页与段号组合；非 PDF 的页号不作为印刷页码引用。
