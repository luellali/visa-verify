import { createFileRoute, Outlet, redirect } from "@tanstack/react-router"

import useAuth, { isLoggedIn } from "@/hooks/useAuth"

export const Route = createFileRoute("/_layout")({
  component: Layout,
  beforeLoad: async () => {
    if (!isLoggedIn()) throw redirect({ to: "/login" })
  },
})

function Layout() {
  const { logout } = useAuth()
  return (
    <div className="min-h-screen bg-background">
      <header className="mx-auto flex max-w-md justify-end px-5 pt-5">
        <button onClick={logout} className="text-xs text-muted-foreground">
          退出登录
        </button>
      </header>
      <main className="px-5 pb-12 pt-4">
        <Outlet />
      </main>
    </div>
  )
}
