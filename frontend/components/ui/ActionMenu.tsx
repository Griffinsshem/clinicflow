"use client";

import { useEffect, useRef, useState } from "react";
import { MoreHorizontal } from "lucide-react";

import { cx } from "@/lib/utils";

export interface ActionMenuItem {
  label: string;
  onSelect: () => void;
  /** Destructive items are shown in red and listed last by convention. */
  destructive?: boolean;
}

/**
 * A "..." button that opens a short list of actions. Closes on outside
 * click, Escape, or choosing an item.
 */
export function ActionMenu({
  items,
  label,
  disabled = false,
}: {
  items: ActionMenuItem[];
  /** Accessible name, e.g. "More actions for Jane Doe's follow-up". */
  label: string;
  disabled?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;

    function onPointerDown(event: MouseEvent) {
      if (!containerRef.current?.contains(event.target as Node)) setOpen(false);
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }

    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  if (items.length === 0) return null;

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        disabled={disabled}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={label}
        className={cx(
          "flex h-8 w-8 items-center justify-center rounded-md border border-line",
          "text-ink-muted transition-colors hover:bg-ground hover:text-ink",
          "disabled:opacity-50 disabled:pointer-events-none",
        )}
      >
        <MoreHorizontal className="h-4 w-4" aria-hidden="true" />
      </button>

      {open && (
        <div
          role="menu"
          className="absolute right-0 top-full z-20 mt-1 min-w-44 rounded-md border border-hairline bg-surface py-1 shadow-[--shadow-overlay]"
        >
          {items.map((item) => (
            <button
              key={item.label}
              role="menuitem"
              type="button"
              onClick={() => {
                setOpen(false);
                item.onSelect();
              }}
              className={cx(
                "block w-full px-3 py-1.5 text-left text-sm transition-colors hover:bg-ground",
                item.destructive ? "text-brick" : "text-ink",
              )}
            >
              {item.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
