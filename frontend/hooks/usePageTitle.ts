"use client";

import { useEffect } from "react";

/**
 * Sets the tab title from a client component, for titles that depend on
 * loaded data (a patient's name). Static titles belong in a layout's
 * metadata instead. Restores the previous title when the page unmounts.
 */
export function usePageTitle(title: string | null | undefined) {
  useEffect(() => {
    if (!title) return;
    const previous = document.title;
    document.title = `${title} · ClinicFlow`;
    return () => {
      document.title = previous;
    };
  }, [title]);
}
