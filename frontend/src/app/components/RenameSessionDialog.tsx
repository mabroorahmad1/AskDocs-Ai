import React, { useEffect, useRef } from "react";
import { Check } from "lucide-react";
import { Button } from "@/shared/ui/Button";

export interface RenameSessionDialogProps {
  dialogRef: React.RefObject<HTMLDialogElement>;
  titleValue: string;
  onTitleChange: (val: string) => void;
  onSubmit: (e: React.FormEvent) => Promise<void>;
  onCancel: () => void;
  saving: boolean;
}

export const RenameSessionDialog: React.FC<RenameSessionDialogProps> = ({
  dialogRef,
  titleValue,
  onTitleChange,
  onSubmit,
  onCancel,
  saving,
}) => {
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    const handleCancel = (e: Event): void => {
      e.preventDefault();
      onCancel();
    };
    dialog.addEventListener("cancel", handleCancel);
    return () => dialog.removeEventListener("cancel", handleCancel);
  }, [dialogRef, onCancel]);

  return (
    <dialog
      ref={dialogRef}
      className="dialog"
      aria-labelledby="rename-session-dialog-title"
    >
      <form onSubmit={(e) => void onSubmit(e)}>
        <h2 id="rename-session-dialog-title" className="dialog__title">
          Rename chat
        </h2>
        <div className="dialog__form-group">
          <input
            ref={inputRef}
            type="text"
            maxLength={120}
            placeholder="Chat title"
            aria-label="Chat title"
            value={titleValue}
            onChange={(e) => onTitleChange(e.target.value)}
            className="input input--lg"
            disabled={saving}
            autoFocus
          />
        </div>
        <div className="dialog__actions">
          <Button
            type="button"
            variant="secondary"
            onClick={onCancel}
            disabled={saving}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            variant="primary"
            disabled={!titleValue.trim() || saving}
            loading={saving}
          >
            <Check size={15} aria-hidden="true" />
            <span>Save</span>
          </Button>
        </div>
      </form>
    </dialog>
  );
};
