/** Builds evidence links that can only ever point at https://github.com. Returns null for unsafe input. */
const SEG = /^[A-Za-z0-9_.-]{1,100}$/;
const SHA = /^[0-9a-f]{7,40}$/i;

export function githubRepoUrl(owner?: string | null, repo?: string | null): string | null {
  if (!owner || !repo || !SEG.test(owner) || !SEG.test(repo)) return null;
  return `https://github.com/${owner}/${repo}`;
}

export function githubCommitUrl(owner?: string | null, repo?: string | null, sha?: string | null): string | null {
  const base = githubRepoUrl(owner, repo);
  if (!base || !sha || !SHA.test(sha)) return null;
  return `${base}/commit/${sha}`;
}

export function githubBlobUrl(opts: { owner?: string | null; repo?: string | null; sha?: string | null; path: string; start?: number; end?: number }): string | null {
  const base = githubRepoUrl(opts.owner, opts.repo);
  if (!base || !opts.sha || !SHA.test(opts.sha)) return null;
  const clean = opts.path.replace(/^\/+/, '');
  if (!clean || clean.split('/').some((s) => s === '..' || s === '.' || s === '')) return null;
  const path = clean.split('/').map(encodeURIComponent).join('/');
  const s = Number.isInteger(opts.start) && opts.start! > 0 ? opts.start : undefined;
  const e = Number.isInteger(opts.end) && opts.end! >= (s ?? 0) ? opts.end : undefined;
  const anchor = s ? (e && e !== s ? `#L${s}-L${e}` : `#L${s}`) : '';
  return `${base}/blob/${opts.sha}/${path}${anchor}`;
}

/** Parse `https://github.com/{owner}/{repo}` (optionally .git / trailing path). */
export function parseGithubUrl(input: string): { owner: string; repo: string } | null {
  let url: URL;
  try { url = new URL(input.trim()); } catch { return null; }
  if (url.protocol !== 'https:' || (url.hostname !== 'github.com' && url.hostname !== 'www.github.com')) return null;
  const [owner, rawRepo] = url.pathname.split('/').filter(Boolean);
  const repo = rawRepo?.replace(/\.git$/, '');
  if (!owner || !repo || !SEG.test(owner) || !SEG.test(repo)) return null;
  return { owner, repo };
}
