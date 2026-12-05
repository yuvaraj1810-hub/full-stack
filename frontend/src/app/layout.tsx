import type { Metadata } from 'next'
import './globals.css'
import { Providers } from '@/components/Providers'
import WelcomeTransition from '@/components/welcome/WelcomeTransition'
import { Toaster } from 'sonner'

export const metadata: Metadata = {
  title: 'CloudMart — Online Store',
  description: 'CloudMart — Your trusted online shopping destination',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
      </head>
      <body className="font-sans antialiased bg-[var(--cm-bg)] text-[var(--cm-ink)] min-h-screen">
        <Providers>
          <WelcomeTransition welcomePath="/welcome" loginPath="/login" />
          {children}
          <Toaster position="top-right" richColors duration={1000} toastOptions={{ duration: 1000 }} />
        </Providers>
      </body>
    </html>
  )
}
