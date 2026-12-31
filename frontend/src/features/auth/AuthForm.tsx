import React, { useState } from "react";
import { AlertCircle, Lock, Mail, User as UserIcon } from "lucide-react";
import { Button } from "@/shared/ui/Button";
import { User, loginApi, registerApi } from "./authApi";

export interface AuthFormProps {
  mode: "login" | "register";
  onModeChange: (mode: "login" | "register") => void;
  onSuccess: (user: User) => void;
}

export const AuthForm: React.FC<AuthFormProps> = ({
  mode,
  onModeChange,
  onSuccess,
}) => {
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const isRegister = mode === "register";

  const handleTabSwitch = (nextMode: "login" | "register"): void => {
    onModeChange(nextMode);
    setError(null);
  };

  const handleSubmit = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    setError(null);

    if (isRegister && password !== confirmPassword) {
      setError("Passwords do not match");
      return;
    }

    setLoading(true);
    try {
      const user = isRegister
        ? await registerApi({
            display_name: displayName.trim(),
            email: email.trim(),
            password,
          })
        : await loginApi({ email: email.trim(), password });
      onSuccess(user);
    } catch (err: unknown) {
      if (err instanceof Error && err.message) {
        setError(err.message);
      } else {
        setError(
          isRegister ? "Could not create account" : "Invalid email or password"
        );
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="login__pane" aria-label="Authentication form">
      <div className="auth-tabs" role="tablist" aria-label="Authentication mode">
        <button
          type="button"
          role="tab"
          aria-selected={!isRegister}
          onClick={() => handleTabSwitch("login")}
          className={`auth-tab${!isRegister ? " auth-tab--active" : ""}`}
        >
          Sign in
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={isRegister}
          onClick={() => handleTabSwitch("register")}
          className={`auth-tab${isRegister ? " auth-tab--active" : ""}`}
        >
          Create account
        </button>
      </div>

      <div className="login__header">
        <h2 className="login__title">
          {isRegister ? "Get started" : "Welcome back"}
        </h2>
      </div>

      {error && (
        <div className="alert alert--danger" role="alert">
          <AlertCircle size={16} aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="login__form">
        {isRegister && (
          <div className="field">
            <label htmlFor="display-name" className="field__label">
              Full name
            </label>
            <div className="field__input-wrap">
              <span className="field__icon" aria-hidden="true">
                <UserIcon size={16} />
              </span>
              <input
                id="display-name"
                type="text"
                required
                minLength={2}
                maxLength={80}
                autoComplete="name"
                placeholder="Jane Doe"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                className="input input--with-icon"
              />
            </div>
          </div>
        )}

        <div className="field">
          <label htmlFor="email" className="field__label">
            Email address
          </label>
          <div className="field__input-wrap">
            <span className="field__icon" aria-hidden="true">
              <Mail size={16} />
            </span>
            <input
              id="email"
              type="email"
              required
              autoComplete="email"
              placeholder="name@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="input input--with-icon"
            />
          </div>
        </div>

        <div className="field">
          <label htmlFor="password" className="field__label">
            Password
          </label>
          <div className="field__input-wrap">
            <span className="field__icon" aria-hidden="true">
              <Lock size={16} />
            </span>
            <input
              id="password"
              type={showPassword ? "text" : "password"}
              required
              minLength={8}
              maxLength={128}
              autoComplete={isRegister ? "new-password" : "current-password"}
              placeholder={
                isRegister ? "At least 8 characters" : "Enter your password"
              }
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="input input--with-icon input--with-toggle"
            />
            <button
              type="button"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? "Hide password" : "Show password"}
              className="field__toggle"
            >
              {showPassword ? "Hide" : "Show"}
            </button>
          </div>
        </div>

        {isRegister && (
          <div className="field">
            <label htmlFor="confirm-password" className="field__label">
              Confirm password
            </label>
            <div className="field__input-wrap">
              <span className="field__icon" aria-hidden="true">
                <Lock size={16} />
              </span>
              <input
                id="confirm-password"
                type={showConfirmPassword ? "text" : "password"}
                required
                minLength={8}
                maxLength={128}
                autoComplete="new-password"
                placeholder="Re-enter your password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="input input--with-icon input--with-toggle"
              />
              <button
                type="button"
                onClick={() => setShowConfirmPassword((prev) => !prev)}
                aria-label={
                  showConfirmPassword
                    ? "Hide confirm password"
                    : "Show confirm password"
                }
                className="field__toggle"
              >
                {showConfirmPassword ? "Hide" : "Show"}
              </button>
            </div>
          </div>
        )}

        {!isRegister && (
          <div className="login__meta-row">
            <label className="login__remember">
              <input
                type="checkbox"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
              />
              <span>Remember session</span>
            </label>
          </div>
        )}

        <Button
          type="submit"
          block
          loading={loading}
          className="login__submit"
        >
          {isRegister ? "Create account" : "Sign in"}
        </Button>
      </form>
    </section>
  );
};

