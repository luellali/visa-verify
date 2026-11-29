import { createClient } from "@supabase/supabase-js"

export const supabaseEnabled = import.meta.env.VITE_AUTH_PROVIDER === "supabase"
const url = import.meta.env.VITE_SUPABASE_URL as string | undefined
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY as string | undefined
function validProjectUrl(value: string | undefined): value is string {
  if (!value) return false
  try {
    const parsed = new URL(value)
    return (
      parsed.protocol === "https:" &&
      parsed.hostname.endsWith(".supabase.co") &&
      !parsed.username &&
      !parsed.password &&
      (parsed.pathname === "/" || parsed.pathname === "") &&
      !parsed.search &&
      !parsed.hash
    )
  } catch {
    return false
  }
}
export const supabase =
  supabaseEnabled && validProjectUrl(url) && key ? createClient(url, key) : null

if (supabase) {
  supabase.auth.onAuthStateChange((_event, session) => {
    if (session?.access_token)
      localStorage.setItem("access_token", session.access_token)
    else localStorage.removeItem("access_token")
  })
}

// Wait for session restoration and automatic refresh before authenticated calls.
export async function getAccessToken(): Promise<string> {
  if (supabaseEnabled) {
    if (!supabase) throw new Error("登录服务尚未配置，请联系管理员。")
    const { data, error } = await supabase.auth.getSession()
    if (error || !data.session?.access_token)
      throw new Error(
        "登录状态无法恢复，请点击右上角“退出登录”，然后重新登录。",
      )
    return data.session.access_token
  }
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("请先登录。")
  return token
}
