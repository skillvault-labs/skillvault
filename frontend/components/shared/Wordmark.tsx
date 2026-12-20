import Link from 'next/link';

export function Wordmark({ href = '/' }: { href?: string }) {
  return (
    <Link href={href} className="inline-flex items-baseline gap-0.5 text-[1.0625rem] font-semibold tracking-tight" aria-label="SkillVault home">
      Skill<span className="font-serif text-[1.25rem] font-normal italic">Vault</span>
    </Link>
  );
}
