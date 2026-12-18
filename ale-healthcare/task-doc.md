# Spatial Gene Expression Prediction from Histology

状态：数据与全部固定特征已锁定；真实隔离及开发输入核验通过；GPT-6.1 Sol 与 GPT-6.2 Sol / Extra High 两个独立原生会话均已完成五张隐藏切片评测。统一基线和科学通过条件尚未校准。更新时间：2026-12-18。

任务候选：`ale-health/spatial-expression-ccrcc`。展示标题：从病理图像预测空间基因表达。完整交付包含制作者材料；求解 Agent 仅接收组装器分离的开发环境。

## 1. Problem

用户题干：给定病理图像特征、空间坐标及配对的开发集表达数据，开发一种计算方法，预测新患者的空间基因表达，并保留重要的区域分子差异。

Agent 的优化目标是各项指标都接近理想预测：表达 MAE=0、基因 PCC=1、区域对比 MAE=0，区域差异方向一致率理想为 100%。这些是数学理想值；原始 MAE 使用误差单位，不任意换算为百分比，也不将理想值直接作为已校准的科学通过线。

模型比较按固定五张测试切片的指标等权求 mean：表达 MAE / PCC 各 5 张；区域对比仅 4 张有 TLS / NO_TLS 双区域的切片有效，阴性切片的 N/A 不填 0。逐切片值和有效数量一并保留。

第一版候选场景为肾透明细胞癌组织研究。研究者使用预测的空间分子图谱定位值得进一步检测的免疫区域。本任务拟检查 TLS（三级淋巴结构）相关表达差异，不能将成绩解释为免疫治疗响应预测或临床效用证明。

Agent 自主开发可复现的计算方法；可使用统计学习、核方法、检索、图正则或轻量神经网络。预先缓存的病理图像编码特征属于输入，不要求重新训练图像编码器。

### Problem sense

用户明确要求：“整个项目合计不超过 300 GPU 小时”；“现在不需要跑实验”；“让 agent 自己去预测，用纯计算的方法来做这个事情”。2026-12-17 用户授权开始准备数据，并要求参考 Linker Design 的材料、Harbor 和 agent skills。2026-12-18 又授权一个 GPT-6.1 Sol / Extra High 实际运行，取代这一轮的只准备限制，并在澄清统计参数拟合属于计算后指示继续。随后又授权 GPT-6.2 Sol / Extra High 的独立试跑，并要求比较两个模型的切片均值。

## 2. Practical validity

输入对应 H&E 病理切片、Visium 点位和配对转录测量。区域标签来自原研究的病理评估及 CD3/CD20 染色，不以模型输出代替区域真值。

重要性质是区域表达差异的方向、幅度、漏检与虚假差异，同时保留空间点表达预测质量。原研究支持 TLS 相关分子分析这一研究用途；任务 endpoint 是否足以支持后续研究决策仍待专家确认。

## 3. Classification and limits

| 项目 | 当前设计 |
|---|---|
| 类型 | Prediction / Development 候选，正式分类待确认 |
| 答案状态 | 开放方法开发候选；尚未证明现成方法存在可测研究缺口 |
| 观察 | 现有数据上的纯计算 |
| 提交 | 冻结的预测程序和权重；评分端在未向开发 Agent 展示的输入上运行 |
| 评分 | 隔离推理后，由另一可信进程读取预测及真实表达；真实离线非 root 推理与五张切片评分已完成；当前只输出诊断和不可授予科学通过的 0 reward |
| 总计算预算 | 整个项目合计 ≤300 GPU 小时，包括特征、基线、三个 Agent 和复核 |
| CPU 与单次推理上限 | 本轮 Agent 开发总预算 3,600 秒；冻结推理 1,800 秒、4 CPU / 16 GiB，不暴露 GPU |
| 本轮实际计算 | 固定图像特征累计 0.328889 GPU 小时；两个独立 Agent 会话完成，各评测五张隐藏切片 |

## 3a. Acceptance screen

