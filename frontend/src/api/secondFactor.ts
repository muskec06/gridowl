// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export interface NewSecret {
  secret: string;
  /** otpauth://..., opens the app on a phone. */
  address: string;
  /** Rows of 0 and 1. */
  qr: string[];
}

export interface Rules {
  second_factor_required: boolean;
  separate_approval: boolean;
}

const PATH = "/me/second-factor";
const post = <T>(path: string, body: unknown) =>
  api<T>(path, { method: "POST", body: JSON.stringify(body) });

export const useStartSecondFactor = () =>
  useMutation({ mutationFn: (password: string) => post<NewSecret>(PATH, { password }) });

/** Answers the recovery codes. The person is asked for again by `useMeAgain`, once they are kept. */
export const useConfirmSecondFactor = () =>
  useMutation({
    mutationFn: async (code: string) =>
      (await post<{ codes: string[] }>(`${PATH}/confirm`, { code })).codes,
  });

export const useNewRecoveryCodes = () =>
  useMutation({
    mutationFn: async (code: string) =>
      (await post<{ codes: string[] }>(`${PATH}/recovery-codes`, { code })).codes,
  });

export const useSecondFactorOff = () =>
  useMutation({ mutationFn: (code: string) => post<void>(`${PATH}/off`, { code }) });

export function useMeAgain() {
  const client = useQueryClient();
  return () => client.invalidateQueries({ queryKey: ["me"] });
}

export function useResetSecondFactor() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api<void>(`/users/${id}/second-factor`, { method: "DELETE" }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["users"] }),
  });
}

export const useRules = () =>
  useQuery({ queryKey: ["organization-rules"], queryFn: () => api<Rules>("/organization-rules") });

export function useChangeRules() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (rules: Rules) =>
      api<Rules>("/organization-rules", { method: "PUT", body: JSON.stringify(rules) }),
    onSuccess: (rules) => {
      client.setQueryData(["organization-rules"], rules);
      return client.invalidateQueries({ queryKey: ["me"] });
    },
  });
}
