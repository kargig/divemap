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

// Inline copies of the lucide icons the SPA navbar uses (lucide-react v0.539.0,
// ISC license). Inlining keeps the blog pages free of JavaScript while looking
// identical to NavbarDesktopControls.jsx.
const ICONS = {
  home: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"/><path d="M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
  map: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.106 5.553a2 2 0 0 0 1.788 0l3.659-1.83A1 1 0 0 1 21 4.619v12.764a1 1 0 0 1-.553.894l-4.553 2.277a2 2 0 0 1-1.788 0l-4.212-2.106a2 2 0 0 0-1.788 0l-3.659 1.83A1 1 0 0 1 3 19.381V6.618a1 1 0 0 1 .553-.894l4.553-2.277a2 2 0 0 1 1.788 0z"/><path d="M15 5.764v15"/><path d="M9 3.236v15"/></svg>',
  compass: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m16.24 7.76-1.804 5.411a2 2 0 0 1-1.265 1.265L7.76 16.24l1.804-5.411a2 2 0 0 1 1.265-1.265z"/><circle cx="12" cy="12" r="10"/></svg>',
  users: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><path d="M16 3.128a4 4 0 0 1 0 7.744"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><circle cx="9" cy="7" r="4"/></svg>',
  info: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/></svg>',
  chevron: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>',
  newspaper: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 18h-5"/><path d="M18 14h-8"/><path d="M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-4 0v-9a2 2 0 0 1 2-2h2"/><rect width="8" height="4" x="10" y="6" rx="1"/></svg>',
  code: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m16 18 6-6-6-6"/><path d="m8 6-6 6 6 6"/></svg>',
  changelog: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/></svg>',
  help: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><path d="M12 17h.01"/></svg>',
  shield: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/></svg>',
  notebook: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 6h4"/><path d="M2 10h4"/><path d="M2 14h4"/><path d="M2 18h4"/><rect width="16" height="20" x="4" y="2" rx="2"/><path d="M16 2v20"/></svg>',
  mappin: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/></svg>',
  route: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="19" r="3"/><path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15"/><circle cx="18" cy="5" r="3"/></svg>',
  building: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="16" height="20" x="4" y="2" rx="2" ry="2"/><path d="M9 22v-4h6v4"/><path d="M8 6h.01"/><path d="M16 6h.01"/><path d="M12 6h.01"/><path d="M12 10h.01"/><path d="M12 14h.01"/><path d="M16 10h.01"/><path d="M16 14h.01"/><path d="M8 10h.01"/><path d="M8 14h.01"/></svg>',
  calendar: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8 2v4"/><path d="M16 2v4"/><rect width="18" height="18" x="3" y="4" rx="2"/><path d="M3 10h18"/></svg>',
  calculator: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="16" height="20" x="4" y="2" rx="2"/><line x1="8" x2="16" y1="6" y2="6"/><line x1="16" x2="16" y1="14" y2="18"/><path d="M16 10h.01"/><path d="M12 10h.01"/><path d="M8 10h.01"/><path d="M12 14h.01"/><path d="M8 14h.01"/><path d="M12 18h.01"/><path d="M8 18h.01"/></svg>',
  award: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m15.477 12.89 1.515 8.526a.5.5 0 0 1-.81.47l-3.58-2.687a1 1 0 0 0-1.197 0l-3.586 2.686a.5.5 0 0 1-.81-.469l1.514-8.526"/><circle cx="12" cy="8" r="6"/></svg>',
  tags: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M13.172 2a2 2 0 0 1 1.414.586l6.71 6.71a2.4 2.4 0 0 1 0 3.408l-4.592 4.592a2.4 2.4 0 0 1-3.408 0l-6.71-6.71A2 2 0 0 1 6 9.172V3a1 1 0 0 1 1-1z"/><path d="M2 7v6.172a2 2 0 0 0 .586 1.414l6.71 6.71a2.4 2.4 0 0 0 3.191.193"/><circle cx="10.5" cy="6.5" r=".5" fill="currentColor"/></svg>',
  trophy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 14.66v1.626a2 2 0 0 1-.976 1.696A5 5 0 0 0 7 21.978"/><path d="M14 14.66v1.626a2 2 0 0 0 .976 1.696A5 5 0 0 1 17 21.978"/><path d="M18 9h1.5a1 1 0 0 0 0-5H18"/><path d="M4 22h16"/><path d="M6 9a6 6 0 0 0 12 0V3a1 1 0 0 0-1-1H7a1 1 0 0 0-1 1z"/><path d="M6 9H4.5a1 1 0 0 1 0-5H6"/></svg>',
};

