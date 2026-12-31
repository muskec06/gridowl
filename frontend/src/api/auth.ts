// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Locale } from "@/preferences";
import { ApiError, api } from "./client";

export type Role = "admin" | "operator" | "viewer";

export interface User {
  id: number;
  email: string;
  name: string;
  role: Role;
  locale: Locale;
  active: boolean;
  /** Has not chosen a password yet. */
  invited: boolean;
  second_factor: boolean;
  created_at: string;
}

export interface Me extends User {
  /** An admin of the organization that runs the installation. */
  host: boolean;
  /** The organization requires a second factor and the person has none: nothing else is open. */
  second_factor_needed: boolean;
  /** Recovery codes left. */
  recovery_codes: number;
  organization: {
    id: number;
    name: string;
    kind: "supplier" | "generator" | "aggregator";
    separate_approval: boolean;
  };
}

const ME = ["me"];

/** The signed-in user; null when nobody is signed in. */
export const useMe = () =>
  useQuery({
    queryKey: ME,
    queryFn: async () => {
      try {
        return await api<Me>("/me");
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }
    },
    staleTime: 5 * 60_000,
  });

export function useLogin() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: { email: string; password: string; code?: string }) =>
      api<Me>("/login", { method: "POST", body: JSON.stringify(body) }),
    onSuccess: (me) => client.setQueryData(ME, me),
  });
}

export function useLogout() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => api<void>("/logout", { method: "POST" }),
    onSuccess: () => {
      // nothing of the previous user stays in memory
      client.removeQueries({ predicate: (query) => query.queryKey[0] !== "me" });
      client.setQueryData(ME, null);
    },
  });
}

/** The page an invited person opens; the secret stands after the #, so no server log has it. */
export const welcomeLink = (token: string) => `${window.location.origin}/welcome#${token}`;

export interface Person {
  email: string;
  name: string;
  role: Role;
  active: boolean;
}

/** Answers the secret of the link for a new person, and null for a changed one. */
export function useSavePerson() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, ...person }: Person & { id: number | null }) => {
      const body = JSON.stringify(person);
      if (id === null) {
        return (await api<{ token: string }>("/users", { method: "POST", body })).token;
      }
      await api<User>(`/users/${id}`, { method: "PUT", body });
      return null;
    },
    onSuccess: () => client.invalidateQueries({ queryKey: ["users"] }),
  });
}

export const useInvite = () =>
  useMutation({
    mutationFn: async (id: number) =>
      (await api<{ token: string }>(`/users/${id}/invitation`, { method: "POST" })).token,
  });

/** Chooses the password and signs in with it; null when that also needs the code of the app. */
export function useWelcome() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (body: { token: string; password: string }) => {
      const { email } = await api<{ email: string }>("/welcome", {
        method: "POST",
        body: JSON.stringify(body),
      });
      try {
        return await api<Me>("/login", {
          method: "POST",
          body: JSON.stringify({ email, password: body.password }),
        });
      } catch (error) {
        if (error instanceof ApiError && error.problems[0]?.code === "code_needed") return null;
        throw error;
      }
    },
    onSuccess: (me) => client.setQueryData(ME, me),
  });
}

export const useUsers = () =>
  useQuery({ queryKey: ["users"], queryFn: () => api<User[]>("/users") });

export const useChangePassword = () =>
  useMutation({
    mutationFn: (body: { old: string; new: string }) =>
      api<void>("/me/password", { method: "POST", body: JSON.stringify(body) }),
  });

/** Also this browser; the answer to the next question is the sign-in page. */
export function useSignOutEverywhere() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => api<void>("/me/sign-out-everywhere", { method: "POST" }),
    onSuccess: () => {
      client.removeQueries({ predicate: (query) => query.queryKey[0] !== "me" });
      client.setQueryData(ME, null);
    },
  });
}
