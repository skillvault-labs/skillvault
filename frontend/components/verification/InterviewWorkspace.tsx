'use client';
import { useRef, useState } from 'react';
import { VerificationFeedback } from './VerificationFeedback';
import { EvidencePanel } from './EvidencePanel';
import type { VerificationQuestion, VerificationResult } from '../../types/verification';

type Props = {
  question: VerificationQuestion;
  totalQuestions?: number;
  onSubmit: (questionId: string, answer: string) => Promise<{ feedback: VerificationResult; nextQuestion: VerificationQuestion | null }>;
};
/** Server controls question progression and scoring. No client-side score arithmetic. */
export function InterviewWorkspace({ question: initial, totalQuestions = 4, onSubmit }: Props) {
  const [question, setQuestion] = useState(initial);
  const [answer, setAnswer] = useState('');
  const [feedback, setFeedback] = useState<VerificationResult | null>(null);
  const [busy, setBusy] = useState(false);
  const submitting = useRef(false);
  const [history, setHistory] = useState<Array<{question: string; answer: string}>>([]);
  const [error, setError] = useState('');
  const [done, setDone] = useState(false);
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting.current || !answer.trim() || done) return;
    submitting.current = true;
    setBusy(true); setError('');
    try {
      const result = await onSubmit(question.question_id, answer);
      setFeedback(result.feedback);
      setHistory(previous => [...previous, {question: question.prompt, answer}]);
      if (result.nextQuestion) { setQuestion(result.nextQuestion); setAnswer(''); }
      else setDone(true);
    } catch { setError('Submission could not be saved. Please retry; your answer is preserved.'); }
    finally { submitting.current = false; setBusy(false); }
  }
  return (
    <section aria-labelledby="interview-title" className="grid gap-10 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] text-[#171717]">
      <div>
        <header className="mb-8 border-b border-[#E4E2DC] pb-5">
          <p className="text-xs uppercase tracking-[.14em] text-[#737373]">Project defence · {question.sequence} / {totalQuestions}</p>
          <h2 id="interview-title" className="mt-3 text-3xl font-semibold">Defend your implementation</h2>
        </header>
        {history.length > 0 && <details className="mb-5"><summary className="cursor-pointer font-medium">Previous responses ({history.length})</summary><ol className="mt-3 space-y-4">{history.map((turn, index) => <li key={index} className="border-b border-[#E4E2DC] pb-3"><p className="font-medium">{turn.question}</p><p className="mt-2 whitespace-pre-wrap text-sm">{turn.answer}</p></li>)}</ol></details>}
        {done ? <p role="status">Interview complete. Your feedback has been recorded.</p> : <>
          <p className="mb-7 text-lg leading-relaxed">{question.prompt}</p>
          <form onSubmit={submit}>
            <label htmlFor="interview-answer" className="mb-2 block text-sm font-medium">Your technical explanation</label>
            <textarea id="interview-answer" value={answer} onChange={e => setAnswer(e.target.value)} required maxLength={20000} disabled={busy}
              className="min-h-56 w-full rounded-sm border border-[#E4E2DC] bg-white p-4 outline-offset-2 focus-visible:outline-[#2447D5]" />
            <p className="mt-2 text-xs text-[#737373]">Explain decisions, trade-offs and failure cases. Answers are evaluated for technical substance.</p>
            {error && <p role="alert" className="mt-3 text-red-800">{error}</p>}
            <button type="submit" disabled={busy || !answer.trim()} className="mt-5 rounded-sm bg-[#2447D5] px-6 py-3 text-white disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#2447D5]">{busy ? 'Submitting…' : 'Submit explanation'}</button>
          </form>
        </>}
        {feedback && <VerificationFeedback result={feedback} />}
      </div>
      <EvidencePanel evidence={question.evidence} />
    </section>
  );
}
