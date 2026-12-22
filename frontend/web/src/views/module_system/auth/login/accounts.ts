import type { Account } from "./types";

/**
 * 演示环境的快捷登录账号。
 * 登录页与“切换账号”弹窗共用同一份账号定义，避免两处凭据漂移。
 */
export function createDemoAccounts(t: (key: string) => string): Account[] {
  return [
    {
      key: "super",
      label: t("login.roles.super"),
      username: "super",
      password: "123456",
      roles: ["R_SUPER"],
    },
    {
      key: "admin",
      label: t("login.roles.admin"),
      username: "admin",
      password: "123456",
      roles: ["R_ADMIN"],
    },
    {
      key: "user",
      label: t("login.roles.user"),
      username: "user",
      password: "123456",
      roles: ["R_USER"],
    },
  ];
}
