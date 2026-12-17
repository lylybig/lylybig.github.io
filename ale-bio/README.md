# ALE Bio project pages

Project home: https://divinyan.com/ale-bio/

Current research page: https://divinyan.com/ale-bio/linker-design.html

## Layout

```text
ale-bio/
  index.html           Project overview and research-page directory
  linker-design.html   Current bilingual linker-design research brief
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

The current brief and PDF exports come from the reviewed research repository:

https://github.com/yanliang3612/ale_bio_open_problems/tree/dda07de1a888fb70ef4081ceae40903968524b90/visual-artifact

The embedded scientific data are unchanged. Hosting changes only add canonical
URLs, the project favicon, and a language-preserving link back to this project
hub. PDF files are copied without modifying their bytes.

The brief distinguishes original model trials from the separate Luna
engineering-repair evaluation. Update the research source and its evidence
first when changing experimental results, then refresh this deployed copy.
