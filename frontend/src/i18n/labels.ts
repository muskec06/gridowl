// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { Role } from "@/api/auth";
import type { MessageKey } from "./en";

export const ROLE_LABEL: Record<Role, MessageKey> = {
  admin: "role.admin",
  operator: "role.operator",
  viewer: "role.viewer",
};
