# pythondecoder-site

Source for [pythondecoder.com](https://pythondecoder.com): a plain HTML/CSS site for the Python Decoder YouTube channel ([@pythondecoder101](https://www.youtube.com/@pythondecoder101)), the open-source work under [willowvibe](https://github.com/willowvibe), and the blog. No build step and no framework.

## Files

- `index.html`: the home page (intro, latest videos, open-source projects, posts, about)
- `style.css`: styles, with light and dark mode
- `CNAME`: tells GitHub Pages to serve the site on `pythondecoder.com`
- `.nojekyll`: serve files as they are, without Jekyll

## Preview locally

```bash
python3 -m http.server 8000
```

Then open http://localhost:8000.

## Update content

- **Videos:** the video section embeds the channel's uploads playlist, so new videos show up by themselves.
- **Open source:** copy an `<article class="card">` block in `index.html` to add a project.
- **Posts:** copy the `<li class="post">` block and fill in the title and summary.

Push to `main` and GitHub Pages republishes the site.

## Still to do

- Point the domain's DNS at GitHub Pages.
