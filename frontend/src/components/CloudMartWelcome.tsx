"use client";

import { useEffect } from "react";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { motion, useReducedMotion } from "framer-motion";
import styles from "./CloudMartWelcome.module.css";

const artwork = "/user/cloudmart/welcome.webp";
const durationMs = 3000;

export default function CloudMartWelcome({ loginPath = "/login" }: { loginPath?: string }) {
  const router = useRouter();
  const reducedMotion = useReducedMotion();

  useEffect(() => {
    router.prefetch(loginPath);
    const timeout = window.setTimeout(() => router.replace(loginPath), durationMs);
    return () => window.clearTimeout(timeout);
  }, [loginPath, router]);

  return (
    <main className={`relative isolate grid min-h-svh w-full overflow-hidden ${styles.splash}`}>
      <div className={styles.stage}>
        <Image
          src={artwork}
          alt=""
          width={1672}
          height={941}
          priority
          unoptimized
          className={styles.desktopArt}
        />
        <div className={styles.mobileLogo} aria-hidden="true" />
        <div className={styles.copy}>
          <h1>Welcome to CloudMart</h1>
          <p>Explore tech and everyday essentials</p>
        </div>
        <div className={styles.mobileArt} aria-hidden="true" />
        <div className={styles.track} aria-hidden="true">
          <motion.div
            className={styles.fill}
            initial={{ scaleX: 0 }}
            animate={{ scaleX: reducedMotion ? 0 : 1 }}
            transition={{ duration: durationMs / 1000, ease: "linear" }}
          />
        </div>
        <span className="sr-only" role="status">
          Opening sign-in in three seconds.
        </span>
      </div>
    </main>
  );
}
