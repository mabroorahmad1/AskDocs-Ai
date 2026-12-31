import React, { useState } from "react";
import { useTypewriter } from "@/shared/lib/useTypewriter";
import { User } from "./authApi";
import { LoginHero } from "./LoginHero";
import { AuthForm } from "./AuthForm";

export interface LoginPageProps {
  onLoginSuccess: (user: User) => void;
}

const DESCRIPTIONS: ReadonlyArray<string> = [
  "Upload any document and get instant, accurate answers with exact page citations.",
  "Stop searching through long files. Ask questions in English and find what you need in seconds.",
  "Your files stay completely private in temporary sessions, never saved to disk and wiped when you finish.",
];

export const LoginPage: React.FC<LoginPageProps> = ({ onLoginSuccess }) => {
  const [mode, setMode] = useState<"login" | "register">("login");

  const { displayedText: displayedDesc } = useTypewriter(DESCRIPTIONS, {
    typingSpeedMs: 20,
    autoLoopPauseMs: 5000,
  });

  return (
    <main className="login">
      <div className="login__card">
        <LoginHero displayedDesc={displayedDesc} />
        <AuthForm
          mode={mode}
          onModeChange={setMode}
          onSuccess={onLoginSuccess}
        />
      </div>
    </main>
  );
};
