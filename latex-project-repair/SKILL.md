---
name: latex-project-repair
description: 按指定模板编写或修复科研 LaTeX 工程，诊断编译错误、未解析引用与排版警告，交付可编辑源码、实际 PDF、修改记录和可复现命令。
---

# LaTeX 写作与编译

先读 /input/case.json、task.md、实际源码、模板和原始材料。列出目标语言、引擎、模板版本、必填字段、公式/表格/参考文献和请求改动，按实际 output_contract 建立交付清单。S=/skills/weekly-skill，工作目录 /app/work，最终输出 /app/output。普通环境可用技能目录作为 S。正式输入来自案例；example.json 仅演示接口。原件只读，在独立目录工作。

**优先按案例交付可用项目。** 如果任务是从文字、公式和表格生成新稿，把案例模板复制到工作区，在指定的环境和章节添加唯一占位注释（例如 %%TABLE%%）。Agent 选择浮动体、题注、标签、正文及目标布局；以 author.py 插入已核对的材料，然后编译。若是现有工程修复，直接走下文诊断流程。完整交付可用：
```sh
python3 "$S/deliver.py" "$W/corrected/project" "$W/release" --main main.tex --checks "$W/checks.json"
```
将 source.zip（可编辑工程）、manuscript.pdf、delivery.json 及必要的原始日志、source-map.json、decisions.json、changes.diff 按案例要求命名并放到 /app/output。工具的状态和附件名对照实际 case.json 填入正式 result.json。请核实模板必填字段、公式含义、图片和版式，按实际完成程度说明剩余问题。

**核验能编译但内容不符的项目。** 对公式、CSV 表格、交叉引用，先将题给的权威原料保存在工作区，在 contract.json 列出逐项检查。基本格式见 binding-example.json。多文件、多行公式与书刊样式表格见 layout-example.json，其中 contract、project、materials 分别演示调用计划、工程和事实底稿。kind=formula 按标签锁定公式并核对材料中的逐字 TeX 表达式；kind=table 按表标签、表头、行名、单元格位置对照 CSV；kind=reference 按原句前缀 lead 找具体引用命令，核对材料中注明的目标 ID、环境类型。若材料未给标签，先由 Agent 阅读题注或公式，给出从原段落到所选目标的依据，并将原文与映射一并留档。各项 file 为受检的项目内相对路径，source 为审阅依据相对于 contract 所在目录的路径。

```sh
python3 "$S/revise.py" "$W/project" "$W/contract.json" "$W/audit" --main main.tex --checks "$W/visible.json"
python3 "$S/revise.py" "$W/project" "$W/contract.json" "$W/final" --main main.tex --checks "$W/visible.json" --fix
```

首轮发现差异时状态为 partial，并保留文件、行号、期望值、实际值和材料 SHA-256。只有在原料、受检对象与意图已确认后使用 --fix。候选位置不唯一、行列结构不一致、宏展开或带复杂格式的单元格需人工复核。程序复核已检查源码确实被最终 TeX 编译加载。交付 final/delivery/source.zip、final/delivery/manuscript.pdf、final/before.json、final/after.json、final/changes.diff，并用 final/result.json 的整体状态填写正式输出合同（delivery 子目录里的记录为编译状态）。按阅读者要求用清楚的文件名保留源码包、PDF 和逐项修订依据。缺少作者、机构、材料、目标期刊样式等信息要在对应字段注明。公式检查按作者确认的写法核对；公式等价性由 Agent 复查。可按标签定位 equation 或多行 align 中的一行。表格可使用 booktabs、tabular、tabularx 和布局列指令，首列 CSV 键及各列名称需唯一。按键核对允许显示顺序与 CSV 不同，单元格的数值精度和样式命令保留。引用目标在另一个文件时填写 target_file，--fix 会先用原工程的编译记录确认两个文件均已加载。跨页长表、合并格、特殊编号命令或复杂宏需要对照源码和 PDF 人工定位。

**写稿时绑定来源。** 调用 python3 "$S/author.py" 模板目录 材料目录 plan.json 新工作目录。plan 样式见 author-example.json；blocks 的每项包括 kind、源文件、目标 .tex 文件、唯一替换 marker 及 basis（具体来源和采用原因）。prose 按行号摘取文字并转义特殊字符，formula 按行号取材料中已核实的 TeX 数学内容，table 把矩形 CSV 转成可编辑 tabular，保留文本、数值精度和原始行列。标题、编号和浮动环境由模板提供。遇合并单元格、跨页长表、多层表头或数学表达式单元格，依据原文手工设计表结构，核查逐格对应；不要把这些输入直接当普通矩形数据处理。输出原始材料哈希、行号/表规模和变更位置，保留 diff。原文为 PDF/Word 时应记录材料原页码/段落及转写依据，再使用工作快照。

**指定条件优先。** 明确要求特定引擎时传 --engine。未指定则检查主文件编辑器指令及导言区的字体宏包；日志记录 engine_basis。多个入口时显式传 --main。PDF 检查中的 page 是含空白页的物理页序号。给关键数据行设置 same_line:true，并同时包含行名和原值，如 {"text":"A 3.250","page":3,"same_line":true}。多个分栏或数学符号仍应视觉检查。

