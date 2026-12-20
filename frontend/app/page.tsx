import Link from 'next/link';
import { Button } from '@/components/shared/Button';
import { Wordmark } from '@/components/shared/Wordmark';
import { StatusIndicator } from '@/components/shared/Status';

const STEPS = [
  { n: '01', title: 'Import a repository', body: 'Paste a public GitHub URL. SkillVault pins the current commit so every claim refers to code that will not change underneath it.' },
  { n: '02', title: 'Evidence is extracted', body: 'An AI analysis reads the code and proposes competencies, each linked to specific files and line ranges. Authorship that cannot be confirmed is marked unknown.' },
  { n: '03', title: 'You defend it', body: 'An adaptive interview asks about your own implementation, and a practical assessment checks that you can apply the skill. Both are reviewed statically; code is not executed.' },
  { n: '04', title: 'A record you control', body: 'Scores come from a fixed weighting of the evidence. Nothing is published unless you explicitly choose to share it.' },
];

const AUDIENCES = [
  { title: 'Students', body: 'Coursework and side projects become evidence. Show what you built, not a list of keywords.' },
  { title: 'Developers', body: 'AI-assisted code is fine. What matters is whether you understand it, and the interview checks exactly that.' },
  { title: 'Recruiters', body: 'Every claim links to a file, a line range and a commit. Provisional and verified skills are always labelled differently.' },
];

export default function Landing() {
  return (
    <div className="min-h-screen">
      <header className="page flex items-center justify-between py-6">
        <Wordmark />
        <nav aria-label="Account" className="flex items-center gap-5 text-sm">
          <Link href="/login" className="hover:text-accent">Sign in</Link>
        </nav>
      </header>

      <main id="main">
        <section className="page grid-12 border-t border-ink pb-20 pt-16 md:pt-24">
          <div className="col-span-4 md:col-span-8 lg:col-span-9">
            <p className="eyebrow">Prove what you know. Not what you claim.</p>
            <h1 className="mt-6 font-serif text-[3.25rem] leading-[1.02] tracking-tight md:text-[5.5rem]">Your work speaks.<br />Now prove it.</h1>
            <p className="mt-8 max-w-2xl text-lg text-muted">SkillVault turns real GitHub repositories into a skill record backed by file-and-line evidence, then checks that you understand the code with an interview and a practical assessment.</p>
            <Button asChild size="lg" className="mt-10"><Link href="/register">Create your record</Link></Button>
          </div>
        </section>

        <section aria-labelledby="how-h" className="page pb-20">
          <h2 id="how-h" className="border-b border-ink pb-3 text-lg font-semibold tracking-tight">How it works</h2>
          <ol className="grid-12 gap-y-10 pt-8">
            {STEPS.map((s) => (
              <li key={s.n} className="col-span-4 md:col-span-4 lg:col-span-3">
                <p className="num font-mono text-sm text-muted">{s.n}</p>
                <h3 className="mt-2 text-base font-semibold">{s.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-muted">{s.body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section aria-labelledby="example-h" className="page grid-12 gap-y-6 pb-20">
          <div className="col-span-4 md:col-span-8 lg:col-span-4">
            <h2 id="example-h" className="text-lg font-semibold tracking-tight">What a record looks like</h2>
            <p className="mt-2 text-sm text-muted">Each competency shows where the evidence is, who wrote it as far as can be told, and whether it has been defended.</p>
          </div>
          <figure className="col-span-4 border border-rule bg-surface md:col-span-8 lg:col-span-8">
            <figcaption className="flex justify-between border-b border-rule px-5 py-3 text-sm">
              <span className="font-medium">Illustrative example</span>
              <span className="text-muted">Not real candidate data</span>
            </figcaption>
            <table className="w-full text-left text-sm">
              <caption className="sr-only">Illustrative example of a SkillVault competency record</caption>
              <thead className="border-b border-ink"><tr><th scope="col" className="eyebrow px-5 py-2 font-normal">Competency</th><th scope="col" className="eyebrow py-2 pr-5 font-normal">Evidence</th><th scope="col" className="eyebrow py-2 pr-5 font-normal">Status</th></tr></thead>
              <tbody>
                <tr className="border-b border-rule"><td className="px-5 py-3 font-medium">REST API design</td><td className="py-3 pr-5 font-mono text-[0.8125rem]">api/routes/orders.py<span className="text-muted">:14–88</span></td><td className="py-3 pr-5"><StatusIndicator status="interview_verified" /></td></tr>
                <tr className="border-b border-rule"><td className="px-5 py-3 font-medium">Database migrations</td><td className="py-3 pr-5 font-mono text-[0.8125rem]">db/migrations/0004_index.sql<span className="text-muted">:1–22</span></td><td className="py-3 pr-5"><StatusIndicator status="provisional" /></td></tr>
                <tr><td className="px-5 py-3 font-medium">Unit testing</td><td className="py-3 pr-5 text-muted">No file-level evidence</td><td className="py-3 pr-5"><StatusIndicator status="insufficient_evidence" /></td></tr>
              </tbody>
            </table>
          </figure>
        </section>

        <section aria-labelledby="who-h" className="page pb-24">
          <h2 id="who-h" className="border-b border-ink pb-3 text-lg font-semibold tracking-tight">Who it is for</h2>
          <div className="grid-12 gap-y-8 pt-8">
            {AUDIENCES.map((a) => (
              <div key={a.title} className="col-span-4 md:col-span-4 lg:col-span-4">
                <h3 className="font-serif text-2xl">{a.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-muted">{a.body}</p>
              </div>
            ))}
          </div>
        </section>
      </main>

      <footer className="page flex flex-wrap justify-between gap-4 border-t border-rule py-6 text-sm text-muted">
        <span>SkillVault · AWS Winter Hacks 2026</span>
        <span>Scores support, not replace, human judgement.</span>
      </footer>
    </div>
  );
}
