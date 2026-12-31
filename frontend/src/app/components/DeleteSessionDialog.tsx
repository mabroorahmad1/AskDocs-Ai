import React from "react";
import { Button } from "@/shared/ui/Button";

export interface DeleteSessionDialogProps {
  dialogRef: React.RefObject<HTMLDialogElement>;
  sessionTitle?: string;
  onConfirm: () => Promise<void>;
  onCancel: () => void;
  purging: boolean;
}

export const DeleteSessionDialog: React.FC<DeleteSessionDialogProps> = ({
  dialogRef,
  sessionTitle,
  onConfirm,
  onCancel,
  purging,
}) => {
  return (
    <dialog
      ref={dialogRef}
      className="dialog"
      aria-labelledby="end-session-title"
    >
      <h2 id="end-session-title" className="dialog__title">
        Delete session and wipe data?
      </h2>
      <p className="dialog__body">
        This permanently deletes all indexed passages, embeddings, and
        conversation history for <strong>{sessionTitle}</strong>. This action
        cannot be undone.
      </p>
      <div className="dialog__actions">
        <Button variant="secondary" onClick={onCancel} disabled={purging}>
          Cancel
        </Button>
        <Button variant="danger" onClick={onConfirm} loading={purging}>
          Delete session
        </Button>
      </div>
    </dialog>
  );
};

