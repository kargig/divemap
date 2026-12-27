import { marked } from "marked";

const HTML_TAG = /<[A-Za-z!/?]/;

export function escapeHtml(value) {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function resolveImage(href) {
  const prefix = "/blog/images/";
  if (href.startsWith(prefix)) {
    const name = href.slice(prefix.length);
    if (name && !name.includes("/")) return { src: href, name };
  }
  const relative = href.startsWith("./") ? href.slice(2) : href;
  if (relative && !relative.includes("/") && !relative.includes(":")) {
    return { src: `${prefix}${relative}`, name: relative };
  }
  return null;
}

function allowedLink(href) {
  if (href.startsWith("/") && !href.startsWith("//")) return true;
  if (/^https?:\/\//i.test(href)) return true;
  if (/^mailto:/i.test(href)) return true;
  return false;
}

export function renderMarkdown(post, files) {
  if (HTML_TAG.test(post.body)) {
    throw new Error(`blog: ${post.path}: raw HTML is not allowed`);
  }
  const renderer = new marked.Renderer();
  renderer.image = ({ href, title, text }) => {
    const resolved = resolveImage(href);
    if (!resolved) {
      throw new Error(`blog: ${post.path}: image must live in /blog/images/`);
    }
    if (!files.has(resolved.name)) {
      throw new Error(`blog: ${post.path}: missing image ${resolved.name}`);
    }
    const titleAttr = title ? ` title="${escapeHtml(title)}"` : "";
    return `<img src="${escapeHtml(resolved.src)}" alt="${escapeHtml(text)}"${titleAttr}>`;
  };
  renderer.link = ({ href, title, text }) => {
    if (!allowedLink(href)) {
      throw new Error(`blog: ${post.path}: link must be http(s), mailto, or a site path`);
    }
    const titleAttr = title ? ` title="${escapeHtml(title)}"` : "";
    return `<a href="${escapeHtml(href)}"${titleAttr}>${escapeHtml(text)}</a>`;
  };
  return marked.parse(post.body, { renderer, gfm: true, breaks: false });
}
