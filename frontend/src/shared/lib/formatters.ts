export function formatBytes(bytes: number): string {
  if (bytes === 0) return "0 B";
  const k = 1024;
  const sizes = ["B", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
}

export function formatTimeRemaining(expiresAtIso: string): string {
  const diff = new Date(expiresAtIso).getTime() - Date.now();
  if (diff <= 0) return "Expired";
  const hours = Math.floor(diff / (1000 * 60 * 60));
  const minutes = Math.floor((diff % (1000 * 60 * 60)) / (1000 * 60));
  if (hours > 0) {
    return `${hours}h ${minutes}m left`;
  }
  return `${minutes}m left`;
}

export function formatTime(isoString: string): string {
  try {
    return new Date(isoString).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return "";
  }
}

export function formatReferenceTitle(title: string): string {
  const withoutExt = title.replace(/\.[^/.]+$/, "");
  const normalized = withoutExt.replace(/[_\-.]+/g, " ").trim();
  const words = normalized.split(/\s+/).filter(Boolean);
  if (words.length === 0) return title;

  if (words.length > 6) {
    return `${words.slice(0, 6).join(" ")}....`;
  }

  const joined = words.join(" ");
  if (joined.length > 26) {
    return `${joined.slice(0, 22).trimEnd()}....`;
  }
  return joined;
}

const RTL_SCRIPT_REGEX =
  /[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]/;

export function isRtlText(text: string): boolean {
  if (!text) return false;
  return RTL_SCRIPT_REGEX.test(text);
}




