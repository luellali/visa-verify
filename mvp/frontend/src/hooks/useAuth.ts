import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useNavigate } from "@tanstack/react-router"

import {
  type Body_login_login_access_token as AccessToken,
  LoginService,
  type UserPublic,
  type UserRegister,
  UsersService,
} from "@/client"
import { handleError } from "@/utils"
import { supabase, supabaseEnabled } from "@/lib/supabase"
import useCustomToast from "./useCustomToast"

const isLoggedIn = () => {
  return (
    (!supabaseEnabled || supabase !== null) &&
    localStorage.getItem("access_token") !== null
  )
}

const useAuth = () => {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { showErrorToast, showSuccessToast } = useCustomToast()

  const { data: user } = useQuery<UserPublic | null, Error>({
    queryKey: ["currentUser"],
    queryFn: async () => (await UsersService.readUserMe()).data,
    enabled: isLoggedIn(),
  })

  const signUpMutation = useMutation({
    mutationFn: async (data: UserRegister) => {
      if (supabaseEnabled) {
        if (!supabase) throw new Error("Supabase 登录尚未配置。")
        const { error } = await supabase.auth.signUp({
          email: data.email,
          password: data.password,
          options: { data: { full_name: data.full_name } },
        })
        if (error) throw error
        return
      }
      await UsersService.registerUser({ body: data })
    },
    onSuccess: () => {
      if (supabaseEnabled)
        showSuccessToast("注册成功；如已开启邮箱验证，请先查收验证邮件。")
      navigate({ to: "/login" })
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["users"] })
    },
  })

  const login = async (data: AccessToken) => {
    if (supabaseEnabled) {
      if (!supabase) throw new Error("Supabase 登录尚未配置。")
      const { data: result, error } = await supabase.auth.signInWithPassword({
        email: data.username,
        password: data.password,
      })
      if (error) throw error
      if (!result.session) throw new Error("请先完成邮箱验证。")
      localStorage.setItem("access_token", result.session.access_token)
      return
    }
    const response = await LoginService.loginAccessToken({
      body: data,
    })
    localStorage.setItem("access_token", response.data.access_token)
  }

  const loginMutation = useMutation({
    mutationFn: login,
    onSuccess: () => {
      navigate({ to: "/" })
    },
    onError: handleError.bind(showErrorToast),
  })

  const logout = () => {
    if (supabase) void supabase.auth.signOut()
    localStorage.removeItem("access_token")
    navigate({ to: "/login" })
  }

  return {
    signUpMutation,
    loginMutation,
    logout,
    user,
  }
}

export { isLoggedIn }
export default useAuth
