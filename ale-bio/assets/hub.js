(() => {
  "use strict";
  const strings = {
    "macro-category": ["宏环分子 · 构象搜索", "MACROCYCLES · CONFORMER SEARCH"],
    "macro-title": ["宏环构象搜索", "Macrocycle conformer search"],
    "macro-description": ["让 Agent 设计搜索方法，在固定计算预算内寻找更多低能三维构象。最佳试测覆盖率为 59.13%，未来 Agent 仍有明确的提升空间。", "Agents develop search methods to find more low-energy 3D conformers under a fixed compute budget. The best trial reaches 59.13% coverage, leaving clear room for future Agents to improve."],
    "macro-dev": ["开发分子", "development molecules"],
    "macro-test": ["留出测试分子", "held-out test molecules"],
    "macro-methods": ["Baseline 与 Agent", "baselines + Agents"],
    "macro-caption": ["搜索构象 · 物理计算 · 低能覆盖", "Conformer search · Physical calculations · Low-energy coverage"],
    "phos-category": ["蛋白质组学 · 位点定位", "PROTEOMICS · SITE LOCALIZATION"],
    "phos-title": ["磷酸化丝氨酸位点定位", "Phosphoserine localization"],
    "phos-description": ["从质谱碎片中定位磷酸修饰。新版允许 Agent 直接推理或提交无训练规则；OOD 数据方案待定。", "Locate phosphate modifications from measured fragments. Agents may reason directly or submit untrained rules; the OOD data protocol is pending."],
    "phos-data": ["旧版实验谱图", "historical spectra"],
    "phos-refs": ["旧版参考方法", "historical references"],
    "phos-agents": ["旧版 Agent 试验", "historical agent trials"],
    "phos-caption": ["实测碎片 · 位点置信度 · 独立验证", "Measured fragments · Site confidence · Independent checks"],
    title: ["ALE Bio · 生物分子设计与评估", "ALE Bio · Biological Design & Evaluation"],
    skip: ["跳到内容", "Skip to content"],
    eyebrow: ["生物分子设计 · Agent 评估", "BIOLOGICAL DESIGN · AGENT EVALUATION"],
    headline: ["让生物计算的结果，经得起独立检验。", "Biological computation, checked with independent evidence."],
    intro: ["这里汇集 ALE Bio 的研究页面：从分子设计到蛋白质组学，展示问题、数据、参考方法与可复核的 Agent 评估。", "Explore ALE Bio research: problem definitions and data, measured baselines, agent-authored programs, and reproducible evaluation records."],
    research: ["研究页面", "Research pages"],
    status: ["开发阶段研究", "Development-stage research"],
    "task-category": ["分子连接设计", "MOLECULAR LINKING"],
    "task-title": ["固定片段 Linker 设计", "Fixed-fragment linker design"],
    "task-description": ["在蛋白质口袋中连接两个固定分子片段，同时满足化学结构、三维几何与计算评分约束。", "Connect two fixed molecular fragments inside a protein pocket while satisfying chemical, geometric, and computational scoring constraints."],
    cases: ["片段连接案例", "fragment-linking cases"],
    groups: ["PDB 分组", "PDB groups"],
    baselines: ["已测 baseline", "measured baselines"],
    open: ["打开研究页面", "Open research brief"],
    code: ["代码与评估记录", "Code & evaluation records"],
    "visual-caption": ["固定片段 · 设计连接 · 独立验证", "Fixed fragments · Designed linker · Independent checks"],
    downloads: ["下载当前研究简报", "Download the research brief"],
    "pdf-zh": ["中文 PDF", "Chinese PDF"],
    "pdf-en": ["英文 PDF", "English PDF"],
    "pdf-both": ["中英合并 PDF", "Bilingual PDF"],
    scope: ["各研究页面分别说明数据划分、实验条件和结果限制；计算覆盖率或评分不等同于实验结合能力或药物研发成功率。", "Each research brief explains its data split, experimental conditions and limits. Computational coverage or scores do not establish experimental binding or drug-discovery success."]
  };
  let language = new URL(location.href).searchParams.get("lang");
  if (!["zh", "en"].includes(language)) {
    try { language = localStorage.getItem("ale-bio-language"); } catch (_) {}
  }
  if (!["zh", "en"].includes(language)) language = "zh";
  function render() {
    const index = language === "en" ? 1 : 0;
    document.documentElement.lang = language === "en" ? "en" : "zh-Hans";
    document.title = strings.title[index];
    document.querySelector('meta[name="description"]').content = strings.intro[index];
    document.querySelectorAll("[data-text]").forEach(element => {
      element.textContent = strings[element.dataset.text][index];
    });
    document.querySelectorAll("[data-language]").forEach(button => {
      button.setAttribute("aria-pressed", String(button.dataset.language === language));
    });
    document.querySelector(".languages").setAttribute("aria-label", language === "en" ? "Page language" : "页面语言");
    document.querySelectorAll("[data-brief]").forEach(link => {
      link.href = "linker-design.html?lang=" + language;
    });
    document.querySelectorAll("[data-research]").forEach(link => { link.href = link.dataset.research + "?lang=" + language; });
    try { localStorage.setItem("ale-bio-language", language); } catch (_) {}
  }
  document.querySelectorAll("[data-language]").forEach(button => {
    button.addEventListener("click", () => {
      language = button.dataset.language;
      try {
        const url = new URL(location.href);
        url.searchParams.set("lang", language);
        history.replaceState(null, "", url);
      } catch (_) {}
      render();
    });
  });
  render();
})();
