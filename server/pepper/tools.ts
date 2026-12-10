/**
 * Pepper's read-only public-site agentic tools.
 *
 * Every tool reads ONLY already-public site content (published blog posts,
 * published HN digests, homepage projects, public fleet snapshot, and the
 * collaborative dog house). Drafts and private/Zeta data are never exposed.
 */
import { existsSync, readdirSync, readFileSync } from 'fs';
import { join } from 'path';
import { publishedPosts } from '../blog/loader';
import { getFleet, fleetForChat } from './fleet';
import { describeWorld, marksBy, project } from './world';

const ROOT = join(import.meta.dir, '..', '..');
const HN_DIR = join(ROOT, 'content', 'digests', 'hn');

export interface ToolTrace {
  tool: string;
  label: string;
  gear: 'glasses' | 'hardhat' | null;
}

export interface ToolContext {
  visitorId: string;
  page: string;
}

/** Strip HTML markup cleanly into readable plain text for Pepper to reason over. */
export function htmlToPlainText(html: string): string {
  return html
    .replace(/<script[\s\S]*?<\/script>/gi, ' ')
    .replace(/<style[\s\S]*?<\/style>/gi, ' ')
    .replace(/<pre[\s\S]*?<\/pre>/gi, ' [code block] ')
    .replace(/<\/(p|div|h[1-6]|li|blockquote|section|article|tr)>/gi, '\n')
    .replace(/<br\s*\/?>/gi, '\n')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&nbsp;/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/[ \t]+/g, ' ')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
}

function extractHeadings(html: string): string[] {
  const out: string[] = [];
  for (const m of html.matchAll(/<h[23][^>]*>([\s\S]*?)<\/h[23]>/gi)) {
    const t = htmlToPlainText(m[1]).replace(/\s+/g, ' ').trim();
    if (t) out.push(t);
  }
  return out.slice(0, 14);
}

function snippetAround(text: string, terms: string[], maxLen = 420): string {
  const lower = text.toLowerCase();
  let bestIdx = -1;
  for (const t of terms) {
    const idx = lower.indexOf(t);
    if (idx >= 0 && (bestIdx < 0 || idx < bestIdx)) bestIdx = idx;
  }
  if (bestIdx < 0) return text.slice(0, maxLen).trim();
  const start = Math.max(0, bestIdx - 120);
  const end = Math.min(text.length, start + maxLen);
  const prefix = start > 0 ? '...' : '';
  const suffix = end < text.length ? '...' : '';
  return `${prefix}${text.slice(start, end).trim()}${suffix}`;
}

export function searchSite(query: string): string {
  const q = String(query || '').trim().toLowerCase();
  const terms = q.split(/[^a-z0-9_-]+/).filter(t => t.length >= 2).slice(0, 8);
  if (!terms.length) return 'No search terms provided.';

  type Hit = { score: number; kind: string; title: string; url: string; snippet: string };
  const hits: Hit[] = [];

  // 1. Published blog posts (never drafts)
  for (const post of publishedPosts()) {
    const body = htmlToPlainText(post.html);
    const hay = `${post.meta.title} ${post.meta.summary} ${(post.meta.tags || []).join(' ')} ${body}`.toLowerCase();
    let score = 0;
    for (const t of terms) {
      if (post.meta.title.toLowerCase().includes(t)) score += 6;
      if (post.meta.summary.toLowerCase().includes(t)) score += 4;
      if ((post.meta.tags || []).some(tag => tag.toLowerCase().includes(t))) score += 3;
      const occurrences = hay.split(t).length - 1;
      if (occurrences > 0) score += Math.min(5, occurrences);
    }
    if (score > 0) {
      hits.push({
        score,
        kind: 'blog_post',
        title: post.meta.title,
        url: `https://drose.io/blog/${post.meta.slug}`,
        snippet: `slug=${post.meta.slug} (${post.meta.publishedAt.slice(0, 10)}): ${snippetAround(body, terms, 340)}`,
      });
    }
  }

  // 2. Recent published HN digests (last 10)
  if (existsSync(HN_DIR)) {
    const days = readdirSync(HN_DIR).filter(d => /^\d{4}-\d{2}-\d{2}$/.test(d)).sort().reverse().slice(0, 10);
    for (const d of days) {
      try {
        const meta = JSON.parse(readFileSync(join(HN_DIR, d, 'meta.json'), 'utf-8'));
        if (meta.status !== 'published') continue;
        const htmlPath = join(HN_DIR, d, 'index.html');
        const body = existsSync(htmlPath) ? htmlToPlainText(readFileSync(htmlPath, 'utf-8')) : String(meta.summary || '');
        const hay = `${meta.title || ''} ${meta.summary || ''} ${body}`.toLowerCase();
        let score = 0;
        for (const t of terms) {
          const occ = hay.split(t).length - 1;
          if (occ > 0) score += Math.min(4, occ);
        }
        if (score > 0) {
          hits.push({
            score,
            kind: 'hn_digest',
            title: meta.title || `HN Brief ${d}`,
            url: `https://drose.io/digests/hn/${d}`,
            snippet: snippetAround(body, terms, 280),
          });
        }
      } catch { /* skip unreadable digest */ }
    }
  }

  if (!hits.length) return `No published posts or digests matched "${query}".`;
  hits.sort((a, b) => b.score - a.score);
  return hits.slice(0, 4).map((h, i) =>
    `${i + 1}. [${h.kind}] "${h.title}" (${h.url})\n   ${h.snippet}`
  ).join('\n\n');
}

