// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { LucideIcon } from "lucide-react";
import type { ButtonHTMLAttributes } from "react";
import { Link } from "react-router";

const VARIANT = {
  primary: "bg-accent text-on-accent hover:bg-accent/90",
  secondary: "border border-line bg-surface text-ink hover:bg-raised",
  ghost: "text-muted hover:bg-raised hover:text-ink",
  danger: "border border-fail/40 bg-surface text-fail hover:bg-fail/10",
};

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: keyof typeof VARIANT;
  icon?: LucideIcon;
}

const BASE =
  "inline-flex h-8 max-md:h-thumb shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded font-medium transition-colors disabled:opacity-50";

export function Button({
  variant = "secondary",
  icon: Icon,
  className = "",
  children,
  ...rest
}: ButtonProps) {
  return (
    <button type="button" className={`${BASE} ${VARIANT[variant]} px-3 ${className}`} {...rest}>
      {Icon && <Icon size={16} aria-hidden />}
      {children}
    </button>
  );
}

interface LinkButtonProps {
  icon: LucideIcon;
  to: string;
  children: string;
}

/** A link that stands among buttons and looks like them. */
export function LinkButton({ icon: Icon, to, children }: LinkButtonProps) {
  return (
    <Link to={to} className={`${BASE} ${VARIANT.secondary} px-3`}>
      <Icon size={16} aria-hidden />
      {children}
    </Link>
  );
}

interface IconButtonProps extends Omit<ButtonProps, "children"> {
  icon: LucideIcon;
  label: string;
}

/** Icon-only button; the label is its accessible name and tooltip. */
export function IconButton({
  variant = "ghost",
  icon: Icon,
  label,
  className = "",
  ...rest
}: IconButtonProps) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={`${BASE} ${VARIANT[variant]} w-8 max-md:w-thumb ${className}`}
      {...rest}
    >
      <Icon size={16} aria-hidden />
    </button>
  );
}
