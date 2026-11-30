---
name: latex-project-repair
description: 按指定模板编写或修复科研 LaTeX 工程，诊断编译错误、未解析引用与排版警告，交付可编辑源码、实际 PDF、修改记录和可复现命令。
---

# LaTeX 写作、修复与编译

用于将给定科研底稿写入指定 LaTeX 模板、修复工程、校正公式表格引用，并交付能再次编译的源文件。先读 /input/case.json、task.md、环境资源清单和原始材料，列出要交的文件、模板及引擎、必填信息、需改对象与验收条件。保留原稿，使用 /app/work 的新目录。在 /app/output 尽早保存可编辑稿和已核实的结果。

## 按输入选择第一个动作

- **已有工程或 ZIP，有编译错误或状态未知。** 运行 doctor.py，可直接接收目录或 ZIP。它在副本中真实编译，每轮只修改一个有日志依据的问题并重新编译，保存原行、改行和依据。唯一匹配的本地资源可校正路径，已安装的标准宏包可按实际未定义命令补入。多入口时传 --main；明确的引擎用 --engine。无法自动解决时读 report.json 最后一次 diagnosis 和对应完整日志，依据原模板或给定底稿人工修复工作副本，再从新目录运行。缺少的稿件数据、样式、字体和图片要指出具体影响。
- **从原料起草。** 从真实目标模板复制工程，保留规定的类文件、作者区、章节、书目样式与版面。把底稿中的文字、公式及 CSV 表逐项填入对应位置。可按 author-example.json 准备取材计划并执行 author.py（调用见 GUIDE.md）；也可直接编写复杂表格与多行公式。为每一项记录来源文件、行号或数据单元格，以及写入的 .tex、章节或标签。未给出的科学参数和作者信息分别标明。再对成稿运行下面的编译与复核。
- **已能编译，要求校正内容或格式。** 按 binding-example.json 或 layout-example.json 建立材料对照表，运行 revise.py。先不加 --fix 检查，再对有唯一材料依据的差异使用 --fix。检查公式标签与相邻公式、表格的行键和单位、引用命令指向的实际加载对象。模板限制、长表分页、字体、图宽和图表位置需按目标 PDF 视觉复核。

```sh
S=/skills/weekly-skill
W=/app/work/latex
mkdir -p "$W"
python3 -B "$S/doctor.py" "$PROJECT" "$W/release" --main "$MAIN"
# 若任务另给出基于底稿的精度、数值、表行或页码检查，在新目录执行
python3 -B "$S/doctor.py" "$PROJECT" "$W/proof" --main "$MAIN" --checks "$W/visible.json"
```

visible.json 是检查数组，每项含 text，可加 same_line、page。--preview-page 可重复指定物理页。默认渲染首页，指定检查命中的页也会渲染。打开生成的页面图，检查数学上下标、表行和列、裁切、字体、图号和参考文献。跨页表格要查看相邻页。文字匹配不能判断版式美观、字体完全等价或公式科学含义。

## 按案例合同交付

在报告中读取 release_summary 的独立字段 pdf_delivered、exact_repair_count、zip_rebuild_verified；完整变更在 changes，逐轮错误和依据在 rounds。delivery/source.zip 是可编辑项目，delivery/manuscript.pdf 是实际生成并核验的成果，REBUILD.md 记录引擎、目录、编译命令与顺序，changes.diff 可供审阅，preview/ 内有真实渲染页。release-build/ 中保存从交付 ZIP 解压后独立编译的记录，编译工具和载入文件的环境信息见 build.json。按实际合同指定命名提交；如果要求独立 .tex，另从交付源码包取对应源文件。发生局部失败时保留实际可用源码及仍缺的内容。把稿件、主结果、来源映射和状态填入 /app/output/result.json 的原 output_contract 字段并核对 case_id。核对所有报告所指附件能直接打开。

最小示例为 `python3 -B check_doctor.py 新目录`。输入是 doctor-example.json 中的两文件 AMS 稿件，示例输出含显示 2.50 与 1.75 的 PDF、两条修改和能重新编译的源码 ZIP。还会测试同名资源歧义、未提供定义的命令和损坏的压缩包。模板编写、精确修订、常用参数和其他测试见 GUIDE.md 与 VALIDATION.md。依赖为 Python 3.9+、任务指定的 TeX 发行版、所需类/宏包以及相应的 BibTeX 或 Biber。PDF 读回与渲染使用 Poppler。
