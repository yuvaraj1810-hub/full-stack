'use client'

import { useEffect, useRef } from 'react'
import Image from 'next/image'
import { useRouter } from 'next/navigation'
import { MotionConfig, motion } from 'framer-motion'

const ASSET_BASE = '/user/cloudmart-images/welcome'

function CloudMartLogo() {
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.8, y: 16 }}
      animate={{ opacity: 1, scale: 1, y: 0 }}
      transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
      className="relative mx-auto mb-3 sm:mb-4 flex items-center justify-center"
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute h-20 w-24 rounded-full blur-2xl"
        style={{
          background:
            'radial-gradient(circle, rgba(34,211,238,0.4) 0%, rgba(14,165,233,0) 72%)',
        }}
      />
      <svg
        viewBox="0 0 110 84"
        className="relative h-14 w-[74px] sm:h-[74px] sm:w-[96px] drop-shadow-[0_0_14px_rgba(34,211,238,0.5)]"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
      >
        <defs>
          <linearGradient id="cmCloudGrad" x1="12" y1="8" x2="88" y2="56" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#38bdf8" />
            <stop offset="55%" stopColor="#0ea5e9" />
            <stop offset="100%" stopColor="#0284c7" />
          </linearGradient>
        </defs>
        <path
          d="M28 58H21C13.268 58 7 51.732 7 44C7 36.935 12.23 31.092 19.035 30.141C21.622 18.613 31.922 10 44.2 10C58.449 10 70 21.551 70 35.8C70 36.31 69.985 36.817 69.956 37.32"
          stroke="url(#cmCloudGrad)"
          strokeWidth="5.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M23 48C19.686 48 17 45.314 17 42C17 38.686 19.686 36 23 36C24.1 36 25.13 36.296 26.015 36.812C27.584 31.714 32.336 28 37.95 28C43.765 28 48.645 31.981 50.03 37.36"
          stroke="#38bdf8"
          strokeWidth="3.8"
          strokeLinecap="round"
          opacity="0.88"
        />
        <path
          d="M36 33H46.5L53.5 58H83.5L89.5 41H49"
          stroke="#ffffff"
          strokeWidth="5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <circle cx="57" cy="68" r="5" fill="#22d3ee" />
        <circle cx="79" cy="68" r="5" fill="#22d3ee" />
      </svg>
    </motion.div>
  )
}

