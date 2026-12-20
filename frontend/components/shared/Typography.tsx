import type { ReactNode } from 'react';
import { cn } from '@/lib/utils';

export function Rule({ className, strong }: { className?: string; strong?: boolean }) {
  return <hr className={cn('border-0 border-t', strong ? 'border-ink' : 'border-rule', className)} />;
}

/** Page title block. Exactly one per page; renders the page's only <h1>. */
export function PageHeader({ eyebrow, title, description, actions, serif }: { eyebrow?: ReactNode; title: ReactNode; description?: ReactNode; actions?: ReactNode; serif?: boolean }) {
  return (
    <header className="grid-12 items-end gap-y-4 border-b border-ink pb-6 pt-10 md:pt-14">
      <div className="col-span-4 md:col-span-6 lg:col-span-8">
        {eyebrow && <p className="eyebrow mb-3">{eyebrow}</p>}
        <h1 className={cn('text-3xl font-semibold tracking-tight md:text-4xl', serif && 'font-serif text-4xl font-normal md:text-5xl')}>{title}</h1>
        {description && <p className="mt-3 max-w-2xl text-base text-muted">{description}</p>}
      </div>
      {actions && <div className="col-span-4 flex flex-wrap gap-3 md:col-span-2 md:justify-end lg:col-span-4">{actions}</div>}
    </header>
  );
}

export function SectionHeader({ title, description, actions, id, as: H = 'h2' }: { title: ReactNode; description?: ReactNode; actions?: ReactNode; id?: string; as?: 'h2' | 'h3' }) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2 border-b border-rule pb-3">
      <div>
        <H id={id} className="text-lg font-semibold tracking-tight">{title}</H>
        {description && <p className="mt-1 text-sm text-muted">{description}</p>}
      </div>
      {actions && <div className="flex gap-3">{actions}</div>}
    </div>
  );
}

/** Large typeset figure with a label. Use only for real values; pass null to show "—". */
export function EditorialNumber({ value, label, detail, suffix }: { value: number | string | null | undefined; label: string; detail?: ReactNode; suffix?: string }) {
  const empty = value === null || value === undefined || value === '';
  return (
    <div className="border-t border-ink pt-3">
      <p className="eyebrow">{label}</p>
      <p className="num mt-2 font-serif text-5xl leading-none">
        {empty ? <span className="text-muted">—</span> : value}
        {!empty && suffix && <span className="ml-1 font-sans text-base text-muted">{suffix}</span>}
      </p>
      {detail && <p className="mt-2 text-sm text-muted">{detail}</p>}
    </div>
  );
}
