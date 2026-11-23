import { cn } from "./utils";

interface SkeletonProps {
  className?: string;
}

/** Loading placeholder that mirrors the final layout (DESIGN §4). */
export function Skeleton({ className }: SkeletonProps) {
  return (
    <span
      data-testid="skeleton"
      aria-hidden="true"
      className={cn("block animate-pulse rounded bg-surface-2", className)}
    />
  );
}
