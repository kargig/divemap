function urlEntry(loc, lastmod) {
  const modified = lastmod ? `\n    <lastmod>${lastmod}</lastmod>` : "";
  return `  <url>\n    <loc>${loc}</loc>${modified}\n  </url>`;
}

export function renderSitemap(posts) {
  const entries = [urlEntry("https://divemap.blue/blog/", posts[0]?.date)];
  for (const post of posts) {
    entries.push(urlEntry(`https://divemap.blue/blog/${post.slug}/`, post.date));
  }
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${entries.join("\n")}\n</urlset>\n`;
}
