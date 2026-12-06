'use client'

import { useState, useEffect, Suspense } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import Link from 'next/link'
import { Heart, Star } from 'lucide-react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import Navbar from '@/components/Navbar'
import Footer from '@/components/Footer'
import { api, formatINR, getImageUrl } from '@/lib/api'
import { Product, Category, PaginatedResponse, WishlistItem } from '@/types'
import { useAuthStore } from '@/lib/store'
import { toast } from 'sonner'

interface RecentlyViewedItem {
  id: number
  slug: string
  name: string
  category_name: string
  min_price: number | null
  image: string | null
}

function ProductsCatalog() {
  const router = useRouter()
  const searchParams = useSearchParams()

  const initialSearch = searchParams.get('search') || ''
  const initialCategory = searchParams.get('category') ? Number(searchParams.get('category')) : null

  const [search, setSearch] = useState(initialSearch)
  const [selectedCategory, setSelectedCategory] = useState<number | null>(initialCategory)
  const [sortBy, setSortBy] = useState<string>('')
  const [minPriceInr, setMinPriceInr] = useState<string>('')
  const [maxPriceInr, setMaxPriceInr] = useState<string>('')
  const [minRating, setMinRating] = useState<string>('')
  const [inStockOnly, setInStockOnly] = useState(false)
  const [recentlyViewed, setRecentlyViewed] = useState<RecentlyViewedItem[]>([])

  const queryClient = useQueryClient()
  const { isAuthenticated } = useAuthStore()

  useEffect(() => {
    setSearch(searchParams.get('search') || '')
    setSelectedCategory(searchParams.get('category') ? Number(searchParams.get('category')) : null)
  }, [searchParams])

  useEffect(() => {
    try {
      const raw = localStorage.getItem('cloudmart-recently-viewed')
      if (raw) setRecentlyViewed(JSON.parse(raw))
    } catch {
      // ignore storage errors
    }
  }, [])

  // Fetch Wishlist for authenticated users
  const { data: wishlistData } = useQuery<{ results: WishlistItem[] }>({
    queryKey: ['wishlist'],
    queryFn: () => api.get('/wishlist/').then((res) => res.data),
    enabled: isAuthenticated,
  })
  const wishlistedIds = new Set((wishlistData?.results || []).map((w) => w.product.id))

  // Fetch Categories
  const { data: categoriesData } = useQuery<{ results: Category[] }>({
    queryKey: ['categories'],
    queryFn: () => api.get('/categories/').then((res) => res.data),
  })

  // Fetch Products with server-side filters & sorting
  const { data: productsData, isLoading, isError, refetch } = useQuery<PaginatedResponse<Product>>({
    queryKey: ['products-catalog', selectedCategory, search, sortBy, minPriceInr, maxPriceInr, minRating, inStockOnly],
    queryFn: () =>
      api
        .get('/products/', {
          params: {
            category: selectedCategory || undefined,
            search: search.trim() || undefined,
            ordering:
              sortBy === 'low'
                ? 'price_asc'
                : sortBy === 'high'
                  ? 'price_desc'
                  : sortBy === 'rating'
                    ? 'rating'
                    : sortBy === 'newest'
                      ? 'newest'
                      : undefined,
            min_price: minPriceInr && Number(minPriceInr) > 0 ? minPriceInr : undefined,
            max_price: maxPriceInr && Number(maxPriceInr) > 0 ? maxPriceInr : undefined,
            min_rating: minRating || undefined,
            in_stock: inStockOnly ? 'true' : undefined,
          },
        })
        .then((res) => res.data),
  })

  const categories = categoriesData?.results || []
  const products = productsData?.results || []

  const toggleWishlist = async (productId: number) => {
    if (!isAuthenticated) {
      toast.info('Please sign in to save items to your wishlist')
      router.push('/login?next=/products')
      return
    }
    try {
      if (wishlistedIds.has(productId)) {
        await api.delete(`/wishlist/${productId}/`)
        toast.success('Removed from wishlist')
      } else {
        await api.post('/wishlist/', { product_id: productId })
        toast.success('Saved to wishlist')
      }
      queryClient.invalidateQueries({ queryKey: ['wishlist'] })
    } catch {
      toast.error('Could not update wishlist')
    }
  }

  const handleCategorySelect = (catId: number | null) => {
    setSelectedCategory(catId)
    const params = new URLSearchParams()
    if (search.trim()) params.set('search', search.trim())
    if (catId) params.set('category', catId.toString())
    router.push(`/products${params.toString() ? `?${params.toString()}` : ''}`)
  }

  const activeCategoryName = selectedCategory
    ? categories.find((c) => c.id === selectedCategory)?.name
    : null

  const heading = activeCategoryName
    ? activeCategoryName
    : search.trim()
      ? `Results for “${search.trim()}”`
      : 'Shop all products'

  return (
    <div className="cm-container w-full py-7">
      <h1 className="text-[1.85rem] sm:text-[2.2rem] font-bold text-[var(--cm-ink)] tracking-[-0.035em] mb-4">
        {heading}
      </h1>

      {/* Filters Bar */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 sm:gap-4 items-end mb-6">
        <label className="grid gap-1.5 text-sm font-semibold text-[var(--cm-ink)]">
          <span>Sort by</span>
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            className="input-field text-sm"
          >
            <option value="">Featured</option>
            <option value="low">Price: Low to High</option>
            <option value="high">Price: High to Low</option>
            <option value="rating">Top Rated</option>
            <option value="newest">Newest</option>
          </select>
        </label>

        <label className="grid gap-1.5 text-sm font-semibold text-[var(--cm-ink)]">
          <span>Min price (₹)</span>
          <input
            type="number"
            min="0"
            placeholder="0"
            value={minPriceInr}
            onChange={(e) => setMinPriceInr(e.target.value)}
            className="input-field text-sm"
          />
        </label>

        <label className="grid gap-1.5 text-sm font-semibold text-[var(--cm-ink)]">
          <span>Max price (₹)</span>
          <input
            type="number"
            min="0"
            placeholder="Any"
            value={maxPriceInr}
            onChange={(e) => setMaxPriceInr(e.target.value)}
            className="input-field text-sm"
          />
        </label>

        <label className="grid gap-1.5 text-sm font-semibold text-[var(--cm-ink)]">
          <span>Min rating</span>
          <select
            value={minRating}
            onChange={(e) => setMinRating(e.target.value)}
            className="input-field text-sm"
          >
            <option value="">All ratings</option>
            <option value="4">4★ & above</option>
            <option value="3">3★ & above</option>
          </select>
        </label>

        <label className="grid gap-1.5 text-sm font-semibold text-[var(--cm-ink)]">
          <span>Category</span>
          <select
            value={selectedCategory ?? ''}
            onChange={(e) => handleCategorySelect(e.target.value ? Number(e.target.value) : null)}
            className="input-field text-sm"
          >
            <option value="">All categories</option>
            {categories.map((cat) => (
              <option key={cat.id} value={cat.id}>
                {cat.name}
              </option>
            ))}
          </select>
        </label>

        <label className="flex items-center gap-2.5 py-2.5 text-sm font-semibold text-[var(--cm-ink)] cursor-pointer select-none">
          <input
            type="checkbox"
            checked={inStockOnly}
            onChange={(e) => setInStockOnly(e.target.checked)}
            className="w-4 h-4 accent-[var(--cm-blue)] rounded"
          />
          <span>In stock only</span>
        </label>
      </div>

      {/* Product Grid */}
      {isLoading ? (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3 sm:gap-4 lg:gap-[18px]">
          {Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="card p-3.5 animate-pulse flex flex-col gap-2">
              <div className="w-full aspect-[1.55] bg-[var(--cm-tint)] rounded-[9px]" />
              <div className="h-3 bg-[var(--cm-tint)] rounded w-1/3 mt-2" />
              <div className="h-4 bg-[var(--cm-tint)] rounded w-3/4" />
              <div className="h-4 bg-[var(--cm-tint)] rounded w-1/4" />
              <div className="h-9 bg-[var(--cm-tint)] rounded-lg mt-2" />
            </div>
          ))}
        </div>
      ) : isError ? (
        <div className="panel text-center py-10 space-y-3">
          <p className="text-red-500 font-semibold">Unable to load products from the backend API.</p>
          <button type="button" onClick={() => refetch()} className="btn-secondary text-sm">
            Try again
          </button>
        </div>
      ) : products.length === 0 ? (
        <div className="panel text-center py-10 space-y-3">
          <p className="text-[var(--cm-muted)]">No matching products.</p>
          {(search || selectedCategory || inStockOnly || maxPriceInr) && (
            <button
              type="button"
              onClick={() => {
                setSearch('')
                setSelectedCategory(null)
                setInStockOnly(false)
                setMaxPriceInr('')
                setSortBy('')
                router.push('/products')
              }}
              className="btn-secondary text-sm"
            >
              Clear filters
            </button>
          )}
        </div>
      ) : (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3 sm:gap-4 lg:gap-[18px]">
          {products.map((product) => {
            const primaryVariant = product.variants?.[0]
            const availableStock = primaryVariant?.inventory?.available_quantity ?? 0
            const inStock = availableStock > 0
            const price = primaryVariant?.price_paise ?? (product.min_price || 0)
            const imageSrc = product.primary_image?.image || product.images?.[0]?.image

            return (
              <article key={product.id} className="card p-2.5 sm:p-3.5 flex flex-col gap-2 min-w-0 relative">
                <button
                  type="button"
                  onClick={() => toggleWishlist(product.id)}
                  aria-label={wishlistedIds.has(product.id) ? 'Remove from wishlist' : 'Save to wishlist'}
                  className="absolute top-3.5 right-3.5 z-10 w-8 h-8 rounded-full bg-[var(--cm-surface)]/90 border border-[var(--cm-line)] grid place-items-center text-[var(--cm-ink)] hover:text-red-500 transition-colors cursor-pointer"
                >
                  <Heart
                    size={15}
                    className={wishlistedIds.has(product.id) ? 'fill-red-500 text-red-500' : ''}
                  />
                </button>
                <Link href={`/products/${product.slug}`} className="block group no-underline min-w-0">
                  {imageSrc ? (
                    <img
                      src={getImageUrl(imageSrc)}
                      alt={product.name}
                      className="w-full aspect-[1.55] object-contain bg-white rounded-[9px] block p-1"
                    />
                  ) : (
                    <span className="w-full aspect-[1.55] grid place-items-center bg-[var(--cm-tint)] text-[var(--cm-muted)] rounded-[9px] text-xs font-medium px-2 text-center">
                      {product.category_name}
                    </span>
                  )}
                  <small className="block text-[11px] sm:text-xs text-[var(--cm-muted)] mt-2.5 truncate">
                    {product.category_name}
                  </small>
                  <h3 className="text-sm sm:text-base font-bold text-[var(--cm-ink)] mt-1 line-clamp-1 group-hover:underline">
                    {product.name}
                  </h3>
                </Link>

                <div className="flex items-center justify-between gap-2 mt-auto pt-1">
                  <strong className="text-sm sm:text-base font-bold text-[var(--cm-ink)]">
                    {formatINR(price)}
                  </strong>
                  <div className="flex items-center gap-2">
                    {!inStock && (
                      <span className="text-[11px] font-semibold text-red-500">Out of stock</span>
                    )}
                    {(product.review_count ?? 0) > 0 && (
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-amber-500">
                        <Star size={12} className="fill-amber-500" />
                        {product.average_rating} ({product.review_count})
                      </span>
                    )}
                  </div>
                </div>
              </article>
            )
          })}
        </div>
      )}

      {/* Recently Viewed Products */}
      {recentlyViewed.length > 0 && (
        <section className="mt-10 pt-6 border-t border-[var(--cm-line)]">
          <h2 className="text-lg font-bold text-[var(--cm-ink)] mb-4">Recently viewed</h2>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            {recentlyViewed.map((rv) => (
              <Link key={rv.id} href={`/products/${rv.slug}`} className="card p-2.5 no-underline group">
                {rv.image ? (
                  <img
                    src={getImageUrl(rv.image)}
                    alt={rv.name}
                    className="w-full aspect-[1.4] object-contain bg-white rounded-md p-1"
                  />
                ) : (
                  <div className="w-full aspect-[1.4] bg-[var(--cm-tint)] rounded-md grid place-items-center text-[10px] text-[var(--cm-muted)]">
                    {rv.category_name}
                  </div>
                )}
                <p className="text-xs font-semibold text-[var(--cm-ink)] mt-2 line-clamp-1 group-hover:underline">
                  {rv.name}
                </p>
                {rv.min_price && (
                  <p className="text-xs font-bold text-[var(--cm-muted)]">{formatINR(rv.min_price)}</p>
                )}
              </Link>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}

export default function ProductsPage() {
  return (
    <div className="min-h-screen flex flex-col bg-[var(--cm-bg)] text-[var(--cm-ink)]">
      <Navbar />
      <main className="flex-1">
        <Suspense
          fallback={
            <div className="cm-container py-16 text-center text-sm text-[var(--cm-muted)]">
              Loading CloudMart…
            </div>
          }
        >
          <ProductsCatalog />
        </Suspense>
      </main>
      <Footer />
    </div>
  )
}
