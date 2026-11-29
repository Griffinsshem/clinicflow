"use client";

import { useState } from "react";
import { Check } from "lucide-react";

import { CompleteDialog } from "@/components/follow-ups/CompleteDialog";
import { FollowUpForm } from "@/components/follow-ups/FollowUpForm";
import { ActionMenu } from "@/components/ui/ActionMenu";
import { Button } from "@/components/ui/Button";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { Modal } from "@/components/ui/Modal";
import { ApiError, api } from "@/lib/client";
import { useToast } from "@/providers/ToastProvider";
import type { FollowUp } from "@/types/api";

/**
 * Everything you can do to an open follow-up: complete it (optionally
 * booking the next visit), change its date or reason, or remove it if it
 * was added by mistake. Used on the follow-ups page and a patient's page.
 */
export function FollowUpActions({
  followUp,
  onChanged,
}: {
  followUp: FollowUp;
  onChanged: () => void;
}) {
  const toast = useToast();
  const [dialog, setDialog] = useState<"complete" | "edit" | "remove" | null>(null);

  const name = followUp.patient?.full_name ?? "this patient";

  async function remove() {
    try {
      await api.delete(`/follow-ups/${followUp.id}`);
      setDialog(null);
      toast("Follow-up removed.");
      onChanged();
    } catch (error) {
      toast(
        error instanceof ApiError ? error.message : "Couldn't remove the follow-up.",
        "error",
      );
    }
  }

  return (
    <div className="flex items-center gap-1">
      <Button size="sm" onClick={() => setDialog("complete")}>
        <Check className="h-3.5 w-3.5" aria-hidden="true" />
        Complete
      </Button>

      <ActionMenu
        label={`More actions for ${name}'s follow-up`}
        items={[
          { label: "Edit", onSelect: () => setDialog("edit") },
          { label: "Remove…", onSelect: () => setDialog("remove"), destructive: true },
        ]}
      />

      <CompleteDialog
        followUp={dialog === "complete" ? followUp : null}
        onDone={(scheduled) => {
          setDialog(null);
          toast(
            scheduled
              ? "Follow-up completed and next appointment booked."
              : "Follow-up completed.",
          );
          onChanged();
        }}
        onCancel={() => setDialog(null)}
      />

      <Modal open={dialog === "edit"} onClose={() => setDialog(null)} title="Edit follow-up">
        <FollowUpForm
          followUp={followUp}
          onSaved={() => {
            setDialog(null);
            toast("Follow-up updated.");
            onChanged();
          }}
          onCancel={() => setDialog(null)}
        />
      </Modal>

      <ConfirmDialog
        open={dialog === "remove"}
        title={`Remove this follow-up for ${name}?`}
        description={`"${followUp.reason}" will be deleted. Use this for follow-ups added by mistake; if it's been done, mark it complete instead.`}
        confirmLabel="Remove follow-up"
        cancelLabel="Keep it"
        onConfirm={remove}
        onCancel={() => setDialog(null)}
      />
    </div>
  );
}
