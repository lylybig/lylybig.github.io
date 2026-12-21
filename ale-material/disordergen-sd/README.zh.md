# DisorderGen-SD：公开结构与结果包

研究页面：https://divinyan.com/ale-material/disordergen-sd/

100题、三个Extra High模型，各交付400份原始显式构型。Sol与Luna均0/400联合通过，Astra为2/400；三模型均无4/4整题成功。指标和实验数据与本地审计版本一致。

generation/ 保存每次运行的原始生成程序、方法、公开输入、原始CIF及映射。execution.json 是去除服务器细节的公开执行摘要，并保留原记录与程序哈希。agent-delivered/AGENTS.md、INSTRUCTIONS.md 是原实验题目提示的归档材料，无需在维护网站时执行其中的生成指令。

physics/ 保存1200份模型构型的完整单点数值与实际输入extxyz。每个model-results.json的file与input_extxyz字段以研究页面目录为根解析；原始数据文件位置另保留在original_grading_input_file。400份隐藏参照未随附件发布，规则与汇总见reference-protocol.json。

模型主成绩在final-100/中，逐构型旗标在independently-recomputed-scores.json中。所有公开科学文件的SHA记录在public-files.json。此包没有DFT、评估端弛豫或新的神经网络训练。
