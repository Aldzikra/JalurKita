"use client";

import { useEffect, useRef, type ReactNode } from "react";

/** Dialog MD3 di atas <dialog> bawaan: fokus terkunci di dalam, Esc menutup, latar diredupkan. */
export function Dialog({
  open,
  onClose,
  title,
  icon,
  children,
  actions,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  icon?: ReactNode;
  children: ReactNode;
  actions: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      className="md-dialog"
      aria-labelledby="dialog-judul"
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()} // klik latar menutup
    >
      {icon && (
        <div className="md-dialog-icon" aria-hidden="true">
          {icon}
        </div>
      )}
      <h2 id="dialog-judul" className="md-dialog-title">
        {title}
      </h2>
      <div className="md-dialog-body">{children}</div>
      <div className="md-dialog-actions">{actions}</div>
    </dialog>
  );
}
