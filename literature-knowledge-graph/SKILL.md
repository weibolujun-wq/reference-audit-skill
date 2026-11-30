---
name: evidence-linked-literature-graph
description: 从一批科研文献构建可追溯知识图谱。提取研究对象、方法、任务、指标与有条件的关系，区分跨篇别名和同名实体，生成 JSON、GraphML 及带原文证据的查询结果。适用于文献知识图谱构建、关系查询、冲突复核和增量更新。
---

# 文献知识图谱构建

当用户给出论文集合并要求抽取实体、建立带条件的关系或查询跨篇证据时使用。每个案例先读 /input/case.json、task.md、资源清单、指定段落与 output_contract。记下实体范围、要求的关系和每个实际问题。最先交付有来源的可用子图，再扩大到所有必要章节。

## 从两篇论文到第一个可查询的图

1. 定位实际 corpus-manifest.json。按每篇各自的 source_id、DOI、标题、作者、版本、许可和哈希核对文件。material.json 的根元数据可能只描述第一篇。相同 DOI 的不同文件版本计作同一篇。原始索引有段落 ID 时使用原 ID；PDF 页码只用于实际 PDF。
2. 在下列命令中，令 S 指向安装目录，M 指向包含真实清单和材料的目录，W 指向新的工作目录。native.py 为每篇生成独立索引，inventory.json 列出成功项和失败原因。先核对两篇都在清单内。若清单使用其他字段，在工作区建立薄映射，保留真实来源和原文件哈希；不修改输入副本中的段落 ID 或原文。
3. 读每篇索引的 blocks。用题目原词、同义词和对应源语言检索；每个检索词都会在各篇分别返回命中段落。retrieve.py 同时列出可逐字定位的全称与缩写候选。选择能覆盖实际问题的主体、作用对象、方法、材料、条件和对照。检索只用于找证据，断言仍需阅读完整语境。
4. 编辑 prep/job.json，保留原有 papers 和 file，填 terms、relations 及 queries。每个 term 含本篇唯一 key、原文 label、type；每条关系给 from、to、type、evidence、必要的 condition 和 basis。证据使用原文中的最短充分连续短引，至少保留方向谓词、适用对象及决定结论的条件。数值、单位、否定、他人转述和猜测分别处理。超出内置谓词时用 source_relation、逐字 predicate_phrase 和说明判断依据的 rationale，检查方向。遇不支持的句法，可保留带证据的待定候选及理由。
5. 在 queries 中填写题给的实际问题并执行至少三项。适用时包含正向查找、跨篇同一概念或反向查找，以及一个证据不足的问题。查看结果每一跳的来源。没有命中的问题列出查询范围及欠缺证据，不外推到文献之外。

```sh
S=/skills/weekly-skill
W=/app/work/literature
mkdir -p "$W"
python3 -B "$S/native.py" "$M/corpus-manifest.json" "$W/prep"
python3 -B "$S/retrieve.py" "$W/prep/job.json" "$SEARCH_TERMS" "$W/candidates.json"
# 完成上面的材料阅读和 job.json 字段后运行
python3 -B "$S/corpus.py" "$W/prep/job.json" "$W/graph"
python3 -B "$S/audit_native.py" "$M" "$W/graph" "$W/source-check.json"
```

## 实体身份与证据

合并时在本篇 paper.align 填 local、with（另一篇 id 及本地 key）、shared、reason。保留合并两端的逐字证据。对于同名而批次、采样、模型版本或作用条件不同的实体，在 job.separate 中写 left、right（各为 paper id 及 key）和区别它们的原文依据 reason。程序保留两端并阻止与这个区分冲突的传递合并。信息不足时保留独立节点并记录待确认之处。共享技术名只支持概念层对齐。

图内 evidence 的 source_id 和 paragraph_id 是单独字段。引文偏移为半开区间 [start,end)，按 JSON 中原段落的 Unicode 字符计数，保留连续空格。没有原生段号的 JATS 使用 XML 路径，页码保持空值。若出现上下标或数学符号差异，打开实际 publisher XML 核对，记录其 DOI、段号或 XML 路径；图像缺失、源内冲突和未报告数据进入不确定项。audit_native.py 独立重开材料并逐条核对引文、文件哈希与定位；还应由 Agent 对照语义和适用范围。

## 交付与最小示例

把真实问题的答案和实体、边、证据写入案例要求的字段。如果合同要求内嵌内容，应内嵌实际内容。graph.json 保存完整来源图，entities.json 保存规范实体，identity-decisions.json 保存合并与区分，compact-answers.json 将逐问断言、source_id、paragraph_id 和短引分开，queries.json 含子图与详细证据，graph.graphml 可导入图工具。向 /app/output 写 case_id、状态、实际交付路径、证据与不确定性，核对全部 output_contract 字段。调用 check_case.py 核验结构。发生材料缺失时报告缺哪篇、哪些问题仍可独立回答。

Python 3.9+；JSON、XML、GraphML 与查询均使用标准库。PDF、Markdown、表格数值对比及可选 OCR 的依赖、参数与限制见 GUIDE.md。示例命令为 `python3 -B check_native.py 新目录`。它生成两篇公开论文的短摘录及独立段落标识、可编辑 job 和可查询的图；示意输出有 4 个节点、2 条边，三次查询分别得到两次有证据的回答和一次范围内无支持关系。示例段号由示例清单指定。VALIDATION.md 列出了复测口径与边界。
