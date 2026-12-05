'use client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useEffect } from 'react'
import { usePathname } from 'next/navigation'
import { useAuthStore, useThemeStore } from '@/lib/store'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, staleTime: 30000 },
  },
})

const SKIP_AUTH_CHECK_PATHS = new Set([
  '/welcome',
  '/login',
  '/register',
  '/forgot-password',
  '/reset-password',
])

export function Providers({ children }: { children: React.ReactNode }) {
  const { theme } = useThemeStore()
  const loadUser = useAuthStore((s) => s.loadUser)
  const pathname = usePathname()

  useEffect(() => {
    const normalized = pathname?.replace(/\/$/, '') || ''
    if (SKIP_AUTH_CHECK_PATHS.has(normalized)) return
    loadUser()
  }, [loadUser, pathname])

  useEffect(() => {
    const root = document.documentElement
    if (theme === 'dark') root.classList.add('dark')
    else if (theme === 'light') root.classList.remove('dark')
    else {
      const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches
      if (prefersDark) root.classList.add('dark')
      else root.classList.remove('dark')
    }
  }, [theme])

  return (
    <QueryClientProvider client={queryClient}>
      {children}
    </QueryClientProvider>
  )
}
