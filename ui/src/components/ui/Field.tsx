import type { LabelHTMLAttributes, ReactNode } from "react";

import { cn } from "./utils";

interface LabelProps extends LabelHTMLAttributes<HTMLLabelElement> {
  required?: boolean;
}

export function Label({ className, children, required, ...props }: LabelProps) {
  return (
    <label className={cn("text-[13px] font-medium text-muted", className)} {...props}>
      {children}
      {required ? <span aria-hidden="true"> *</span> : null}
    </label>
  );
}

interface FieldProps {
  label: string;
  htmlFor: string;
  helper?: string;
  error?: string;
  required?: boolean;
  children: ReactNode;
}

/** Label above, control, helper/error text below (DESIGN §4). */
export function Field({ label, htmlFor, helper, error, required, children }: FieldProps) {
  const helperId = `${htmlFor}-helper`;
  const errorId = `${htmlFor}-error`;
  const describedBy = error ? errorId : helper ? helperId : undefined;
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={htmlFor} required={required}>
        {label}
      </Label>
      <div data-describedby={describedBy}>{children}</div>
      {error ? (
        <p id={errorId} role="alert" className="text-xs text-danger-fg">
          {error}
        </p>
      ) : helper ? (
        <p id={helperId} className="text-xs text-subtle">
          {helper}
        </p>
      ) : null}
    </div>
  );
}
