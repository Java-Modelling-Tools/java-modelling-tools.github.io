# The online manual

`/manual/` is generated from the LaTeX source of the manual (kept on Overleaf) into `static/manual/`.
Hugo serves `static/` as it is, so the generated pages are committed.

## Update it

```bash
git -C ../jmt-manual pull                      # the clone of the Overleaf project
tools/manual/update-manual.sh --pdf ~/Downloads/main.pdf    # --pdf: the PDF downloaded from Overleaf
git status                                     # then commit, push and open a pull request
```

Merging to `main` deploys the site (the Pages workflow runs on every push to `main`).

## What you need

- `pandoc` 3 or later
- Python 3 with PyMuPDF: `pip install pymupdf`
- Ghostscript (`gs`), for the EPS figures. Without it, use `--allow-missing` to build a trial site without those figures; do not publish that.

## How it works

`build.py` converts all chapters with Pandoc, cuts the result into one page per chapter, rewrites links between
chapters, converts the figures to PNG (`images/`), and adds the menu, the next/previous links and the style
(the colours of the website). Maths is shown with MathJax. A figure that cannot be converted is listed at the end;
the script then exits with 2 and `update-manual.sh` keeps the previous site.

The Overleaf Git URL contains an access token. Do not commit or share the manual's `.git` folder.
