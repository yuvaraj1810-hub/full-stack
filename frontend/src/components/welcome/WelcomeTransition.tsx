"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import type { CSSProperties } from "react";
import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { motion, useReducedMotion } from "framer-motion";
import glass from "./assets/glass.webp";
import phone from "./assets/phone.webp";
import headphones from "./assets/headphones.webp";
import watch from "./assets/watch.webp";
import css from "./WelcomeTransition.module.css";

// Local scene coordinates are measured in the 834 × 941 cropped artwork.
const scene = [
  { name: "phone", image: phone, x: 462, y: 113, w: 172, h: 382, contactX: 547, start: 170 },
  { name: "headphones", image: headphones, x: 97, y: 259, w: 301, h: 348, contactX: 247, start: 370 },
  { name: "watch", image: watch, x: 410, y: 574, w: 168, h: 167, contactX: 492, start: 570 },
] as const;
const dropMs = 630;
const lastLandingMs = scene[scene.length - 1].start + dropMs;
const holdMs = 1000;
const assetWaitLimitMs = 1800;

export type WelcomeRoutes = { welcomePath: string; loginPath: string };
const normalized = (path: string) => path.replace(/\/+$/, "") || "/";

/** Mount once in a shared App Router layout, alongside its children. */
export default function WelcomeTransition({ welcomePath, loginPath }: WelcomeRoutes) {
  const path = usePathname();
  const router = useRouter();
  const [handoff, setHandoff] = useState(false);
  const atWelcome = path != null && normalized(path) === normalized(welcomePath);
  const atLogin = path != null && normalized(path) === normalized(loginPath);

  useEffect(() => {
    if (atWelcome) router.prefetch(loginPath);
    if (!atLogin) setHandoff(false);
  }, [atWelcome, atLogin, loginPath, router]);

  const navigate = useCallback(() => {
    setHandoff(true);
    router.replace(loginPath);
  }, [loginPath, router]);
  const finish = useCallback(() => setHandoff(false), []);

  if (!atWelcome && !(atLogin && handoff)) return null;
  return <Splash loginPath={loginPath} leaving={atLogin} navigate={navigate} finish={finish} />;
}

type SplashProps = { loginPath: string; leaving: boolean; navigate: () => void; finish: () => void };

function Splash({ loginPath, leaving, navigate, finish }: SplashProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [ready, setReady] = useState(false);
  const [showContinue, setShowContinue] = useState(false);
  const reducedMotion = useReducedMotion();
  const landing = reducedMotion ? 0 : lastLandingMs;

  useLayoutEffect(() => {
    const node = dialog.current!;
    node.showModal(); // Browser top layer escapes constrained and transformed layouts.
    return () => node.close();
  }, []);

  useEffect(() => {
    let active = true;
    const images = Array.from(dialog.current!.querySelectorAll("img"));
    const begin = () => { if (active) setReady(true); };
    const deadline = window.setTimeout(begin, assetWaitLimitMs);
    Promise.allSettled(images.map(img => img.decode())).then(begin);
    return () => { active = false; window.clearTimeout(deadline); };
  }, []);

  useEffect(() => {
    if (!ready || leaving) return;
    const timer = window.setTimeout(navigate, landing + holdMs);
    // Slow or interrupted navigation still gives the visitor an actionable link.
    const fallback = window.setTimeout(() => setShowContinue(true), landing + holdMs + 3500);
    return () => { window.clearTimeout(timer); window.clearTimeout(fallback); };
  }, [ready, leaving, landing, navigate]);

  const timing = { "--drop": dropMs + "ms", "--land": landing + "ms", "--hold": holdMs + "ms" } as CSSProperties;

  return (
    <dialog ref={dialog} aria-labelledby="cm-welcome-title" className={css.viewport}
      onCancel={event => event.preventDefault()}>
      <motion.div className={css.screen} style={timing} data-running={ready}
        initial={false} animate={{ x: leaving && !reducedMotion ? "-100%" : "0%", opacity: leaving && reducedMotion ? 0 : 1 }}
        transition={{ duration: reducedMotion ? 0 : 0.62, ease: [0.45, 0, 0.2, 1] }}
        onAnimationComplete={() => { if (leaving) finish(); }}>
        <section className={css.copy}>
          <svg viewBox="0 0 112 82" className={css.logo} aria-hidden="true" fill="none" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round">
            <path stroke="#16c5f7" d="M35 61H23a17 17 0 0 1-2-34 28 28 0 0 1 54 7M34 50h-9a6 6 0 1 1 0-12h6a13 13 0 0 1 23-7"/>
            <path stroke="#f1faff" d="M50 38h9l7 24h32l8-18H62"/>
            <g fill="#18c7ef"><circle cx="72" cy="73" r="4.5"/><circle cx="94" cy="73" r="4.5"/></g>
          </svg>
          <h1 id="cm-welcome-title">Welcome to <span>Cloud<b>Mart</b></span></h1>
          <p>Your smart place to shop premium products.</p>
          <div className={css.track} aria-hidden="true"><div className={css.fill} /></div>
          {showContinue && !leaving && <Link className={css.continueLink} href={loginPath} replace>Continue to sign in</Link>}
        </section>
        <div className={css.showroom} aria-hidden="true">
          <div className={css.stage}>
            <Image src={glass} alt="" priority unoptimized className={css.glass} />
            {scene.map(item => (
              <div key={item.name} className={css.product} data-product={item.name} style={{
                left: item.x / 834 * 100 + "%", top: item.y / 941 * 100 + "%",
                width: item.w / 834 * 100 + "%", "--start": item.start + "ms",
              } as CSSProperties}>
                <Image src={item.image} alt="" priority unoptimized />
              </div>
            ))}
            {scene.map(item => (
              <div key={item.name} className={css.mist} style={{
                left: item.contactX / 834 * 100 + "%", top: (item.y + item.h) / 941 * 100 + "%",
                "--impact": item.start + dropMs + "ms",
              } as CSSProperties}><i/><i/></div>
            ))}
          </div>
        </div>
      </motion.div>
    </dialog>
  );
}
