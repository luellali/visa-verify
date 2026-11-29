interface AuthLayoutProps {
  children: React.ReactNode
}

export function AuthLayout({ children }: AuthLayoutProps) {
  return (
    <div className="flex min-h-svh flex-col bg-stone-50 px-6 py-8 text-stone-800">
      <div className="mx-auto flex w-full max-w-sm items-center gap-2 font-semibold text-emerald-900">
        <span className="grid h-8 w-8 place-items-center rounded-xl bg-emerald-800 text-white">
          ✳
        </span>
        途签{" "}
        <span className="text-xs font-normal tracking-widest text-emerald-700">
          YOUR VISA COMPANION
        </span>
      </div>
      <div className="mx-auto flex w-full max-w-sm flex-1 items-center">
        <div className="w-full rounded-3xl border border-stone-200 bg-white p-6 shadow-sm">
          {children}
        </div>
      </div>
      <p className="text-center text-xs text-stone-400">
        把繁琐的准备，变得清晰一点。
      </p>
    </div>
  )
}
