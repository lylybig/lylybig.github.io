(() => {
  "use strict";
  const strings = {
    "macro-category": ["宏环分子 · 构象搜索", "MACROCYCLES · CONFORMER SEARCH"],
    "macro-title": ["宏环构象搜索", "Macrocycle conformer search"],
    "macro-description": ["让 Agent 在固定预算内搜索环肽的低能构象。最佳覆盖率为 59.13%，六残基组仅为 43.56%。新对照和配对分析揭示了未来 Agent 的改进空间。", "Agents search for low-energy cyclic peptide conformations under a fixed budget. Best coverage reached 59.13% overall and 43.56% for six-residue peptides. New controls and paired comparisons show where future agents can improve."],
    "macro-dev": ["开发分子", "development molecules"],
    "macro-test": ["留出测试分子", "held-out test molecules"],
    "macro-methods": ["对照与 Agent", "controls + agents"],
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
    "task-title": ["蛋白质口袋中的固定片段连接", "Linking Fixed Fragments in Protein Pockets"],
    "task-description": ["在相同计算预算下，Agent 编写的方法能否在未见过的蛋白质结构上超过 PocketXMol？", "Can an agent-written method outperform PocketXMol on unseen protein structures under the same compute budget?"],
    cases: ["开发案例", "development cases"],
    groups: ["PDB 分组", "PDB groups"],
    baselines: ["已测 baseline", "measured baselines"],
    open: ["打开研究页面", "Open research brief"],
    code: ["代码与评估记录", "Code & evaluation records"],
    "visual-caption": ["独立盲测待完成", "Independent evaluation pending"],
    downloads: ["原版简报存档", "Original brief archive"],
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
