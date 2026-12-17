(() => {
  "use strict";
  const strings = {
    title: ["ALE Bio · 生物分子设计与评估", "ALE Bio · Biological Design & Evaluation"],
    skip: ["跳到内容", "Skip to content"],
    eyebrow: ["生物分子设计 · Agent 评估", "BIOLOGICAL DESIGN · AGENT EVALUATION"],
    headline: ["让分子设计的结果，经得起独立检验。", "Molecular design, checked with independent evidence."],
    intro: ["这里汇集 ALE Bio 的研究页面：从问题定义与数据来源，到基准方法、Agent 程序和可复核的评估记录。", "Explore ALE Bio research: problem definitions and data, measured baselines, agent-authored programs, and reproducible evaluation records."],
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
    scope: ["当前页面报告的是计算评估与开发集初测结果。问题定义、实验条件和结果限制均在研究页面中说明。", "The current brief reports computational evaluation on a development cohort. The research page explains the task, experimental conditions, and limits of the results."]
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
