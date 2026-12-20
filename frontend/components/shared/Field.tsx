'use client';
import { createContext, forwardRef, useContext, useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react';
import { cn } from '@/lib/utils';

interface FieldCtx { id: string; describedBy?: string; invalid: boolean }
const Ctx = createContext<FieldCtx | null>(null);

/** Label + control + hint + error, wired with htmlFor / aria-describedby / aria-invalid. */
export function FormField({ label, hint, error, children, className, optional }: { label: string; hint?: ReactNode; error?: string | null; children: ReactNode; className?: string; optional?: boolean }) {
  const id = useId();
  const hintId = hint ? `${id}-hint` : undefined;
  const errorId = error ? `${id}-error` : undefined;
  const describedBy = [hintId, errorId].filter(Boolean).join(' ') || undefined;
  return (
    <Ctx.Provider value={{ id, describedBy, invalid: Boolean(error) }}>
      <div className={cn('flex flex-col gap-1.5', className)}>
        <label htmlFor={id} className="text-sm font-medium">
          {label}
          {optional && <span className="ml-1.5 font-normal text-muted">optional</span>}
        </label>
        {children}
        {hint && <p id={hintId} className="text-sm text-muted">{hint}</p>}
        {error && <p id={errorId} className="text-sm text-error" role="alert">{error}</p>}
      </div>
    </Ctx.Provider>
  );
}

const control = 'w-full rounded border border-rule bg-surface px-3 text-[0.9375rem] text-ink placeholder:text-muted/80 hover:border-ink/40 focus:border-accent focus:outline-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-accent aria-[invalid=true]:border-error disabled:bg-bg disabled:text-muted';

function useField() {
  const c = useContext(Ctx);
  return c ? { id: c.id, 'aria-describedby': c.describedBy, 'aria-invalid': c.invalid || undefined } : {};
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input({ className, ...p }, ref) {
  return <input ref={ref} className={cn(control, 'h-10', className)} {...useField()} {...p} />;
});

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea({ className, ...p }, ref) {
  return <textarea ref={ref} className={cn(control, 'min-h-[7rem] py-2 leading-relaxed', className)} {...useField()} {...p} />;
});

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(function Select({ className, children, ...p }, ref) {
  return (
    <select ref={ref} className={cn(control, 'h-10 appearance-none bg-[url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20width%3D%2212%22%20height%3D%2212%22%20viewBox%3D%220%200%2012%2012%22%3E%3Cpath%20d%3D%22M2%204l4%204%204-4%22%20fill%3D%22none%22%20stroke%3D%22%23171717%22%2F%3E%3C%2Fsvg%3E")] bg-[right_0.75rem_center] bg-no-repeat pr-9', className)} {...useField()} {...p}>
      {children}
    </select>
  );
});

export function Checkbox({ label, description, className, ...p }: InputHTMLAttributes<HTMLInputElement> & { label: ReactNode; description?: ReactNode }) {
  const id = useId();
  return (
    <div className={cn('flex gap-3', className)}>
      <input id={id} type="checkbox" className="mt-0.5 h-5 w-5 shrink-0 cursor-pointer rounded-sm border-rule accent-[var(--accent)]" aria-describedby={description ? `${id}-d` : undefined} {...p} />
      <div className="text-sm">
        <label htmlFor={id} className="cursor-pointer font-medium">{label}</label>
        {description && <p id={`${id}-d`} className="mt-0.5 text-muted">{description}</p>}
      </div>
    </div>
  );
}
