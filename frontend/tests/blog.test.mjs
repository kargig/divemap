import { describe, test, expect } from 'vitest';
import { mkdtemp, mkdir, readFile, writeFile, copyFile, rm, stat } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { parsePost, loadPostFiles, publishedPosts } from '../scripts/blog/load-posts.mjs';
import { renderMarkdown } from '../scripts/blog/render-markdown.mjs';
import { renderIndexPage, renderArticlePage } from '../scripts/blog/render-html.mjs';
import { renderSitemap } from '../scripts/blog/sitemap.mjs';
import { buildBlog, BlogBuildError } from '../scripts/build-blog.mjs';

const POST = `---
title: "Hello"
slug: hello-world
date: 2026-10-04
description: A short post
---
Body text.
`;

describe('blog post frontmatter', () => {
  test('parsePost strips quotes and reads required fields', () => {
    const post = parsePost('hello-world.md', POST);
    expect(post.slug).toBe('hello-world');
    expect(post.title).toBe('Hello');
    expect(post.date).toBe('2026-10-04');
    expect(post.draft).toBe(false);
    expect(post.body).toBe('Body text.\n');
  });

  test('parsePost rejects a missing description, a bad date, and a slug mismatch', () => {
    expect(() => parsePost('hello-world.md', POST.replace('description: A short post\n', ''))).toThrow(
      /missing description/
    );
    expect(() => parsePost('hello-world.md', POST.replace('2026-10-04', '2026-02-31'))).toThrow(/date/);
    expect(() => parsePost('hello-world.md', POST.replace('slug: hello-world', 'slug: other'))).toThrow(
      /slug must match the filename/
    );
    expect(() => parsePost('Bad_Slug.md', POST)).toThrow(/slug/);
  });

  test('parsePost reads imageAlt and rejects it without an image or when empty', () => {
    const withAlt = POST.replace(
      'description: A short post\n',
      'description: A short post\nimage: hero.png\nimageAlt: A team\n'
    );
    expect(parsePost('hello-world.md', withAlt).imageAlt).toBe('A team');
    expect(() =>
      parsePost('hello-world.md', POST.replace('description: A short post\n', 'description: A short post\nimageAlt: A team\n'))
    ).toThrow(/imageAlt requires image/);
    expect(() =>
      parsePost(
        'hello-world.md',
        POST.replace('description: A short post\n', 'description: A short post\nimage: hero.png\nimageAlt:\n')
      )
    ).toThrow(/imageAlt must not be empty/);
  });

  test('publishedPosts skips drafts and sorts by date then slug', () => {
    const posts = [
      { slug: 'b', date: '2026-01-01', draft: false },
      { slug: 'a', date: '2026-01-01', draft: false },
      { slug: 'new', date: '2026-05-01', draft: false },
      { slug: 'hidden', date: '2026-06-01', draft: true },
    ];
    expect(publishedPosts(posts).map((post) => post.slug)).toEqual(['new', 'a', 'b']);
  });

  test('loadPostFiles collects more than one error', () => {
    const { errors } = loadPostFiles([
      { filename: 'Bad.md', text: POST },
      { filename: 'also-bad.md', text: 'no frontmatter' },
    ]);
    expect(errors.length).toBe(2);
  });
});

