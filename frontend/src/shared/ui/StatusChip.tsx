import React from "react";

export interface StatusChipProps {
  status: "ready" | "failed" | "queued" | "processing";
  label?: string;
}

const LABELS: Record<StatusChipProps["status"], string> = {
  ready: "Indexed",
  failed: "Failed",
  processing: "Indexing",
  queued: "Queued",
};

export const StatusChip: React.FC<StatusChipProps> = ({ status, label }) => {
  return (
    <span className={`status-chip status-chip--${status}`}>
      {label ?? LABELS[status]}
    </span>
  );
};
