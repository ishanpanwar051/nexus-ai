import React from "react";
import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "outline" | "ghost" | "danger";
  size?: "sm" | "md" | "lg";
  loading?: boolean;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "primary", size = "md", loading = false, disabled, children, ...props }, ref) => {
    const variants: Record<string, string> = {
      primary:
        "bg-indigo-950 hover:bg-indigo-900 text-white border border-indigo-950 shadow-card focus-visible:ring-indigo-600/30",
      secondary:
        "bg-blue-50 hover:bg-blue-100 text-blue-700 border border-blue-200 focus-visible:ring-blue-600/20",
      outline:
        "bg-white hover:bg-slate-50 text-slate-700 border border-slate-200 shadow-card focus-visible:ring-slate-400/25",
      ghost:
        "bg-transparent hover:bg-slate-100 text-slate-700 border border-transparent focus-visible:ring-slate-400/25",
      danger:
        "bg-rose-600 hover:bg-rose-700 text-white border border-rose-600 shadow-card focus-visible:ring-rose-500/30",
    };

    const sizes: Record<string, string> = {
      sm: "h-8 px-3 text-xs rounded-lg gap-1.5",
      md: "h-9 px-4 text-sm rounded-lg gap-2",
      lg: "h-11 px-5 text-sm rounded-xl gap-2",
    };

    return (
      <button
        ref={ref}
        disabled={disabled || loading}
        className={cn(
          "inline-flex items-center justify-center font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 disabled:opacity-50 disabled:pointer-events-none select-none",
          variants[variant],
          sizes[size],
          className
        )}
        {...props}
      >
        {loading && <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />}
        {children}
      </button>
    );
  }
);
Button.displayName = "Button";
