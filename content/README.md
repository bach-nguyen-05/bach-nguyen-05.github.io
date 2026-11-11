# Editing the site

## Easiest: the visual editor

    python3 editor.py

It opens http://localhost:8765 with a file picker, a text box and a live preview.
Ctrl+S (or "Save & rebuild") writes the file and regenerates the pages. Press Ctrl+C in the
terminal to stop it. It only listens on your own computer.

## Or edit the files by hand

Edit the text files here, then run `python3 build.py` from the project root and open
`index.html` in your browser to preview. The `.html` pages in the root are generated:
do not edit them by hand (changes are overwritten on the next build).

| What to change | File |
| --- | --- |
| About Me page | `about.txt` |
| Projects page (all projects) | `projects.txt` |
| Contact page | `contact.txt` |
| Publications page intro | `publications.txt` |
| Paper list (author lists, venues; shown on About and Publications) | `_publications.html` |
| Sidebar (tagline, email, links), nav, footer, page template | `_layout.html` |
| Profile photo zoom | `avatar_zoomed.png` (made from `avatar.png`) |

## Text syntax (`*.txt`)

The first line is `title: Page title` (browser tab). Then blocks separated by blank lines:

    # Big heading            ## Section heading            ### Small heading
    Plain paragraph text with **bold**, *italic* and [a link](https://example.com).
    - bullet item
    - another bullet (a following indented line continues the same bullet)
    > Lead paragraph (larger intro text under a title)
    button: Download my resume | doc/resume.pdf
    {{include _publications.html}}
    <div>Any block starting with "<" is copied as raw HTML</div>

Project card (projects.txt): the first line is `@project Title | Tag | link`; the link is
optional (leave empty to show no link); the next lines are the description.

    @project My Project | NLP | https://github.com/me/repo
    One or two sentences about it.

## Publishing

    python3 build.py
    git add -A content *.html && git commit -m "Update text" && git push
