import { Link } from 'react-router-dom';
import {
  ArrowRight,
  ClipboardCheck,
  FileCode2,
  FolderGit2,
  MessageSquareText,
  ShieldCheck,
} from 'lucide-react';
import { BrandMark } from '../components/ui';

const WORKFLOW_STEPS = [
  {
    step: '01',
    title: 'Repository ingestion',
    detail: 'Public GitHub repositories are resolved to an immutable commit SHA and bounded source snapshot.',
  },
  {
    step: '02',
    title: 'Evidence extraction',
    detail: 'Two bounded Strands agents inspect architecture and cite exact file paths and line ranges.',
  },
  {
    step: '03',
    title: 'Adaptive defence',
    detail: 'Candidates defend implementation trade-offs tied to the pinned repository snapshot.',
  },
  {
    step: '04',
    title: 'Practical review',
    detail: 'Static rubric-based assessment evaluates submitted code and explanations without executing untrusted code.',
  },
  {
    step: '05',
    title: 'Evidence-backed portfolio',
    detail: 'Publish a scoped, revocable portfolio that distinguishes provisional evidence from verified skills.',
  },
];

const PILLARS = [
  {
    icon: FolderGit2,
    label: '01 / Intelligence',
    title: 'GitHub repository intelligence',
    description:
      'Every analysis pins to an immutable commit SHA on the repository default branch. Claims without matching file paths and line ranges fail deterministic validation.',
  },
  {
    icon: MessageSquareText,
    label: '02 / Defence',
    title: 'Adaptive AI project defence',
    description:
      'Repository-specific technical interviews ask candidates to justify decisions, failure modes, and trade-offs grounded directly in referenced source files.',
  },
  {
    icon: ClipboardCheck,
    label: '03 / Practice',
    title: 'Practical skill verification',
    description:
      'Static rubric reviews inspect text or code solutions against engineering criteria. Submitted code is never executed in the browser or backend runtime.',
  },
  {
    icon: ShieldCheck,
    label: '04 / Portfolio',
    title: 'Evidence-backed portfolios',
    description:
      'Share read-only portfolios using revocable tokens and explicit scopes. Private answers, access tokens, and raw repository source are never exposed publicly.',
  },
];

