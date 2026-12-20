import type { EvidenceReference } from '../../types/verification';

export function EvidencePanel({ evidence }: { evidence: EvidenceReference[] }) {
  return <aside aria-label="Relevant repository evidence" className="border-t border-[#E4E2DC] pt-5 lg:border-l lg:border-t-0 lg:pl-8">
    <h3 className="mb-5 text-sm font-semibold uppercase tracking-widest">Repository references</h3>
    <ul className="space-y-5">{evidence.map((ref, index) => <li key={`${ref.file_path}:${ref.start_line}:${index}`} className="border-b border-[#E4E2DC] pb-4">
      <code className="break-all text-sm">{ref.file_path}:{ref.start_line}–{ref.end_line}</code>
      <p className="mt-2 text-sm text-[#595959]">{ref.description}</p>
      {ref.excerpt && <pre tabIndex={0} className="mt-3 overflow-x-auto rounded-sm bg-[#F7F6F2] p-3 text-xs leading-relaxed"><code>{ref.excerpt}</code></pre>}
    </li>)}</ul>
  </aside>;
}
