import React from "react";

export interface LoginHeroProps {
  displayedDesc: string;
}

export const LoginHero: React.FC<LoginHeroProps> = ({ displayedDesc }) => {
  return (
    <section className="login__hero" aria-label="AskDocs Welcome">
      <div className="login__hero-spheres" aria-hidden="true">
        <div className="login__sphere login__sphere--large" />
        <div className="login__sphere login__sphere--medium" />
        <div className="login__sphere login__sphere--small" />
        <div className="login__sphere login__sphere--corner" />
      </div>

      <div className="login__hero-brand">
        <img
          src="/logo-mark-white.png"
          alt=""
          className="login__hero-logo-mark"
          aria-hidden="true"
        />
        <span className="login__hero-name">AskDocs</span>
      </div>

      <div className="login__hero-content">
        <h1 className="login__hero-welcome">WELCOME</h1>
        <h2 className="login__hero-headline">
          TO YOUR PRIVATE RESEARCH PARTNER
        </h2>
        <p className="login__hero-desc" aria-live="polite">
          {displayedDesc}
          <span className="typewriter-cursor" aria-hidden="true">
            |
          </span>
        </p>
      </div>
    </section>
  );
};

