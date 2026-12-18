# pythondecoder-site

Source for [pythondecoder.com](https://pythondecoder.com): a plain HTML/CSS site for the Python Decoder blog and the pythondecoder101 YouTube channel. No build step and no framework.

## Files

- `index.html`: the home page (intro, posts list, YouTube section, about)
- `style.css`: styles, with light and dark mode
- `CNAME`: tells GitHub Pages to serve the site on `pythondecoder.com`
- `.nojekyll`: serve files as they are, without Jekyll

## Preview locally

```bash
python3 -m http.server 8000
```

Then open http://localhost:8000.

## Add a post

Copy the `<li class="post">` block in `index.html`, fill in the title and summary, and push to `main`. GitHub Pages republishes the site on every push.

## Still to do

- Put the real YouTube channel URL in the `YouTube` section (search for `data-todo` in `index.html`).
- Point the domain's DNS at GitHub Pages.
