# Tawfique Hassan: software engineering projects

**Portfolio:** https://tawfiquehassan10.github.io/Software-Engineering-Projects/

| Where | What |
| --- | --- |
| [`2027 Projects/`](2027%20Projects) | Current projects, one folder each |
| [`content.js`](content.js) | All the portfolio's text, links, projects and video/graphics entries |
| [`media/`](media) | Videos, images and CV used by the portfolio |
| [`assets/`](assets) | The portfolio's styles and scripts |

## Adding to the portfolio

- **A project:** make a folder in `2027 Projects/`, then replace one of the filler entries in `software.work` in `content.js`.
- **A video or graphic:** replace a filler entry in `studio.work` in `content.js`. Use a YouTube ID for long videos, because GitHub rejects files over 100 MB.

The site is plain HTML, CSS and JavaScript with no build step.

## Publishing

GitHub Pages serves the `gh-pages` branch, so push to both branches after committing.

First raise the `?v=` number on all three files in `index.html`. Browsers keep files for 10 minutes, and a new number makes them fetch the new version together.

```
git push origin main main:gh-pages
```
