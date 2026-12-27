import { readdir, readFile, writeFile, mkdir, unlink, rmdir } from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { loadPostFiles, publishedPosts } from "./blog/load-posts.mjs";
import { renderMarkdown } from "./blog/render-markdown.mjs";
import { renderArticlePage, renderIndexPage } from "./blog/render-html.mjs";
import { renderSitemap } from "./blog/sitemap.mjs";

export class BlogBuildError extends Error {
  constructor(errors) {
    super(errors.join("\n"));
    this.errors = errors;
  }
}

async function removeGeneratedArticle(blogDir, slug) {
  const dir = path.join(blogDir, slug);
  await unlink(path.join(dir, "index.html")).catch((error) => {
    if (error.code !== "ENOENT") throw error;
  });
  const left = await filenames(dir);
  if (left.size === 0) {
    await rmdir(dir).catch((error) => {
      if (error.code !== "ENOENT") throw error;
    });
  }
}

async function filenames(dir) {
  try {
    return new Set(await readdir(dir));
  } catch (error) {
    if (error.code !== "ENOENT") throw error;
    return new Set();
  }
}

export async function buildBlog({ contentDir, blogDir, sitemapPath }) {
  const names = (await readdir(contentDir)).filter((name) => name.endsWith(".md"));
  const entries = [];
  for (const filename of names) {
    entries.push({
      filename,
      text: await readFile(path.join(contentDir, filename), "utf8"),
    });
  }
  const { posts, errors } = loadPostFiles(entries);
  const slugs = new Set(posts.map((post) => post.slug));
  let blogEntries = [];
  try {
    blogEntries = await readdir(blogDir, { withFileTypes: true });
  } catch (error) {
    if (error.code !== "ENOENT") throw error;
  }
  for (const entry of blogEntries) {
    if (!entry.isDirectory() || entry.name === "images") continue;
    if (!slugs.has(entry.name)) {
      errors.push(`blog: public/blog/${entry.name}: no matching markdown file`);
      continue;
    }
    const contents = await readdir(path.join(blogDir, entry.name));
    const extra = contents.filter((name) => name !== "index.html");
    if (extra.length > 0) {
      errors.push(`blog: public/blog/${entry.name}: unexpected file ${extra[0]}`);
    }
  }
  const imageFiles = await filenames(path.join(blogDir, "images"));
  const rendered = [];
  for (const post of posts) {
    if (post.image && !imageFiles.has(post.image)) {
      errors.push(`blog: ${post.path}: missing image ${post.image}`);
    }
    try {
      rendered.push({ post, html: renderMarkdown(post, imageFiles) });
    } catch (error) {
      errors.push(error.message);
    }
  }
  if (errors.length > 0) throw new BlogBuildError(errors);

  await mkdir(blogDir, { recursive: true });
  const published = publishedPosts(posts);
  await writeFile(path.join(blogDir, "index.html"), renderIndexPage(published));
  for (const item of rendered) {
    if (item.post.draft) {
      await removeGeneratedArticle(blogDir, item.post.slug);
      continue;
    }
    const dir = path.join(blogDir, item.post.slug);
    await mkdir(dir, { recursive: true });
    await writeFile(path.join(dir, "index.html"), renderArticlePage(item.post, item.html));
  }
  await writeFile(sitemapPath, renderSitemap(published));
}

const invoked = process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href;
if (invoked) {
  const root = process.cwd();
  buildBlog({
    contentDir: path.join(root, "content/blog"),
    blogDir: path.join(root, "public/blog"),
    sitemapPath: path.join(root, "public/blog/sitemap.xml"),
  }).catch((error) => {
    console.error(error.message);
    process.exit(1);
  });
}
