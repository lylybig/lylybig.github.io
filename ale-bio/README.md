# ALE Bio project pages

Project home: https://divinyan.com/ale-bio/

Current research page: https://divinyan.com/ale-bio/linker-design.html

Macrocycle conformer search: https://divinyan.com/ale-bio/macrocycle-conformers.html

## Layout

```text
ale-bio/
  index.html           Project overview and research-page directory
  linker-design.html   Current bilingual linker-design research brief
  macrocycle-conformers.html  Bilingual macrocycle conformer-search brief
  phosphoserine-localization.html  Bilingual phosphoserine-localization brief
  assets/              Hub styles, language controls and project logo
  downloads/           Reviewed Chinese, English and bilingual PDF exports
```

Each research page has its own stable HTML filename. The academic homepage
links to `ale-bio/`, so that entry can stay the same as more pages are added.
This follows the repository's existing project-directory approach, used by
UNREAL and ReVar.

## Add another research page

1. Add a file such as `new-task.html` in this directory. Use relative paths
   such as `assets/...` and `downloads/...` for its resources.
2. Add a research card or link in `index.html`. Add matching Chinese/English
   labels in `assets/hub.js` when using the hub's `data-text` attributes.
3. Include a link back to `./` on the research page.
4. Preview the hub and new page, then commit and push to the repository's
   `main` branch. Existing GitHub Pages publication serves them directly.

The hub and current research page share the `ale-bio-language` preference;
`?lang=zh` or `?lang=en` explicitly selects a language.

## Research snapshot

The original pilot brief and archived PDF exports come from the research repository:

https://github.com/yanliang3612/ale_bio_open_problems/tree/6293d8db22526f512e7556f024e4425a24c32a67/visual-artifact

The bilingual HTML now uses the revised research question. It reports paired
comparisons across 25 PDB groups using existing scores for 232 development
cases. The 98% development goal awaits independent review. No new model
runs or blind-test results are included. The PDF links preserve the original
briefs. Use Print on the HTML page for the revised version.

The chart displays the Luna replay as `gpt-5.6-luna ‡`, with repair provenance
in a footnote; the failed original model trial remains in the evidence and
experiment report. Model rows run from 5.6 through 6.2 to 6.3. Update the research source and its evidence
first when changing experimental results, then refresh this deployed copy.

## Macrocycle brief

The macrocycle page comes from the reviewed `macrocycle-delivery-20261220`
research brief. It reports the frozen 100-development / 200-test study with
three baselines and three Agent-authored methods. Hosting only adds canonical
metadata, the project favicon, a language-preserving link to this hub, and the
shared `ale-bio-language` preference. Scientific data and results are unchanged.
Coverage is continuous (higher is better), with no fixed percentage pass target.
The page explicitly describes the remaining room for future Agents to improve.
Large data, Harbor and experiment archives remain outside the website repository.