describe('blog markdown rendering', () => {
  test('renderMarkdown rewrites a local image and rejects remote images and raw HTML', () => {
    const post = parsePost('hello-world.md', `${POST}![diagram](diagram.png)\n`);
    const html = renderMarkdown(post, new Set(['diagram.png']));
    expect(html).toMatch(/src="\/blog\/images\/diagram\.png"/);
    expect(() =>
      renderMarkdown(parsePost('hello-world.md', `${POST}![](https://example.com/a.png)\n`), new Set())
    ).toThrow(/image must live in \/blog\/images\//);
    expect(() => renderMarkdown(parsePost('hello-world.md', `${POST}<div>nope</div>\n`), new Set())).toThrow(
      /raw HTML/
    );
    expect(() => renderMarkdown(parsePost('hello-world.md', `${POST}![x](missing.png)\n`), new Set())).toThrow(
      /missing image missing\.png/
    );
    const linked = renderMarkdown(parsePost('hello-world.md', `${POST}[a & b](https://divemap.blue/map)\n`), new Set());
    expect(linked).toMatch(/<a href="https:\/\/divemap\.blue\/map">a &amp; b<\/a>/);
  });
});

describe('blog html pages', () => {
  test('index page carries divemap chrome, dates, and json-ld', () => {
    const post = parsePost('hello-world.md', POST);
    const index = renderIndexPage([post]);
    expect(index).toMatch(/Hello/);
    expect(index).toMatch(/4 October 2026/);
    expect(index).toMatch(/href="\/blog\/hello-world\/"/);
    expect(index).toMatch(/"@type":"Blog"/);
    expect(index).toMatch(/og:site_name" content="Divemap"/);
    expect(index).toMatch(/Notes from the Divemap project on building an open source, map-first platform for scuba divers\./);
    expect(index).toMatch(/href="\/favicons\/favicon\.ico"/);
    expect(index).toMatch(/\/arts\/starfish-2\.svg/);
    expect(index).toMatch(/aria-label="Map"/);
    expect(index).toMatch(/title="Dive \/ Explore"/);
    expect(index).toMatch(/href="\/resources\/diving-organizations"/);
    expect(index).toMatch(/Diving Organizations<\/a>/);
    expect(index).toMatch(/title="Community"/);
    expect(index).toMatch(/href="\/leaderboard"/);
    expect(index).toMatch(/Leaderboard<\/a>/);
    expect(index).toMatch(/<details class="dropdown" name="navmenu">/);
    expect(index).toMatch(/details\[name="navmenu"\]\[open\]/);
    expect(index).toMatch(/href="\/blog\/" aria-current="page"/);
    expect(index).toMatch(/href="\/login"/);
    expect(index).toMatch(/href="\/register"/);
    expect(index).not.toMatch(/cookie-consent/);
    expect(index).not.toMatch(/nav-hamburger/);
    const empty = renderIndexPage([]);
    expect(empty).toMatch(/No posts yet\./);
  });

  test('article page renders the post with canonical url and open graph tags', () => {
    const post = parsePost('hello-world.md', POST);
    const article = renderArticlePage(post, '<p>Body text.</p>\n');
    expect(article).toMatch(/<h1>Hello<\/h1>/);
    expect(article).toMatch(/og:type" content="article"/);
    expect(article).toMatch(/rel="canonical" href="https:\/\/divemap\.blue\/blog\/hello-world\/"/);
    expect(article).toMatch(/divemap_logo_domain_top5_extend\.webp/);
    expect(article).not.toMatch(/class="hero"/);
    const picturedPost = { ...post, image: 'hero.png', imageAlt: 'A dive site' };
    const picturedIndex = renderIndexPage([picturedPost]);
    expect(picturedIndex).toMatch(/class="card-media"/);
    expect(picturedIndex).toMatch(/src="\/blog\/images\/hero\.png"/);
    const parsed = parsePost('hello-world.md', POST);
    const plainIndex = renderIndexPage([parsed]);
    expect(plainIndex).not.toMatch(/class="card-media"/);
    const pictured = renderArticlePage(picturedPost, '<p>Body text.</p>\n');
    expect(pictured).toMatch(
      /<figure class="hero"><img src="\/blog\/images\/hero\.png" alt="A dive site"><\/figure>/
    );
    expect(pictured).not.toMatch(/og:image:width/);
  });
});

describe('blog sitemap', () => {
  test('renderSitemap lists the blog index and every post with lastmod', () => {
    const xml = renderSitemap([{ slug: 'hello-world', date: '2026-10-04' }]);
    expect(xml).toMatch(/<loc>https:\/\/divemap\.blue\/blog\/<\/loc>/);
    expect(xml).toMatch(/<loc>https:\/\/divemap\.blue\/blog\/hello-world\/<\/loc>/);
    expect(xml).toMatch(/<lastmod>2026-10-04<\/lastmod>/);
    expect(xml).toMatch(/xmlns="http:\/\/www\.sitemaps\.org\/schemas\/sitemap\/0\.9"/);
  });
});

describe('buildBlog', () => {
  test('writes nothing when an orphan directory exists', async () => {
    const root = await mkdtemp(path.join(tmpdir(), 'blog-'));
    const contentDir = path.join(root, 'content');
    const blogDir = path.join(root, 'blog');
    const sitemapPath = path.join(root, 'sitemap.xml');
    await mkdir(contentDir, { recursive: true });
    await mkdir(path.join(blogDir, 'images'), { recursive: true });
    await mkdir(path.join(blogDir, 'stale'), { recursive: true });
    await writeFile(path.join(contentDir, 'hello-world.md'), POST);
    let thrown;
    try {
      await buildBlog({ contentDir, blogDir, sitemapPath });
    } catch (error) {
      thrown = error;
    }
    expect(thrown).toBeInstanceOf(BlogBuildError);
    expect(thrown.message).toMatch(/stale/);
    await expect(stat(sitemapPath)).rejects.toMatchObject({ code: 'ENOENT' });
    await rm(root, { recursive: true });
  });

  test('deletes generated html for a draft and keeps it out of index and sitemap', async () => {
    const root = await mkdtemp(path.join(tmpdir(), 'blog-draft-'));
    const contentDir = path.join(root, 'content');
    const blogDir = path.join(root, 'blog');
    const sitemapPath = path.join(root, 'sitemap.xml');
    const draft = POST.replace('slug: hello-world', 'slug: hidden-post').replace(
      'description: A short post\n',
      'description: A short post\ndraft: true\n'
    );
    const absent = POST.replace('slug: hello-world', 'slug: absent-draft').replace(
      'description: A short post\n',
      'description: A short post\ndraft: true\n'
    );
    await mkdir(path.join(blogDir, 'hidden-post'), { recursive: true });
    await writeFile(path.join(blogDir, 'hidden-post', 'index.html'), '<p>old</p>');
    await mkdir(contentDir);
    await writeFile(path.join(contentDir, 'hidden-post.md'), draft);
    await writeFile(path.join(contentDir, 'absent-draft.md'), absent);
    await buildBlog({ contentDir, blogDir, sitemapPath });
    await expect(stat(path.join(blogDir, 'hidden-post'))).rejects.toMatchObject({ code: 'ENOENT' });
    await expect(stat(path.join(blogDir, 'absent-draft'))).rejects.toMatchObject({ code: 'ENOENT' });
    const index = await readFile(path.join(blogDir, 'index.html'), 'utf8');
    const sitemap = await readFile(sitemapPath, 'utf8');
    expect(index).not.toMatch(/hidden-post|absent-draft/);
    expect(sitemap).not.toMatch(/hidden-post|absent-draft/);
    await rm(root, { recursive: true });
  });

  test('renders the why-i-built-divemap article end to end', async () => {
    const root = await mkdtemp(path.join(tmpdir(), 'blog-post-'));
    const blogDir = path.join(root, 'blog');
    const sitemapPath = path.join(root, 'sitemap.xml');
    await mkdir(path.join(blogDir, 'images'), { recursive: true });
    await copyFile(
      'public/blog/images/porto-ennea-dive-route.webp',
      path.join(blogDir, 'images', 'porto-ennea-dive-route.webp')
    );
    await copyFile(
      'public/blog/images/divemap-dive-sites-map.png',
      path.join(blogDir, 'images', 'divemap-dive-sites-map.png')
    );
    await buildBlog({
      contentDir: 'content/blog',
      blogDir,
      sitemapPath,
    });
    const html = await readFile(path.join(blogDir, 'why-i-built-divemap', 'index.html'), 'utf8');
    expect(html).toMatch(/Why I built Divemap, a platform for scuba divers/);
    expect(html).toMatch(/datetime="2026-12-26"/);
    expect(html).toMatch(/26 December 2026/);
    expect(html).toMatch(/rel="canonical" href="https:\/\/divemap\.blue\/blog\/why-i-built-divemap\/"/);
    expect(html).toMatch(/"@type":"BlogPosting"/);
    expect(html).toMatch(/class="hero"><img src="\/blog\/images\/porto-ennea-dive-route\.webp"/);
    expect(html).toMatch(/src="\/blog\/images\/divemap-dive-sites-map\.png"/);
    expect(html).toMatch(/class="language-sql"/);
    expect(html).toMatch(/ST_Distance_Sphere/);
    expect(html).toMatch(/href="https:\/\/divemap\.blue"/);
    expect(html).not.toMatch(/&lt;img/);
    const index = await readFile(path.join(blogDir, 'index.html'), 'utf8');
    expect(index).toMatch(/href="\/blog\/why-i-built-divemap\/"/);
    const sitemap = await readFile(sitemapPath, 'utf8');
    expect(sitemap).toMatch(/<loc>https:\/\/divemap\.blue\/blog\/why-i-built-divemap\/<\/loc>/);
    expect(sitemap).toMatch(/<loc>https:\/\/divemap\.blue\/blog\/<\/loc>/);
    await rm(root, { recursive: true });
  });

  test('robots.txt points to the blog sitemap', async () => {
    const robots = await readFile('public/robots.txt', 'utf8');
    expect(robots).toMatch(/Sitemap: https:\/\/divemap\.blue\/sitemap\.xml/);
    expect(robots).toMatch(/Sitemap: https:\/\/divemap\.blue\/blog\/sitemap\.xml/);
  });
});
