'use client';
import { useRef, useState } from 'react';
import { VerificationFeedback } from './VerificationFeedback';
import { EvidencePanel } from './EvidencePanel';
import type { PracticalQuestion, VerificationResult } from '../../types/verification';

type Props = {
  assessment: PracticalQuestion;
  onSubmit: (assessmentId: string, answer: string) => Promise<VerificationResult>;
};
export function PracticalAssessment({ assessment, onSubmit }: Props) {
  const [answer, setAnswer] = useState('');
  const [busy, setBusy] = useState(false);
  const submitting = useRef(false);
  const [result, setResult] = useState<VerificationResult | null>(null);
  const [error, setError] = useState('');
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (submitting.current || result || !answer.trim()) return;
    submitting.current = true;
    setBusy(true); setError('');
    try { setResult(await onSubmit(assessment.question_id, answer)); }
    catch { setError('Assessment submission failed. Your work is still here; please retry.'); }
    finally { submitting.current = false; setBusy(false); }
  }
  return <section aria-labelledby="practical-title" className="grid gap-10 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] text-[#171717]"><div>
    <p className="mb-3 text-xs uppercase tracking-widest text-[#737373]">Practical verification · Static review · {assessment.difficulty}</p>
    <h2 id="practical-title" className="text-3xl font-semibold">Practical assessment</h2>
    <p className="my-7 text-lg leading-relaxed">{assessment.prompt}</p>
    <p className="mb-5 border-y border-[#E4E2DC] py-3 text-sm text-[#737373]">Submissions are reviewed against a technical rubric. Code is not executed.</p>
    <form onSubmit={submit}><label htmlFor="assessment-answer" className="mb-2 block text-sm font-medium">Your {assessment.submission_format === 'code' ? 'implementation' : 'solution'}</label>
      <textarea id="assessment-answer" className="min-h-72 w-full rounded-sm border border-[#E4E2DC] bg-white p-4 font-mono text-sm focus-visible:outline-[#2447D5]" required maxLength={20000} value={answer} onChange={event => setAnswer(event.target.value)} disabled={busy || Boolean(result)} />
      {error && <p role="alert" className="mt-3 text-red-800">{error}</p>}
      <button type="submit" disabled={busy || Boolean(result) || !answer.trim()} className="mt-4 rounded-sm bg-[#2447D5] px-6 py-3 text-white disabled:opacity-50">{busy ? 'Evaluating…' : 'Submit assessment'}</button>
    </form>
    {result && <VerificationFeedback result={result} />}
    </div><EvidencePanel evidence={assessment.evidence} />
  </section>;
}