export function LandingPage() {
  return (
    <div className="min-h-screen bg-[#F7F6F2] text-[#171717]">
      {/* Navigation */}
      <header className="border-b border-[#E4E2DC]">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-8">
          <Link to="/" aria-label="SkillVault Home">
            <BrandMark />
          </Link>
          <nav aria-label="Primary navigation" className="hidden items-center gap-7 text-sm text-[#525252] md:flex">
            <a href="#workflow" className="hover:text-[#171717]">Workflow</a>
            <a href="#capabilities" className="hover:text-[#171717]">Capabilities</a>
            <a href="#technology" className="hover:text-[#171717]">Architecture</a>
          </nav>
          <div className="flex items-center gap-3">
            <Link
              to="/login"
              className="rounded-sm border border-[#E4E2DC] bg-white px-3.5 py-2 text-sm font-medium text-[#171717] hover:border-[#171717]"
            >
              Sign In
            </Link>
            <Link
              to="/register"
              className="rounded-sm bg-[#2447D5] px-3.5 py-2 text-sm font-medium text-white hover:bg-[#1C39B0]"
            >
              Get Started
            </Link>
          </div>
        </div>
      </header>

      <main>
        {/* Hero */}
        <section className="mx-auto max-w-6xl px-4 py-20 sm:px-8 lg:py-28">
          <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#737373]">
            Engineering competency verification
          </p>
          <h1 className="mt-5 max-w-4xl text-4xl font-semibold leading-[1.08] tracking-tight text-[#171717] sm:text-6xl">
            Prove what you know.
            <br />
            Not what you claim.
          </h1>
          <p className="mt-7 max-w-2xl text-lg leading-relaxed text-[#525252]">
            SkillVault pairs pinned GitHub source evidence with adaptive project defence and static practical assessments—producing auditable portfolios that separate repository signals from verified individual skill.
          </p>
          <div className="mt-10 flex flex-wrap items-center gap-4">
            <Link
              to="/register"
              className="inline-flex items-center gap-2 rounded-sm bg-[#2447D5] px-6 py-3 text-sm font-medium text-white hover:bg-[#1C39B0]"
            >
              <span>Get Started</span>
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
            <Link
              to="/login"
              className="inline-flex items-center rounded-sm border border-[#171717] bg-transparent px-6 py-3 text-sm font-medium text-[#171717] hover:bg-white"
            >
              Sign In
            </Link>
          </div>
        </section>

        {/* Product Workflow Visualization */}
        <section id="workflow" className="border-t border-[#E4E2DC] bg-white">
          <div className="mx-auto max-w-6xl px-4 py-20 sm:px-8">
            <div className="flex flex-col gap-4 border-b border-[#E4E2DC] pb-8 md:flex-row md:items-end md:justify-between">
              <div>
                <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#737373]">Workflow</p>
                <h2 className="mt-2 text-2xl font-semibold tracking-tight sm:text-3xl">
                  From public commit to auditable proof
                </h2>
              </div>
              <p className="max-w-md text-sm text-[#525252]">
                Repository evidence alone always remains provisional. Individual verification requires completing defence and practical review.
              </p>
            </div>

            <ol className="mt-10 grid gap-8 md:grid-cols-5">
              {WORKFLOW_STEPS.map((item) => (
                <li key={item.step} className="border-t border-[#171717] pt-4">
                  <span className="font-mono text-xs text-[#2447D5]">{item.step}</span>
                  <h3 className="mt-2 text-sm font-semibold text-[#171717]">{item.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-[#525252]">{item.detail}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Capabilities */}
        <section id="capabilities" className="border-t border-[#E4E2DC]">
          <div className="mx-auto max-w-6xl px-4 py-20 sm:px-8">
            <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#737373]">Capabilities</p>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight sm:text-3xl">
              Four layers of verification discipline
            </h2>

            <div className="mt-12 grid gap-px border border-[#E4E2DC] bg-[#E4E2DC] md:grid-cols-2">
              {PILLARS.map(({ icon: Icon, label, title, description }) => (
                <article key={title} className="bg-[#F7F6F2] p-8">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[11px] uppercase tracking-[0.12em] text-[#737373]">{label}</span>
                    <Icon className="h-4 w-4 text-[#171717]" aria-hidden="true" />
                  </div>
                  <h3 className="mt-5 text-xl font-semibold tracking-tight text-[#171717]">{title}</h3>
                  <p className="mt-3 text-sm leading-relaxed text-[#525252]">{description}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* Scoring Policy */}
        <section className="border-t border-[#E4E2DC] bg-white">
          <div className="mx-auto max-w-6xl px-4 py-20 sm:px-8">
            <div className="grid gap-12 lg:grid-cols-[1fr_1.4fr]">
              <div>
                <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#737373]">Methodology</p>
                <h2 className="mt-2 text-2xl font-semibold tracking-tight sm:text-3xl">
                  Canonical scoring weights
                </h2>
                <p className="mt-4 text-sm leading-relaxed text-[#525252]">
                  All scores are computed strictly server-side. Individual authorship is never inferred from repository text alone.
                </p>
              </div>
              <dl className="divide-y divide-[#E4E2DC] border-y border-[#E4E2DC]">
                {[
                  ['Practical assessments', '30%'],
                  ['Repository evidence', '25%'],
                  ['Project defence interview', '25%'],
                  ['Individual contributions', '10%'],
                  ['Engineering quality', '10%'],
                ].map(([label, weight]) => (
                  <div key={label} className="flex items-center justify-between py-4 text-sm">
                    <dt className="font-medium text-[#171717]">{label}</dt>
                    <dd className="font-mono tabular-nums text-[#2447D5]">{weight}</dd>
                  </div>
                ))}
              </dl>
            </div>
          </div>
        </section>

        {/* Technology */}
        <section id="technology" className="border-t border-[#E4E2DC]">
          <div className="mx-auto max-w-6xl px-4 py-20 sm:px-8">
            <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#737373]">Architecture</p>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight sm:text-3xl">
              AWS Bedrock and Strands Agents
            </h2>
            <div className="mt-10 grid gap-8 md:grid-cols-3">
              <div className="border-t border-[#171717] pt-5">
                <FileCode2 className="h-4 w-4 text-[#2447D5]" aria-hidden="true" />
                <h3 className="mt-3 text-base font-semibold">AWS Bedrock Mantle</h3>
                <p className="mt-2 text-sm leading-relaxed text-[#525252]">
                  All model inference executes exclusively on the authenticated backend via AWS Bedrock with stateless Responses API calls (<code>store: false</code>).
                </p>
              </div>
              <div className="border-t border-[#171717] pt-5">
                <FolderGit2 className="h-4 w-4 text-[#2447D5]" aria-hidden="true" />
                <h3 className="mt-3 text-base font-semibold">Strands Agents SDK</h3>
                <p className="mt-2 text-sm leading-relaxed text-[#525252]">
                  A supervisor orchestrates two bounded, tool-free agents for architecture inspection and competency evidence extraction, followed by deterministic validation.
                </p>
              </div>
              <div className="border-t border-[#171717] pt-5">
                <ShieldCheck className="h-4 w-4 text-[#2447D5]" aria-hidden="true" />
                <h3 className="mt-3 text-base font-semibold">Async AWS infrastructure</h3>
                <p className="mt-2 text-sm leading-relaxed text-[#525252]">
                  Amazon Cognito handles identity, SQS decouples analysis jobs with DLQ routing, and DynamoDB single-table storage persists versioned records.
                </p>
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-[#E4E2DC] bg-white">
        <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-8 text-sm text-[#737373] sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <BrandMark />
          <p>Evidence-backed competency verification. No fabricated claims.</p>
          <div className="flex items-center gap-5">
            <Link to="/login" className="hover:text-[#171717]">Sign In</Link>
            <Link to="/register" className="hover:text-[#171717]">Get Started</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