export default function WelcomePage() {
  const router = useRouter()
  const redirectedRef = useRef(false)

  useEffect(() => {
    const timer = setTimeout(() => {
      if (redirectedRef.current) return
      redirectedRef.current = true
      router.replace('/login')
    }, 3000)

    return () => clearTimeout(timer)
  }, [router])

  return (
    <MotionConfig reducedMotion="user">
      <main
        aria-label="Welcome to CloudMart"
        className="relative flex h-[100dvh] w-screen flex-col items-center justify-center overflow-hidden select-none text-white"
        style={{
          background:
            'radial-gradient(ellipse 85% 70% at 50% 35%, #0c2c68 0%, #071b45 48%, #030d24 100%)',
        }}
      >
        {/* Subtle Studio Rim Lighting */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0"
          style={{
            background:
              'radial-gradient(circle at 18% 22%, rgba(56,189,248,0.12) 0%, transparent 40%), radial-gradient(circle at 82% 24%, rgba(56,189,248,0.1) 0%, transparent 38%)',
          }}
        />

        {/* Reflective Glossy Studio Floor */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 bottom-0 h-[27%]"
          style={{
            background:
              'linear-gradient(180deg, rgba(6,19,52,0) 0%, rgba(7,20,54,0.88) 30%, #030a1d 100%)',
          }}
        >
          <div
            className="absolute bottom-0 left-[4%] h-full w-[30%] rounded-full blur-2xl"
            style={{
              background:
                'radial-gradient(ellipse at 50% 55%, rgba(244,63,94,0.3) 0%, rgba(190,18,60,0.1) 50%, transparent 78%)',
            }}
          />
          <div
            className="absolute bottom-0 right-[4%] h-full w-[34%] rounded-full blur-2xl"
            style={{
              background:
                'radial-gradient(ellipse at 50% 55%, rgba(139,92,246,0.22) 0%, rgba(56,189,248,0.1) 52%, transparent 78%)',
            }}
          />
        </div>

        {/* Main Stage Container */}
        <div className="relative z-10 mx-auto flex h-full w-full max-w-[1440px] flex-col items-center justify-between px-4 py-6 sm:px-8 lg:flex-row lg:items-center lg:justify-between lg:py-0">
          {/* LEFT STAGE: Crimson Pro Smartphones + Pink LED Podium */}
          <motion.div
            initial={{ opacity: 0, x: -48, y: 18, rotateY: 12, scale: 0.92 }}
            animate={{ opacity: 1, x: 0, y: 0, rotateY: 0, scale: 1 }}
            transition={{ duration: 0.85, ease: [0.22, 1, 0.36, 1] }}
            style={{ perspective: 1200 }}
            className="relative order-2 flex w-full max-w-[240px] flex-col items-center sm:max-w-[300px] lg:order-1 lg:mt-14 lg:w-[29%] lg:max-w-[350px]"
          >
            <motion.div
              animate={{ y: [0, -7, 0] }}
              transition={{ duration: 4.2, repeat: Infinity, ease: 'easeInOut' }}
              className="relative z-20 -mb-5 w-[80%] sm:-mb-7"
            >
              <Image
                src={`${ASSET_BASE}/iphone_burgundy_cutout.png`}
                alt="Crimson Pro Smartphones"
                width={773}
                height={1220}
                priority
                unoptimized
                draggable={false}
                className="h-auto w-full object-contain drop-shadow-[0_22px_30px_rgba(0,0,0,0.6)]"
              />
            </motion.div>

            {/* Studio Podium with Pink LED Rim */}
            <div className="relative z-10 h-10 w-[94%] sm:h-13">
              <div
                className="h-full w-full rounded-[50%] border border-white/15"
                style={{
                  background:
                    'linear-gradient(180deg, #323c63 0%, #17203f 55%, #0c1229 100%)',
                  boxShadow:
                    '0 6px 24px rgba(255,94,126,0.68), 0 0 10px rgba(251,113,133,0.85), inset 0 2px 6px rgba(255,255,255,0.2)',
                }}
              />
            </div>
          </motion.div>

          {/* CENTER BRAND & TYPOGRAPHY */}
          <div className="order-1 flex flex-col items-center text-center lg:order-2 lg:mb-16 lg:w-[38%] lg:px-2">
            <CloudMartLogo />

            <motion.h1
              initial={{ opacity: 0, y: 14, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              transition={{ duration: 0.75, delay: 0.1, ease: [0.22, 1, 0.36, 1] }}
              className="text-2xl font-extrabold tracking-[-0.025em] text-white sm:text-4xl lg:text-[2.65rem] xl:text-[3.05rem] leading-tight whitespace-nowrap drop-shadow-[0_4px_18px_rgba(0,0,0,0.45)]"
            >
              Welcome to Cloud<span className="text-[#12a8ff]">Mart</span>
            </motion.h1>

            <motion.p
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.7, delay: 0.22, ease: 'easeOut' }}
              className="mt-2 text-xs font-normal tracking-wide text-slate-200/90 sm:text-base lg:text-[1.02rem]"
            >
              Your smart place to shop premium products.
            </motion.p>

            {/* Subtle Cyan Horizon Flare */}
            <motion.div
              aria-hidden="true"
              initial={{ opacity: 0, scaleX: 0.3 }}
              animate={{ opacity: [0.5, 0.9, 0.5], scaleX: 1 }}
              transition={{
                opacity: { duration: 2.6, repeat: Infinity, ease: 'easeInOut' },
                scaleX: { duration: 0.8, delay: 0.32, ease: 'easeOut' },
              }}
              className="mt-5 h-[2px] w-44 rounded-full sm:mt-7 sm:w-64"
              style={{
                background:
                  'linear-gradient(90deg, transparent 0%, #38bdf8 50%, transparent 100%)',
                boxShadow: '0 0 16px 2px rgba(56,189,248,0.8)',
              }}
            />
          </div>

          {/* RIGHT STAGE: Bag, Headphones, Dive Watch, Earbuds & Podium */}
          <motion.div
            initial={{ opacity: 0, x: 48, y: 18, rotateY: -12, scale: 0.92 }}
            animate={{ opacity: 1, x: 0, y: 0, rotateY: 0, scale: 1 }}
            transition={{ duration: 0.85, delay: 0.08, ease: [0.22, 1, 0.36, 1] }}
            style={{ perspective: 1200 }}
            className="relative order-3 hidden w-full max-w-[360px] lg:mt-14 lg:block lg:h-[420px] lg:w-[33%] lg:max-w-[440px]"
          >
            {/* Right Studio Podium */}
            <div
              aria-hidden="true"
              className="absolute bottom-[56px] left-[2%] z-10 h-12 w-[68%] rounded-[50%] border border-white/10"
              style={{
                background:
                  'linear-gradient(180deg, #273154 0%, #141c38 60%, #090e22 100%)',
                boxShadow:
                  '0 6px 22px rgba(139,92,246,0.42), inset 0 2px 6px rgba(255,255,255,0.16)',
              }}
            />

            {/* CloudMart Shopping Bag (back-right, clean separation) */}
            <motion.div
              animate={{ y: [0, -5, 0] }}
              transition={{ duration: 4.8, repeat: Infinity, ease: 'easeInOut' }}
              className="absolute right-[0%] top-[0%] z-10 w-[44%]"
            >
              <Image
                src={`${ASSET_BASE}/cloudmart_shopping_bag_cutout.png`}
                alt="CloudMart Shopping Bag"
                width={695}
                height={982}
                priority
                unoptimized
                draggable={false}
                className="h-auto w-full object-contain drop-shadow-[0_18px_28px_rgba(0,0,0,0.55)]"
              />
            </motion.div>

            {/* Matte-Black Headphones (left-center on podium) */}
            <motion.div
              animate={{ y: [0, -6, 0] }}
              transition={{ duration: 4.1, delay: 0.2, repeat: Infinity, ease: 'easeInOut' }}
              className="absolute left-[4%] top-[20%] z-20 w-[50%]"
            >
              <Image
                src={`${ASSET_BASE}/headphones_black_cutout.png`}
                alt="Wireless Over-Ear Headphones"
                width={316}
                height={321}
                priority
                unoptimized
                draggable={false}
                className="h-auto w-full object-contain drop-shadow-[0_18px_24px_rgba(0,0,0,0.55)]"
              />
            </motion.div>

            {/* Luxury Two-Tone Dive Watch (foreground lower-center) */}
            <motion.div
              animate={{ y: [0, -5, 0] }}
              transition={{ duration: 3.9, delay: 0.35, repeat: Infinity, ease: 'easeInOut' }}
              className="absolute bottom-[4%] left-[24%] z-30 w-[33%]"
            >
              <Image
                src={`${ASSET_BASE}/rolex_watch_cutout.png`}
                alt="Two-Tone Luxury Dive Watch"
                width={187}
                height={255}
                priority
                unoptimized
                draggable={false}
                className="h-auto w-full object-contain drop-shadow-[0_18px_22px_rgba(0,0,0,0.68)]"
              />
            </motion.div>

            {/* Wireless Earbuds in Open Case (foreground lower-right) */}
            <motion.div
              animate={{ y: [0, -4, 0] }}
              transition={{ duration: 4.4, delay: 0.5, repeat: Infinity, ease: 'easeInOut' }}
              className="absolute bottom-[8%] right-[2%] z-30 w-[25%]"
            >
              <Image
                src={`${ASSET_BASE}/wireless_earbuds_cutout.png`}
                alt="Wireless Earbuds Charging Case"
                width={147}
                height={158}
                priority
                unoptimized
                draggable={false}
                className="h-auto w-full object-contain drop-shadow-[0_12px_18px_rgba(56,189,248,0.22)]"
              />
            </motion.div>
          </motion.div>
        </div>
      </main>
    </MotionConfig>
  )
}