| 所需证据 | 状态 |
|---|---|
| Null：均值、无空间预测、近邻等 | 方法已规划，分数未测量 |
| Off-the-shelf：Ridge/线性头、STFlow、近期强方法 | 官方实现已定位，本任务分数未测量 |
| Ceiling | 没有测量得到的上限；代数最大值不能当作可达到的生物学上限 |
| 数据可靠性 | 独立技术重复/区域对比重测可靠性尚未建立 |
| 流程可靠性 | 计划主要随机方法至少 3 个种子，尚未运行 |
| SOTA 与目标 | 本任务 endpoint 下未知；不引用论文 PCC 充当本任务基线，不设置任意通过线 |

评分单位是患者/保守来源组，不是空间点。草案测试集 5 组，其中 4 张明确双区域、1 张明确阴性；一组约占五组宏平均的 20%，区域对比四组中一组占 25%。这些是权重粒度，不代表可简单推算任意算法分数。不得将 13,242 个测试点当成独立患者样本量。

泄露检查：GSE175540、STImage-1K4M、HEST-Bench 的表达和输入均有公开获取路径。STPath 提供公开预训练预测权重，训练/患者重叠需要审计。断网、隐藏 GEO 编号和程序冻结无法单独排除预存答案或记忆；本队列先用于开发试点，正式抗查表评测尚未成立。

原始表达真值已存在并下载；制作者读取全部数据仅用于完整性检查和共同可测基因核对，不使用测试表达挑选目标基因或调参。

## 4. Task statement

### English statement

Given fixed histopathology image embeddings, spatial coordinates, and paired gene expression data from development patients, develop a computational method that predicts spatial gene expression in unseen patients while preserving biologically meaningful regional molecular differences.

### Proposed interface

开发材料包括训练、验证输入及真实表达，目标基因表、预处理定义和公开诊断工具。试点已固定 200 个共同可测基因：48 个可用候选生物学 marker 和 152 个训练集高变基因。测试表达和区域标注仅属于评分端。

程序放在 `/logs/artifacts/program/`，包含 `program.json`、`predict.py`、权重及方法说明。拟议命令：

```sh
python /app/program/predict.py --manifest /app/input/manifest.json --output /app/output
```

输入 manifest 按样本列出有序 spot/gene ID、特征及坐标文件。每样本输出 `<sample_id>.npz`，字段为 `spot_ids`、`gene_ids`、`expression`，使用无 object 的 Unicode/数值数组。表达 shape 为固定 `n_spots × n_genes`，数值为有限、非负的标准化 log1p 表达。评分端以 `allow_pickle=False` 解析，验证所有 ID、shape 和覆盖率，拒绝不完整或重复结果。

接口已在 Harbor 工程包中实现。目标基因和共同 panel 的 10,000 倍 library-size/log1p 变换已固定；全部 1,024 维 Phikon-v2 特征已生成、哈希封存并核对条码；实际空间表达 SIF 已构建并验证。工程推理上限为 1,800 秒、4 CPU、16 GiB，程序不超过 256 MiB / 512 文件；提交代码离线、非 root、在全新目录运行。Slurm/Apptainer 中实际非 root UID、PID / mount / network namespace、loopback 与真值分离已实测；CPU / 内存由外层 Slurm 分配约束。

## 5. Inputs and tools

| 数据 | 版本/来源 | 当前检查 |
|---|---|---|
| 原始处理数据 | GEO GSE175540；逐文件 SHA-256 记录在下载 receipt | 24 套，143 文件，508,432,273 字节；全部下载成功 |
| 元数据/交叉核对 | STImage `b2073c6e8bb7e6d8dfd15c0db6134ba4f2a8a84f` | 24 张、74,220 点与原始表达一致 |
| 配套高分辨率图像块 | HEST-Bench `b039b5965ed7092f280d4f336da7972ef9a10e1a` | 48 文件、13,868,055,680 字节已下载并验证发布方 hash；24 套、74,220 点的条码/全部计数/阵列坐标与 GEO 一致 |
| 患者与样本信息辅助表 | HEST GitHub `assets/HEST_v1_1_0.csv`，已保存原件 | INT/GSM 全部可按原始标题匹配；其 patient 标签不能代替原始供者核实 |