function icon(name) {
  return ICONS[name];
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
  <div class="sea" aria-hidden="true">
    <img class="s1" src="/arts/starfish-2.svg" alt="">
    <img class="s2" src="/arts/divemap_fish.webp" alt="">
    <img class="s3" src="/arts/divemap_bubble_small.webp" alt="">
    <img class="s4" src="/arts/divemap_coral.webp" alt="">
    <img class="s5" src="/arts/starfish-2.svg" alt="">
    <img class="s6" src="/arts/divemap_bubble_small.webp" alt="">
    <img class="s7" src="/arts/divemap_bubble_fish_big.webp" alt="">
    <img class="s8" src="/arts/divemap_bubble_big.webp" alt="">
    <img class="s9" src="/arts/divemap_bubble_color.webp" alt="">
    <img class="s10" src="/arts/divemap_bubble_big.webp" alt="">
  </div>
  <nav class="site-nav">
    <a class="brand" href="/" aria-label="Divemap home">
      <picture>
        <source srcset="/divemap_navbar_logo.webp" type="image/webp">
        <img src="/divemap_navbar_logo.png" alt="Divemap logo" width="41" height="40">
      </picture>
      <span>Divemap</span>
    </a>
    <div class="nav-links">
      <a href="/" title="Home" aria-label="Home">${icon("home")}</a>
      <a href="/map" title="Map" aria-label="Map">${icon("map")}</a>
      <details class="dropdown" name="navmenu">
        <summary title="Dive / Explore" aria-label="Dive / Explore">${icon("compass")}<span class="chev">${icon("chevron")}</span></summary>
        <ul class="dropdown-menu">
          <li><a href="/dives">${icon("notebook")}Dive Log</a></li>
          <li><a href="/dive-sites">${icon("mappin")}Dive Sites</a></li>
          <li><a href="/dive-routes">${icon("route")}Dive Routes</a></li>
          <li><a href="/diving-centers">${icon("building")}Diving Centers</a></li>
          <li><a href="/dive-trips">${icon("calendar")}Dive Trips</a></li>
          <li><a href="/resources/tools/mod">${icon("calculator")}Tools</a></li>
          <li><a href="/resources/diving-organizations">${icon("award")}Diving Organizations</a></li>
          <li><a href="/resources/tags">${icon("tags")}Tags</a></li>
        </ul>
      </details>
      <details class="dropdown" name="navmenu">
        <summary title="Community" aria-label="Community">${icon("users")}<span class="chev">${icon("chevron")}</span></summary>
        <ul class="dropdown-menu">
          <li><a href="/leaderboard">${icon("trophy")}Leaderboard</a></li>
        </ul>
      </details>
      <details class="dropdown" name="navmenu">
        <summary title="Info" aria-label="Info">${icon("info")}<span class="chev">${icon("chevron")}</span></summary>
        <ul class="dropdown-menu">
          <li><a href="/about">${icon("info")}About</a></li>
          <li><a href="/blog/" aria-current="page">${icon("newspaper")}Blog</a></li>
          <li><a href="/api-docs">${icon("code")}API</a></li>
          <li><a href="/changelog">${icon("changelog")}Changelog</a></li>
          <li><a href="/help">${icon("help")}Help</a></li>
          <li><a href="/privacy">${icon("shield")}Privacy</a></li>
        </ul>
      </details>
    </div>
    <div class="nav-auth">
      <a class="btn btn-primary" href="/login">Login</a>
      <a class="btn btn-white" href="/register">Register</a>
    </div>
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
<script>
  // Progressive enhancement: antd dropdowns close on outside click and Escape;
  // details/summary alone only toggles via its own summary. Without this
  // script the menus still open and close via the summary buttons.
  (function () {
    function closeAll() {
      document.querySelectorAll('details[name="navmenu"][open]').forEach(function (d) {
        d.removeAttribute('open');
      });
    }
    document.addEventListener('click', function (event) {
      document.querySelectorAll('details[name="navmenu"][open]').forEach(function (d) {
        if (!d.contains(event.target)) d.removeAttribute('open');
      });
    });
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') closeAll();
    });
  })();
</script>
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
