import { zodResolver } from "@hookform/resolvers/zod"
import {
  createFileRoute,
  Link as RouterLink,
  redirect,
} from "@tanstack/react-router"
import { useForm } from "react-hook-form"
import { z } from "zod"

import type { Body_login_login_access_token as AccessToken } from "@/client"
import { AuthLayout } from "@/components/Common/AuthLayout"
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form"
import { Input } from "@/components/ui/input"
import { LoadingButton } from "@/components/ui/loading-button"
import { PasswordInput } from "@/components/ui/password-input"
import { supabase, supabaseEnabled } from "@/lib/supabase"
import useCustomToast from "@/hooks/useCustomToast"
import { extractErrorMessage } from "@/utils"
import { useState } from "react"
import useAuth, { isLoggedIn } from "@/hooks/useAuth"

const formSchema = z.object({
  username: z.email({ message: "请输入有效的邮箱地址" }),
  password: z
    .string()
    .min(1, { message: "请输入密码" })
    .min(8, { message: "密码至少需要 8 个字符" }),
}) satisfies z.ZodType<AccessToken>

type FormData = z.infer<typeof formSchema>

export const Route = createFileRoute("/login")({
  component: Login,
  beforeLoad: async () => {
    if (isLoggedIn()) {
      throw redirect({
        to: "/",
      })
    }
  },
  head: () => ({
    meta: [
      {
        title: "登录 · 途签",
      },
    ],
  }),
})

function Login() {
  const { loginMutation } = useAuth()
  const { showErrorToast, showSuccessToast } = useCustomToast()
  const [resending, setResending] = useState(false)
  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    criteriaMode: "all",
    defaultValues: {
      username: "",
      password: "",
    },
  })

  const onSubmit = (data: FormData) => {
    if (loginMutation.isPending) return
    loginMutation.mutate(data)
  }

  const resendConfirmation = async () => {
    const email = form.getValues("username").trim()
    if (!z.email().safeParse(email).success) {
      form.setError("username", { message: "请先填写注册时使用的邮箱" })
      return
    }
    if (!supabase || resending) return
    setResending(true)
    try {
      const { error } = await supabase.auth.resend({ type: "signup", email })
      if (error) throw error
      showSuccessToast("如果该邮箱需要验证，请查收最新的确认邮件。")
    } catch (error) {
      showErrorToast(
        error instanceof Error
          ? extractErrorMessage(error)
          : "发送失败，请稍后再试。",
      )
    } finally {
      setResending(false)
    }
  }

  return (
    <AuthLayout>
      <Form {...form}>
        <form
          onSubmit={form.handleSubmit(onSubmit)}
          className="flex flex-col gap-6"
        >
          <div className="flex flex-col items-center gap-2 text-center">
            <h1 className="text-2xl font-bold">欢迎回来</h1>
          </div>

          <div className="grid gap-4">
            <FormField
              control={form.control}
              name="username"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>邮箱</FormLabel>
                  <FormControl>
                    <Input
                      data-testid="email-input"
                      placeholder="user@example.com"
                      type="email"
                      {...field}
                    />
                  </FormControl>
                  <FormMessage className="text-xs" />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="password"
              render={({ field }) => (
                <FormItem>
                  <div className="flex items-center">
                    <FormLabel>密码</FormLabel>
                  </div>
                  <FormControl>
                    <PasswordInput
                      data-testid="password-input"
                      placeholder="请输入密码"
                      {...field}
                    />
                  </FormControl>
                  <FormMessage className="text-xs" />
                </FormItem>
              )}
            />

            <LoadingButton type="submit" loading={loginMutation.isPending}>
              登录
            </LoadingButton>
            {supabaseEnabled && (
              <button
                type="button"
                onClick={resendConfirmation}
                disabled={resending}
                className="text-sm underline underline-offset-4 disabled:opacity-50"
              >
                {resending ? "正在发送…" : "重新发送确认邮件"}
              </button>
            )}
          </div>

          <div className="text-center text-sm">
            还没有账号？{" "}
            <RouterLink to="/signup" className="underline underline-offset-4">
              注册
            </RouterLink>
          </div>
        </form>
      </Form>
    </AuthLayout>
  )
}
