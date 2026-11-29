"use client";

import { useState } from "react";

import { Button } from "./Button";
import { Modal } from "./Modal";

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel,
  cancelLabel = "Cancel",
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  description: string;
  confirmLabel: string;
  /** Label for the button that backs out. Set it when "Cancel" would be
   *  ambiguous, e.g. when the action itself is cancelling something. */
  cancelLabel?: string;
  onConfirm: () => Promise<void>;
  onCancel: () => void;
}) {
  const [working, setWorking] = useState(false);

  async function confirm() {
    setWorking(true);
    try {
      await onConfirm();
    } finally {
      setWorking(false);
    }
  }

  return (
    <Modal open={open} onClose={onCancel} title={title}>
      <p className="text-ink-muted">{description}</p>
      <div className="mt-5 flex justify-end gap-2">
        <Button onClick={onCancel} disabled={working}>
          {cancelLabel}
        </Button>
        <Button variant="danger" onClick={confirm} loading={working}>
          {confirmLabel}
        </Button>
      </div>
    </Modal>
  );
}
