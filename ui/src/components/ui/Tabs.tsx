import * as TabsPrimitive from "@radix-ui/react-tabs";
import type { ReactNode } from "react";

export const Tabs = TabsPrimitive.Root;

interface TabsListProps {
  children: ReactNode;
  className?: string;
  ariaLabel?: string;
}

export function TabsList({ children, className, ariaLabel }: TabsListProps) {
  return (
    <TabsPrimitive.List
      aria-label={ariaLabel}
      className={`inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-surface p-1 ${className ?? ""}`}
    >
      {children}
    </TabsPrimitive.List>
  );
}

export function TabsTrigger({ value, children }: { value: string; children: ReactNode }) {
  return (
    <TabsPrimitive.Trigger
      value={value}
      className="rounded px-2.5 py-1 text-sm text-muted transition-colors data-[state=active]:bg-accent-soft data-[state=active]:text-accent"
    >
      {children}
    </TabsPrimitive.Trigger>
  );
}

export function TabsContent({ value, children }: { value: string; children: ReactNode }) {
  return (
    <TabsPrimitive.Content value={value} className="outline-none">
      {children}
    </TabsPrimitive.Content>
  );
}
