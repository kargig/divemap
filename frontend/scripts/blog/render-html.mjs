import { escapeHtml } from "./render-markdown.mjs";

const SITE = "https://divemap.blue";
const DEFAULT_IMAGE = `${SITE}/divemap_logo_domain_top5_extend.webp`;
const DEFAULT_ALT = "Divemap, the open source map-first platform for scuba divers";
const BLOG_DESCRIPTION =
  "Notes from the Divemap project on building an open source, map-first platform for scuba divers.";

export function formatDate(iso) {
  const [year, month, day] = iso.split("-").map(Number);
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(year, month - 1, day)));
}

function jsonScript(value) {
  return JSON.stringify(value).replaceAll("<", "\\u003c");
}

function page({ title, description, canonical, ogType, image, sizedImage, jsonLd, main }) {
  const imageMeta = sizedImage
    ? `<meta property="og:image" content="${escapeHtml(image)}">
<meta property="og:image:width" content="1916">
<meta property="og:image:height" content="700">
<meta property="og:image:alt" content="${DEFAULT_ALT}">
<meta name="twitter:image" content="${escapeHtml(image)}">
<meta name="twitter:image:alt" content="${DEFAULT_ALT}">`
    : `<meta property="og:image" content="${escapeHtml(image)}">
<meta name="twitter:image" content="${escapeHtml(image)}">`;
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<link rel="icon" href="/favicons/favicon.ico">
<link rel="apple-touch-icon" href="/favicons/apple-touch-icon.png">
<link rel="stylesheet" href="/blog.css">
<link rel="preload" href="/fonts/dm-sans-latin-normal.woff2" as="font" type="font/woff2" crossorigin>
<title>${escapeHtml(title)}</title>
<meta name="description" content="${escapeHtml(description)}">
<link rel="canonical" href="${escapeHtml(canonical)}">
<meta property="og:type" content="${ogType}">
<meta property="og:site_name" content="Divemap">
<meta property="og:title" content="${escapeHtml(title)}">
<meta property="og:description" content="${escapeHtml(description)}">
<meta property="og:url" content="${escapeHtml(canonical)}">
${imageMeta}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="${escapeHtml(title)}">
<meta name="twitter:description" content="${escapeHtml(description)}">
<meta name="theme-color" content="#0072B2">
<script type="application/ld+json">
${jsonScript(jsonLd)}
</script>
</head>
<body>
<header class="site-header">
  <nav class="site-nav">
    <a class="brand" href="/" aria-label="Divemap home">
      <picture>
        <source srcset="/divemap_navbar_logo.webp" type="image/webp">
        <img src="/divemap_navbar_logo.png" alt="Divemap logo" width="36" height="35">
      </picture>
      <span>Divemap</span>
    </a>
    <ul class="nav-links">
      <li><a href="/map">Map</a></li>
      <li><a href="/dive-sites">Dive Sites</a></li>
      <li><a href="/diving-centers">Diving Centers</a></li>
      <li><a href="/about">About</a></li>
      <li><a href="/blog/" aria-current="page">Blog</a></li>
    </ul>
  </nav>
</header>
${main}
<footer class="site-footer">
  <div class="footer-links">
    <a href="/about">About</a>
    <a href="/help">Help</a>
    <a href="/privacy">Privacy</a>
    <a href="/blog/">Blog</a>
    <a href="https://github.com/kargig/divemap">GitHub</a>
  </div>
  <p>© ${new Date().getUTCFullYear()} Divemap · Open source under Apache 2.0</p>
</footer>
</body>
</html>
`;
}

export function renderIndexPage(posts) {
  const cards = posts.length
    ? `<ul class="post-list">${posts
        .map(
          (post) => `<li class="post-card">
        <time datetime="${escapeHtml(post.date)}">${escapeHtml(formatDate(post.date))}</time>
        ${post.image ? `<a class="card-media" href="/blog/${escapeHtml(post.slug)}/" tabindex="-1"><img src="/blog/images/${escapeHtml(post.image)}" alt=""></a>` : ""}
        <h2><a href="/blog/${escapeHtml(post.slug)}/">${escapeHtml(post.title)}</a></h2>
        <p>${escapeHtml(post.description)}</p>
      </li>`,
        )
        .join("")}</ul>`
    : `<p class="empty">No posts yet.</p>`;
  return page({
    title: "Blog | Divemap",
    description: BLOG_DESCRIPTION,
    canonical: `${SITE}/blog/`,
    ogType: "website",
    image: DEFAULT_IMAGE,
    sizedImage: true,
    jsonLd: {
      "@context": "https://schema.org",
      "@type": "Blog",
      name: "Divemap Blog",
      url: `${SITE}/blog/`,
      isPartOf: { "@type": "WebSite", name: "Divemap", url: `${SITE}/` },
    },
    main: `<main class="blog-main">
  <div class="blog-wrap">
    <h1>Blog</h1>
    <p class="blog-lede">${escapeHtml(BLOG_DESCRIPTION)}</p>
    ${cards}
  </div>
</main>`,
  });
}

export function renderArticlePage(post, bodyHtml) {
  const image = post.image ? `${SITE}/blog/images/${post.image}` : DEFAULT_IMAGE;
  const hero = post.image
    ? `<figure class="hero"><img src="/blog/images/${escapeHtml(post.image)}" alt="${escapeHtml(post.imageAlt || post.title)}"></figure>`
    : "";
  const canonical = `${SITE}/blog/${post.slug}/`;
  return page({
    title: `${post.title} | Divemap`,
    description: post.description,
    canonical,
    ogType: "article",
    image,
    sizedImage: !post.image,
    jsonLd: {
      "@context": "https://schema.org",
      "@type": "BlogPosting",
      headline: post.title,
      datePublished: post.date,
      dateModified: post.date,
      description: post.description,
      mainEntityOfPage: canonical,
      image,
      author: { "@type": "Organization", name: "Divemap", url: `${SITE}/` },
      publisher: { "@type": "Organization", name: "Divemap", url: `${SITE}/` },
    },
    main: `<main class="blog-main">
  <article class="blog-wrap">
    <p class="back"><a href="/blog/">← Blog</a></p>
    <h1>${escapeHtml(post.title)}</h1>
    <p class="post-date"><time datetime="${escapeHtml(post.date)}">${escapeHtml(formatDate(post.date))}</time></p>
    ${hero}
    <div class="prose">
${bodyHtml}
    </div>
  </article>
</main>`,
  });
}