export function readBlogPost(slug: string, focus?: string): string {
  const clean = String(slug || '').trim().replace(/^\/?blog\//, '').replace(/\/+$/, '');
  const post = publishedPosts().find(p => p.meta.slug === clean);
  if (!post) {
    const available = publishedPosts().slice(0, 10).map(p => p.meta.slug).join(', ');
    return `No published blog post found with slug "${clean}". Published slugs include: ${available}`;
  }
  const plain = htmlToPlainText(post.html);
  const headings = extractHeadings(post.html);
  const terms = String(focus || '').toLowerCase().split(/[^a-z0-9_-]+/).filter(t => t.length >= 2);
  const excerpt = terms.length ? snippetAround(plain, terms, 2600) : plain.slice(0, 2600);
  return [
    `Title: ${post.meta.title}`,
    `URL: https://drose.io/blog/${post.meta.slug}`,
    `Published: ${post.meta.publishedAt.slice(0, 10)}${post.meta.updatedAt ? ` (updated ${post.meta.updatedAt.slice(0, 10)})` : ''}`,
    post.meta.tags?.length ? `Tags: ${post.meta.tags.join(', ')}` : '',
    headings.length ? `Sections: ${headings.join(' | ')}` : '',
    `Summary: ${post.meta.summary}`,
    '',
    'Excerpt:',
    excerpt,
  ].filter(Boolean).join('\n');
}

export function readHnDigest(date?: string): string {
  if (!existsSync(HN_DIR)) return 'No HN digests available.';
  const days = readdirSync(HN_DIR).filter(d => /^\d{4}-\d{2}-\d{2}$/.test(d)).sort().reverse();
  const target = date && /^\d{4}-\d{2}-\d{2}$/.test(date.trim()) ? [date.trim()] : days.slice(0, 5);
  for (const d of target) {
    try {
      const metaPath = join(HN_DIR, d, 'meta.json');
      if (!existsSync(metaPath)) continue;
      const meta = JSON.parse(readFileSync(metaPath, 'utf-8'));
      if (meta.status !== 'published') continue;
      const htmlPath = join(HN_DIR, d, 'index.html');
      const body = existsSync(htmlPath) ? htmlToPlainText(readFileSync(htmlPath, 'utf-8')).slice(0, 2400) : '';
      return [
        `HN Brief (${d}): ${meta.title || d}`,
        `URL: https://drose.io/digests/hn/${d}`,
        meta.summary ? `Summary: ${meta.summary}` : '',
        body ? `\nStories:\n${body}` : '',
      ].filter(Boolean).join('\n');
    } catch { /* try next */ }
  }
  return 'No published HN digest found for that date.';
}

export const PEPPER_TOOL_DEFS = [
  {
    type: 'function' as const,
    function: {
      name: 'search_site',
      description: 'Search across David’s published blog posts and recent HN briefs by keyword to find specific posts, numbers, methods, or topics.',
      parameters: {
        type: 'object',
        additionalProperties: false,
        required: ['query'],
        properties: {
          query: { type: 'string', description: 'Short search query (2-5 keywords).' },
        },
      },
    },
  },
  {
    type: 'function' as const,
    function: {
      name: 'read_blog_post',
      description: 'Read the actual published text of one of David’s blog posts by slug, optionally focused around a topic.',
      parameters: {
        type: 'object',
        additionalProperties: false,
        required: ['slug', 'focus'],
        properties: {
          slug: { type: 'string', description: 'Blog post slug, e.g. fine-tuning-llms-practical-tips.' },
          focus: { anyOf: [{ type: 'string' }, { type: 'null' }], description: 'Optional keyword/topic to jump to inside the post, or null for the intro.' },
        },
      },
    },
  },
  {
    type: 'function' as const,
    function: {
      name: 'read_hn_digest',
      description: 'Read the latest (or a specific date YYYY-MM-DD) published daily Hacker News brief on drose.io.',
      parameters: {
        type: 'object',
        additionalProperties: false,
        required: ['date'],
        properties: {
          date: { anyOf: [{ type: 'string' }, { type: 'null' }], description: 'Optional YYYY-MM-DD date, or null for the latest published brief.' },
        },
      },
    },
  },
  {
    type: 'function' as const,
    function: {
      name: 'check_fleet',
      description: 'Check the live status of David’s public-repo coding agents and his recent public GitHub commits.',
      parameters: {
        type: 'object',
        additionalProperties: false,
        required: [],
        properties: {},
      },
    },
  },
  {
    type: 'function' as const,
    function: {
      name: 'inspect_dog_house',
      description: 'Inspect the detailed state of Pepper’s collaborative dog house, recent visitor gifts, and this visitor’s contributions.',
      parameters: {
        type: 'object',
        additionalProperties: false,
        required: [],
        properties: {},
      },
    },
  },
] as const;

export function traceForTool(name: string, args: Record<string, any>): ToolTrace {
  switch (name) {
    case 'search_site': {
      const q = String(args?.query || '').trim().slice(0, 28);
      return { tool: name, label: q ? `sniffing the site for “${q}”` : 'sniffing through the site', gear: 'glasses' };
    }
    case 'read_blog_post': {
      const slug = String(args?.slug || '').trim().replace(/^\/?blog\//, '').slice(0, 34);
      return { tool: name, label: slug ? `reading ${slug}` : 'reading a blog post', gear: 'glasses' };
    }
    case 'read_hn_digest':
      return { tool: name, label: 'checking today’s hn brief', gear: 'glasses' };
    case 'check_fleet':
      return { tool: name, label: 'peeking at david’s agent monitor', gear: 'glasses' };
    case 'inspect_dog_house':
      return { tool: name, label: 'checking the dog house blueprints', gear: 'hardhat' };
    default:
      return { tool: name, label: 'thinking…', gear: 'glasses' };
  }
}

export async function runPepperTool(
  name: string,
  args: Record<string, any>,
  ctx: ToolContext,
): Promise<string> {
  switch (name) {
    case 'search_site':
      return searchSite(String(args?.query || ''));
    case 'read_blog_post':
      return readBlogPost(String(args?.slug || ''), args?.focus ? String(args.focus) : undefined);
    case 'read_hn_digest':
      return readHnDigest(args?.date ? String(args.date) : undefined);
    case 'check_fleet': {
      const snap = await getFleet().catch(() => ({ updatedAt: null } as any));
      return fleetForChat(snap);
    }
    case 'inspect_dog_house': {
      const w = project();
      const mine = marksBy(ctx.visitorId);
      const recent = w.recent.slice(-5).map(r => `- ${r.text}`).join('\n');
      return [
        describeWorld(w),
        mine.length ? `\nThis visitor's marks:\n${mine.map(m => `- ${m}`).join('\n')}` : '',
        recent ? `\nRecent house activity:\n${recent}` : '',
      ].filter(Boolean).join('\n');
    }
    default:
      return `Unknown tool "${name}".`;
  }
}