1. 找主文件与子文件，检查 documentclass、input/include、图片、字体、bib 数据库及模板规定的编译方式。追踪缺失文件属于题给源、系统宏包还是模板私有组件。对从底稿新建的工程，保留模板的类、选项与结构，把原稿文字、公式、表格、图注和引文逐项映射到章节。已有项目只修改案例范围内的文件。作者、机构和实验数据未知时列为待确认。若必须的类或字体无法获取，交可用源码与具体依赖缺口，不能把替换模板后的产物报作原模板成功。
2. 在案例隔离环境运行：python3 "$S/build.py" "$W/input-project" "$W/initial" --main main.tex --engine xelatex 。引擎由材料决定，可用 pdflatex、xelatex、lualatex。目录必须是新的、位于源目录外；若未指定主文件，只在唯一候选时选用。脚本禁用 shell escape，复制工程，剔除陈旧辅助文件并实际编译。保留有来源的 .bbl；需 BibTeX 或 Biber 时安装模板指定后端。若引擎、宏包、字体缺失，记录名称与影响；特殊索引、glossaries、外部生成的图片、嵌套工作目录或非标准构建流程按模板的可信文档补足，记录每一步。不要执行来源不明的工程脚本。
3. 从 build.json 和 logs 找最早可操作根因，回到源文件与附近行，核对实际错误链。遇 Undefined control sequence 检查命令拼写、宏定义位置与模板兼容性；括号或环境失配检查报错前的参数和嵌套；文件丢失先核对大小写和相对路径；中文或数学字体问题区分引擎、缺字与字体不可用。修一处后重新编译，观察级联错误是否消失。有限轮次内未收敛、后端失败、重复标签与未定义引用分别记录。
4. 语义复核决定修改。对每个 ref/eqref 核对正文提到的对象及对应 caption/公式，再确认目标 label；cite 对应依据明确的实际条目。禁止通过删除引用、固定编号或隐藏警告交差。公式逐项核对上下标、正负号、单位、对齐、编号与引用。表格按表头、行、列逐值核对，宽表优先处理列规范、换行或模板支持的跨页环境；保留行列归属和有效位。查看渲染页的溢出、裁切、浮动体位置、模板必填项和题注对应关系。
5. Agent 基于证据编写 edits.json：每项 file、old、new、basis。old 是唯一精确片段；basis 写明材料定位、错误与保持的含义。python3 "$S/repair.py" "$W/input-project" "$W/edits.json" "$W/fix" 输出新的 project、changes.diff、decisions.json。多入口项目在 JSON 顶层写 main。复杂结构迁移、新建文件、二进制图片及其他编码手工在副本完成并单独记录差异。每轮从修订后源码干净构建到新目录，例如 python3 "$S/build.py" "$W/fix/project" "$W/final" --main main.tex --engine xelatex 。
6. 使用原文挑选结果页可见的核验项，写 JSON 数组，例如 [{"text":"Table 1","page":1}]。python3 "$S/check_pdf.py" 成品.pdf checks.json review.json 。检查器会折叠空白并列出匹配页；文字抽取对公式、复杂表格和中文字体可能失真，需要把相关页面实际渲染成图片并对照来源检查。必要时用 pdftoppm -png -r 120 -f 1 -l 1 成品.pdf preview 并检查图像。文字命中本身不能证明公式等价或排版未裁切。
7. 从无前次缓存的最终源码再构建，比较页数、关键内容、引用号、表格值及图形。记录 engine --version、实际加载的模板/字体/宏包、后端、命令与轮次；build.json 中 FLS 文件哈希能复核已加载文件内容，字体解析与未列出的外部资源需另核实。保留干净可编辑工程（主文件、子文件、图片、文献库和实际依赖）、最终 PDF、日志、环境和修改依据。将产物放到案例规定名称下。/app/output/result.json 应含真实 case_id 和每个原 output_contract 字段，填成功、部分完成或失败及影响范围、证据、待作者确认项。可用 check_case.py 初查。原料不足与运行失败分别记录；交付前打开最终文件。

## 依赖及示例（非正式案例）

Python 3.9+、案例要求的 TeX Live 引擎与宏包；BibTeX/Biber 按项目确定；PDF 文字和图像检查需 Poppler。脚本不安装软件。以下在 Skill 目录、各输出目录尚不存在时执行：

```sh
python3 example.py example-source
python3 build.py example-source initial
python3 repair.py example-source fix.json corrected
python3 build.py corrected/project final
python3 check_pdf.py final/project/main.pdf visible.json verified.json
```

第一次构建预期显示 partial 并以非零码退出。继续执行修复后两处数值 3.25、4.50 和表 1 引用应在 PDF 可读，示例书目有一项。日志完整保存在每次输出目录的 logs；表格值、文章与引用均为示意。复用时替换整个示例计划和核验项，按论文语言及目标样式编写。局限包括动态生成的标签与宏、嵌入图片的公式、非标准参考文献流程、字体替换及需人工判断的模板布局。

完整写作示例：python3 "$S/selfcheck.py" "$W/new-selfcheck" 。它从独立的文字、公式片段与 CSV 生成新工程、交付源码包并解压复编。详见 VALIDATION.md 的旧版对照与未覆盖范围。

可运行 `python3 -B check_publisher.py 新目录` 从底稿生成一次完整修订、解压源码包并独立复编。使用 `--penguins 原始数据.csv` 可重新计算示例的各组样本数和均值。输出报告里的 source_zip、pdf 和 build_record 均相对于该报告所在目录。
