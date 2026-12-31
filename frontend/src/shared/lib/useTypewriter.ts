import { useCallback, useEffect, useState } from "react";

export interface UseTypewriterOptions {
  typingSpeedMs?: number;
  autoLoopPauseMs?: number | null;
  randomInitialIndex?: boolean;
}

export interface UseTypewriterReturn {
  displayedText: string;
  advancePhrase: () => void;
}

export function useTypewriter(
  phrases: ReadonlyArray<string>,
  options: UseTypewriterOptions = {}
): UseTypewriterReturn {
  const {
    typingSpeedMs = 20,
    autoLoopPauseMs = null,
    randomInitialIndex = false,
  } = options;

  const [phraseIndex, setPhraseIndex] = useState<number>(() =>
    randomInitialIndex && phrases.length > 0
      ? Math.floor(Math.random() * phrases.length)
      : 0
  );
  const [displayedText, setDisplayedText] = useState<string>("");

  const advancePhrase = useCallback((): void => {
    if (phrases.length === 0) return;
    setPhraseIndex((prev) => (prev + 1) % phrases.length);
  }, [phrases.length]);

  useEffect(() => {
    if (phrases.length === 0) return;

    let charIndex = 0;
    const targetText = phrases[phraseIndex] || "";
    setDisplayedText("");
    let holdTimer: number | null = null;

    const typingInterval = window.setInterval(() => {
      charIndex += 1;
      setDisplayedText(targetText.slice(0, charIndex));

      if (charIndex >= targetText.length) {
        window.clearInterval(typingInterval);
        if (autoLoopPauseMs !== null && autoLoopPauseMs >= 0) {
          holdTimer = window.setTimeout(() => {
            setPhraseIndex((prev) => (prev + 1) % phrases.length);
          }, autoLoopPauseMs);
        }
      }
    }, typingSpeedMs);

    return () => {
      window.clearInterval(typingInterval);
      if (holdTimer !== null) {
        window.clearTimeout(holdTimer);
      }
    };
  }, [phraseIndex, phrases, typingSpeedMs, autoLoopPauseMs]);

  return { displayedText, advancePhrase };
}

