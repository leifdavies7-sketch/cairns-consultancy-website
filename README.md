# Cairns Consultancy website

Kate Cairns's website: https://cairns-consultancy-website.vercel.app

## Changing the words

All the words live in `content/`: one file per page, plus `site.json` for the email address, the LinkedIn link and the footer.

Kate edits them in Pages CMS (https://app.pagescms.org), which gives her a form for each page. The forms are set up in `.pages.yml`.
When she saves, Pages CMS commits the change to `main`, and Vercel puts it live about a minute later.

If you add a new piece of text to a page, add it to both the content file and `.pages.yml`. Otherwise Pages CMS will drop it the next time Kate saves that page.

## How the pages are made

`build/build.py` turns `content/*.json` into the pages in `dist/` and copies `css/`, `js/`, `fonts/` and `images/` in beside them. It is plain Python 3, so there is nothing to install.
Vercel runs it on every push (see `vercel.json`).

The logos in the two logo walls (Trusted By & Delivered With, As Featured In) live in `images/logos/`: one PNG per organisation, named after it as written in the edit form (Transport for London (TfL) → `transport-for-london-tfl.png`) and saved at twice the size it shows at. An organisation without a logo file shows as its name.

`images/` also holds the full-size originals that the web-sized pictures in `images/web/` are made from. The build leaves out any picture that no page, style sheet or script mentions, so the originals stay in the project but are not published.

Layout and design live in `build/build.py`, `css/site.css` and `js/site.js`.

To look at the site on your own computer:

```bash
python3 build/build.py
```

```bash
npx serve dist
```

If the build fails, Vercel keeps the last good version live.

## Working on a branch

Kate's edits go straight to `main`. Before you merge a branch into `main`, merge `main` into the branch first, so her latest words are kept:

```bash
git fetch origin && git merge origin/main
```

## See Me Save Me

`see-me-save-me/` is the separate campaign site for See Me Save Me, live at `/see-me-save-me`. It is one hand-written page (`see-me-save-me/index.html`) with its own pictures and audio, copied into `dist/` as it is. It does not use `content/` or Pages CMS, so to change its words, edit `index.html` directly. Its picture and audio paths start with `/see-me-save-me/` because the site strips trailing slashes from URLs.
