const GITHUB_URL_RE = /^https:\/\/github\.com\/([A-Za-z0-9_.-]+)\/([A-Za-z0-9_.-]+?)(?:\.git)?\/?$/;

export function parseGitHubRepoUrl(input: string): { valid: true; canonicalUrl: string; owner: string; repo: string } | { valid: false; error: string } {
  const trimmed = input.trim();
  if (!trimmed) {
    return { valid: false, error: 'Enter a public GitHub repository URL.' };
  }
  const match = GITHUB_URL_RE.exec(trimmed);
  if (!match) {
    return {
      valid: false,
      error: 'Use a canonical public URL such as https://github.com/owner/repository.',
    };
  }
  const [, owner, repo] = match;
  if (owner === '.' || owner === '..' || repo === '.' || repo === '..') {
    return { valid: false, error: 'Invalid GitHub owner or repository name.' };
  }
  return {
    valid: true,
    canonicalUrl: `https://github.com/${owner}/${repo}`,
    owner,
    repo,
  };
}

export function validateEmail(email: string): string | null {
  const trimmed = email.trim();
  if (!trimmed) return 'Email address is required.';
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmed)) return 'Enter a valid email address.';
  return null;
}

export function validatePassword(password: string): string | null {
  if (!password) return 'Password is required.';
  if (password.length < 8) return 'Password must be at least 8 characters.';
  if (!/[A-Z]/.test(password)) return 'Include at least one uppercase letter.';
  if (!/[a-z]/.test(password)) return 'Include at least one lowercase letter.';
  if (!/[0-9]/.test(password)) return 'Include at least one number.';
  return null;
}

export function buildPinnedGitHubUrl(
  repositoryUrl: string,
  commitSha: string | null | undefined,
  filePath: string,
  startLine?: number,
  endLine?: number,
): string | null {
  const parsed = parseGitHubRepoUrl(repositoryUrl);
  if (!parsed.valid || !commitSha || !/^[0-9a-f]{40}$/i.test(commitSha)) {
    return null;
  }
  const cleanPath = filePath.replace(/^\/+/, '').split('/').map(encodeURIComponent).join('/');
  let anchor = '';
  if (typeof startLine === 'number' && startLine >= 1) {
    anchor = typeof endLine === 'number' && endLine > startLine ? `#L${startLine}-L${endLine}` : `#L${startLine}`;
  }
  return `https://github.com/${parsed.owner}/${parsed.repo}/blob/${commitSha}/${cleanPath}${anchor}`;
}

export function formatRelativeDate(iso: string | null | undefined): string {
  if (!iso) return '—';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '—';
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
}

export function isVerifiedStatus(status: string): boolean {
  return (
    status === 'verified' ||
    status === 'assessment_verified' ||
    status === 'interview_verified' ||
    status === 'evidence_validated'
  );
}

export function formatStatusLabel(status: string): string {
  return status.replace(/_/g, ' ');
}

export function makeIdempotencyKey(prefix: string): string {
  const rand =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;
  return `${prefix}-${rand}`.slice(0, 120);
}