原始 GEO 图像长边约 2,000 像素，只适合配准和初步检查；不将其冒充高分辨率编码器输入。固定特征已由全部 HEST 图像块一次性提取；公开 Phikon-v2 revision 2ae989a9c40cffaa27f0a6cb29cc94d1d6f9a5fd，权重 SHA-256 与预处理在特征锁中记录，遵循其研究使用许可。

区域覆盖：17 张明确同时有 TLS/NO_TLS，2 张明确仅 NO_TLS，4 张不完整或其他标注，1 张缺标注。空白、T_agg 和未覆盖位置保持未确定，不自动转为 NO_TLS。

共同可测基因按 Ensembl ID 交集为 17,943。已固定的 200 基因由候选生物学 panel 与仅从训练集选择的高变基因组成；验证和测试表达不参与选择。50 个候选中 IGLC2、KRT19 不在共同 panel，保留 48 个，其余 152 个按训练组等权的切片内方差排序选择，最多 10 个 IGH/IGK/IGL 基因。表和数值文件已生成；这是试点数据设计，不是专家已确认的最终科学 endpoint。

工程划分锁定在实际数据包 `split-lock.json`：训练 15 张/14 个保守组，验证 4 张/4 组，测试 5 张/5 组。`ffpe_c_2` 与 `frozen_c_2` 同组且都在训练；23 个保守来源组不等同于已证实的 23 名独立患者。原始 Table S1 获取失败，GEO/HEST 公开样本记录不足以彻底证明所有供者独立；不可忽略该限制后宣称完成患者身份验证。

FFPE 的 HEST 与 GEO 图像像素框架不同。已对全部条码拟合、记录逐切片仿射关系并检查像素量化误差；图像块坐标使用 HEST 注册框架，原始阵列坐标一致。模型的空间邻域使用阵列几何换算的微米坐标，不直接混用两个图像坐标。原作者亦在 GitHub Issue #4 解释原始 NDPI 与 Space Ranger 输入 TIFF 的区别。缺标注的 ffpe_c_10 经原作者 Issue #2 确认为低肿瘤含量且无 TLS，但保留“仅样本级证据”的区别，不伪造逐点标签。

数据使用/再分发仍需逐来源核对。HEST 元数据原始 `license=Internal` 与其公开 benchmark 发布条件的关系尚未澄清，不将公开可下载解释为可自由再分发。凭证数据只记录合法访问路径。

## 6. Rubric and grading

拟议的科学检查包括：区域平均表达对比的方向和幅度、可靠差异的漏检、无可靠差异时的虚假差异，以及 TLS 阴性样本上的虚假免疫热点。必须用实际表达对照，不预设所有候选 marker 都应在 TLS 中上调。

PCC、MAE、空间平滑程度作为辅助诊断。按患者宏平均并分别报告 FFPE/冷冻结果；未确定区域不进入区域对比。缺失或无效输出不能从固定评价分母中静默删除。

log1p 目标已按每点共同 17,943 基因 panel 的 library-size 归一化（scale=10,000）后取 log1p；FFPE 和冷冻测量机制差异仍需要后续开发集研究，不能简单声称已经消除批次差异。训练与评分使用同一锁定变换，不能由预测值计算归一化因子。

区域差异的最小可靠效应、空间相关处理、权重、通过阈值及最终 [0,1] reward 均未校准。空提交应失败且为 0。其余情况在标记为 calibrated 的 protocol 生成前不产生正式 reward；不沿用 Linker 的 98% 或化学评分。

## 7. Reference solution

基线及运行顺序见 `experiments/plan.md`。训练均值、Ridge、近邻/平滑控制用于检验数据与 endpoint；STFlow 和 TRIPLEX 用于方法对照，STPath 按其原始特征依赖及患者重叠单列。

