import { cva, type VariantProps } from "class-variance-authority";
import { Loader2 } from "lucide-react";
import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from "react";

import { cn } from "./utils";

const buttonVariants = cva(
  "relative inline-flex items-center justify-center gap-2 rounded-[var(--radius-sm)] font-medium transition-colors duration-150 ease-out disabled:cursor-not-allowed disabled:opacity-50",
  {
    variants: {
      variant: {
        primary: "bg-accent text-accent-fg hover:brightness-90",
        secondary: "border border-border bg-surface text-fg hover:bg-surface-2",
        ghost: "bg-transparent text-fg hover:bg-surface-2",
        danger: "bg-danger text-bg hover:brightness-90",
      },
      size: {
        sm: "h-7 px-2.5 text-xs",
        md: "h-9 px-3.5 text-sm",
        lg: "h-11 px-5 text-sm",
      },
    },
    defaultVariants: { variant: "secondary", size: "md" },
  },
);

export interface ButtonProps
  extends ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  isLoading?: boolean;
  icon?: ReactNode;
  iconOnly?: boolean;
}

/** Design-system button: primary/secondary/ghost/danger, 28/36/44 px (DESIGN §4). */
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { className, variant, size, isLoading = false, icon, iconOnly = false, children, ...props },
  ref,
) {
  const label = iconOnly ? null : children;
  return (
    <button
      ref={ref}
      type={props.type ?? "button"}
      className={cn(
        buttonVariants({ variant, size }),
        iconOnly && "w-9 px-0",
        size === "sm" && iconOnly && "w-7",
        size === "lg" && iconOnly && "w-11",
        className,
      )}
      aria-busy={isLoading || undefined}
      {...props}
    >
      {isLoading ? (
        <>
          <span className="inline-flex items-center justify-center gap-2 opacity-0">
            {icon}
            {label}
          </span>
          <Loader2
            aria-hidden="true"
            size={16}
            className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 animate-spin"
          />
        </>
      ) : (
        <>
          {icon}
          {label}
        </>
      )}
    </button>
  );
});

export { buttonVariants };
