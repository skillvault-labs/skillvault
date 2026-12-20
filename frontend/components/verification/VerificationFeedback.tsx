import type { VerificationResult } from '../../types/verification';

export function VerificationFeedback({ result }: { result: VerificationResult }) {
  return <aside aria-live="polite" className="mt-8 border-t border-[#E4E2DC] pt-5">
    <h3 className="font-semibold">Technical feedback · {result.score.toFixed(1)} / 100</h3>
    <p className="mt-2">{result.summary}</p>
    {result.review_required && <p className="mt-2 text-sm text-[#735018]">This evaluation is pending review and will not yet count toward verification.</p>}
    <dl className="mt-4 divide-y divide-[#E4E2DC]">
      {Object.entries(result.criterion_scores).map(([key, value]) => <div key={key} className="py-3">
        <dt className="flex justify-between gap-4 text-sm font-medium"><span>{key.replace(/_/g, ' ')}</span><span>{value} / 4</span></dt>
        {result.criterion_feedback?.[key] && <dd className="mt-1 text-sm text-[#595959]">{result.criterion_feedback[key]}</dd>}
      </div>)}
    </dl>
  </aside>;
}
