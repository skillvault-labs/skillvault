'use client';
import * as Dialog from '@radix-ui/react-dialog';
import type { ReactNode } from 'react';
import { Button } from './Button';

/** Accessible modal confirm (focus trap, Esc to close, labelled title + description). */
export function ConfirmDialog({ open, onOpenChange, title, description, children, confirmLabel, onConfirm, pending, destructive, confirmDisabled }: {
  open: boolean; onOpenChange: (o: boolean) => void; title: string; description: ReactNode; children?: ReactNode;
  confirmLabel: string; onConfirm: () => void; pending?: boolean; destructive?: boolean; confirmDisabled?: boolean;
}) {
  return (
    <Dialog.Root open={open} onOpenChange={(o) => !pending && onOpenChange(o)}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-ink/40" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-[min(32rem,calc(100vw-2rem))] -translate-x-1/2 -translate-y-1/2 rounded-md border border-ink bg-surface p-6 focus:outline-none">
          <Dialog.Title className="text-lg font-semibold tracking-tight">{title}</Dialog.Title>
          <Dialog.Description asChild><div className="mt-2 text-sm text-muted">{description}</div></Dialog.Description>
          {children && <div className="mt-4">{children}</div>}
          <div className="mt-6 flex justify-end gap-3">
            <Dialog.Close asChild><Button variant="ghost" disabled={pending}>Cancel</Button></Dialog.Close>
            <Button variant={destructive ? 'danger' : 'primary'} onClick={onConfirm} pending={pending} disabled={confirmDisabled}>{confirmLabel}</Button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
