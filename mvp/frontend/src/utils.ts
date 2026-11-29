import { AxiosError } from "axios"

function extractErrorMessage(err: Error): string {
  const message = err.message?.toLowerCase() ?? ""
  if (
    message.includes("email rate limit exceeded") ||
    message.includes("email rate limit")
  ) {
    return "验证邮件发送次数已达上限，请稍后再试，不需要重新注册。"
  }
  if (message.includes("email not confirmed")) {
    return "邮箱尚未验证，请查收确认邮件并点击其中的确认链接。"
  }
  if (err instanceof AxiosError) {
    const errDetail = (err.response?.data as any)?.detail
    if (Array.isArray(errDetail) && errDetail.length > 0) {
      return errDetail[0].msg
    }
    if (typeof errDetail === "string") {
      return errDetail
    }
    return err.message
  }
  return err.message || "操作未完成，请重试。"
}

export { extractErrorMessage }

export const handleError = function (this: (msg: string) => void, err: Error) {
  const errorMessage = extractErrorMessage(err)
  this(errorMessage)
}

export const getInitials = (name: string): string => {
  return name
    .split(" ")
    .slice(0, 2)
    .map((word) => word[0])
    .join("")
    .toUpperCase()
}
