const SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const DATE = /^(\d{4})-(\d{2})-(\d{2})$/;
const IMAGE_NAME = /^[A-Za-z0-9._-]+$/;
const KEYS = new Set(["title", "slug", "date", "description", "draft", "image", "imageAlt"]);

function fail(path, problem) {
  throw new Error(`blog: ${path}: ${problem}`);
}

export function parsePost(filename, text) {
  const path = `content/blog/${filename}`;
  if (!filename.endsWith(".md")) fail(path, "filename must end in .md");
  const slug = filename.slice(0, -3);
  if (!SLUG.test(slug)) fail(path, "slug must be lowercase words separated by hyphens");
  if (!text.startsWith("---\n")) fail(path, "missing frontmatter");
  const end = text.indexOf("\n---\n", 3);
  if (end === -1) fail(path, "frontmatter is not closed");
  const data = {};
  for (const line of text.slice(4, end).split("\n")) {
    if (line.trim() === "") continue;
    const match = /^([A-Za-z]+):\s*(.*)$/.exec(line);
    if (!match) fail(path, `bad frontmatter line: ${line}`);
    if (!KEYS.has(match[1])) fail(path, `unknown frontmatter key: ${match[1]}`);
    let value = match[2].trim();
    if (value.length >= 2 && value.startsWith('"') && value.endsWith('"')) {
      value = value.slice(1, -1);
    }
    if (data[match[1]] !== undefined) fail(path, `duplicate frontmatter key: ${match[1]}`);
    data[match[1]] = value;
  }
  if (!data.title) fail(path, "missing title");
  if (!data.slug) fail(path, "missing slug");
  if (!SLUG.test(data.slug)) fail(path, "slug must be lowercase words separated by hyphens");
  if (data.slug !== slug) fail(path, "slug must match the filename");
  if (!data.description) fail(path, "missing description");
  if (!data.date) fail(path, "missing date");
  const dateMatch = DATE.exec(data.date);
  if (!dateMatch) fail(path, "date must be YYYY-MM-DD");
  const year = Number(dateMatch[1]);
  const month = Number(dateMatch[2]);
  const day = Number(dateMatch[3]);
  const utc = new Date(Date.UTC(year, month - 1, day));
  if (
    utc.getUTCFullYear() !== year ||
    utc.getUTCMonth() !== month - 1 ||
    utc.getUTCDate() !== day
  ) {
    fail(path, "date must be YYYY-MM-DD");
  }
  let draft = false;
  if (data.draft !== undefined) {
    if (data.draft !== "true" && data.draft !== "false") {
      fail(path, "draft must be true or false");
    }
    draft = data.draft === "true";
  }
  if (data.image !== undefined && !IMAGE_NAME.test(data.image)) {
    fail(path, "image must be a filename");
  }
  if (data.imageAlt !== undefined && !data.image) {
    fail(path, "imageAlt requires image");
  }
  if (data.imageAlt !== undefined && data.imageAlt === "") {
    fail(path, "imageAlt must not be empty");
  }
  return {
    slug: data.slug,
    title: data.title,
    date: data.date,
    description: data.description,
    draft,
    image: data.image ?? null,
    imageAlt: data.imageAlt ?? null,
    body: text.slice(end + 5),
    path,
  };
}

export function loadPostFiles(entries) {
  const posts = [];
  const errors = [];
  for (const entry of entries) {
    try {
      posts.push(parsePost(entry.filename, entry.text));
    } catch (error) {
      errors.push(error.message);
    }
  }
  return { posts, errors };
}

export function publishedPosts(posts) {
  return posts
    .filter((post) => !post.draft)
    .sort((a, b) => {
      if (a.date !== b.date) return a.date < b.date ? 1 : -1;
      if (a.slug < b.slug) return -1;
      if (a.slug > b.slug) return 1;
      return 0;
    });
}