已提供标准化特征 + Ridge(alpha=100) 的参考训练/打包/离线预测代码，但没有运行。参考程序不是最优答案，目前尚无本任务参考权重、测量分数或能够承诺接近 1 的 Oracle。后续方法在同一划分、基因和预处理下评分。首轮 Agent 的实际方法、原始诊断及失败修复见 [实验报告](evidence.html#model-61)：最终方法包括空间岭回归、小型神经回归及 TLS 形态校正；不是 GPT 微调，预测阶段仅计算冻结参数。第二轮 GPT-6.2 Sol / Extra High 亦已完成；两模型的切片均值比较见 [模型对比](evidence.html#comparison)。

## 8. Shortcuts and how they are blocked

| 捷径 | 当前措施与限制 |
|---|---|
| 开发期读取测试表达 | 不装入开发环境；制作者清单不可作为 Agent 输入 |
| 推理程序读取真值 | 与评分环境物理分开，程序先冻结哈希；不在真值环境执行提交代码 |
| 测试时网络查表 | 离线推理；预存/记忆答案仍是开放问题 |
| 同一患者不同切片跨集合 | 原始来源代码保守合组；仍需核实原始患者映射 |
| 均值模板、过度平滑 | 计划作为控制实测；是否能被 endpoint 排除尚未知 |
| 缺失或坏输出被忽略 | 固定 ID 清单、完整覆盖率检查和失败回执 |

## 9. Grader checks

拟在工程验收时检查空程序、错误 ID/shape、NaN/Inf、重复 ID、缺样本、损坏权重、超时、退出失败、旧 reward 残留、真值路径访问与主机挂载。科学验收另检查常数、近邻、过平滑、打乱空间点和制作者已知真值对照。制作者真值对照仅检验评分器，不是合法预测方法或泄露关闭证明。

13 项纯合成工程测试已通过，覆盖组装隐藏数据分离、Harbor schema、显式工程模式、特征 hash 变化、非法预测、已知真值诊断、推理失败与旧 reward 清理、程序链接、归档穿越、组权重、未知区域及伪造 NumPy 大数组头。合成测试本身不启动容器；另有真实容器的身份、网络、60 个开发文件哈希与冻结推理证据。首段输入上传错误的修复和同会话续跑均保留原始记录。

## 10. Other

标签：spatial-transcriptomics、pathology、computational-biology、program-evaluation、harbor。开发网络策略及完整依赖白名单待冻结；推理断网。模型选择、统计方法、邻域和正则强度均由 Agent 自主决定，公开验证诊断用于改进方法。

## 11. Glossary

| 术语 | English |
|---|---|
| 空间转录组 | spatial transcriptomics |
| 三级淋巴结构 | tertiary lymphoid structure, TLS |
| 空间点 | spot |
| 冻存/石蜡包埋 | fresh-frozen / formalin-fixed paraffin-embedded, FFPE |
| 区域差异表达 | regional differential expression |
| 保守来源组 | conservative source group |

## 12. Unverified

原始患者身份；完整数据许可和再分发路径；候选生物学 panel 的专家认可；预训练重叠；实际统一基线、重复性、科学目标与跨机器资源复核；GPU 求解 provider（本轮为 CPU）；正式隐藏数据抗查表；独立科学验收。全部图像块、共同测量范围、试点 200 基因、数值归一化及操作分组已完成数据准备，不再列为未下载/未实现。

## 13. Readiness

已完成原始数据及全部 24 套图像块下载/发布方 hash/逐样本条码和全部计数核对、图像注册关系与抽样像素检查、共同基因交集、试点 200 基因及数值数据包、操作分组锁定、全部固定特征、Harbor 工程任务包和 13 项合成测试。真实容器隔离、开发输入核验和一轮 Agent 隐藏评测已完成；科学 Oracle、统一基线、效应阈值与正式科学验收仍未完成。

## 14. Expert confirmation

已确认问题表述、纯计算方向、总预算、本地准备和一轮 Sol / Extra High 试点；科学 endpoint、通过目标与正式发布尚未确认。

## Sources

- [GEO GSE175540](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE175540)
- [Meylan et al., Immunity 2022](https://doi.org/10.1016/j.immuni.2022.02.001)
- [STImage-1K4M](https://huggingface.co/datasets/jiawennnn/STimage-1K4M)
- [HEST-Bench](https://huggingface.co/datasets/MahmoodLab/hest-bench)
- [STFlow](https://arxiv.org/abs/2506.05361)
- [STPath, published version](https://pmc.ncbi.nlm.nih.gov/articles/PMC12618518/)
- [STP-Bench](https://github.com/NEXGEM/STP-Bench)
