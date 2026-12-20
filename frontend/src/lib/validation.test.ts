import { describe, expect, it } from 'vitest';
import {
  buildPinnedGitHubUrl,
  parseGitHubRepoUrl,
  validateEmail,
  validatePassword,
} from './validation';

describe('parseGitHubRepoUrl', () => {
  it('accepts canonical public GitHub URLs and strips .git/trailing slash', () => {
    const res = parseGitHubRepoUrl('https://github.com/skillvault-labs/skillvault.git/');
    expect(res).toEqual({
      valid: true,
      canonicalUrl: 'https://github.com/skillvault-labs/skillvault',
      owner: 'skillvault-labs',
      repo: 'skillvault',
    });
  });

  it('rejects non-HTTPS, non-GitHub, and subpath URLs', () => {
    expect(parseGitHubRepoUrl('').valid).toBe(false);
    expect(parseGitHubRepoUrl('http://github.com/owner/repo').valid).toBe(false);
    expect(parseGitHubRepoUrl('https://gitlab.com/owner/repo').valid).toBe(false);
    expect(parseGitHubRepoUrl('https://github.com/owner/repo/tree/main').valid).toBe(false);
  });
});

describe('validateEmail & validatePassword', () => {
  it('validates email format', () => {
    expect(validateEmail('')).toBeTruthy();
    expect(validateEmail('not-an-email')).toBeTruthy();
    expect(validateEmail('engineer@skillvault.dev')).toBeNull();
  });

  it('enforces Cognito-style password complexity', () => {
    expect(validatePassword('short')).toBeTruthy();
    expect(validatePassword('alllowercase1')).toBeTruthy();
    expect(validatePassword('ALLUPPERCASE1')).toBeTruthy();
    expect(validatePassword('NoNumbersHere')).toBeTruthy();
    expect(validatePassword('StrongPass123')).toBeNull();
  });
});

describe('buildPinnedGitHubUrl', () => {
  it('builds a pinned blob URL with line range', () => {
    const sha = 'a'.repeat(40);
    expect(
      buildPinnedGitHubUrl('https://github.com/skillvault-labs/skillvault', sha, 'backend/app.py', 10, 24),
    ).toBe(`https://github.com/skillvault-labs/skillvault/blob/${sha}/backend/app.py#L10-L24`);
  });

  it('returns null for missing or non-hex commit SHAs', () => {
    expect(buildPinnedGitHubUrl('https://github.com/a/b', 'main', 'index.ts')).toBeNull();
    expect(buildPinnedGitHubUrl('https://github.com/a/b', null, 'index.ts')).toBeNull();
  });
});
