"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, api } from "@/lib/client";
import type { PaginationMeta } from "@/types/api";


interface Loaded<T> {
  /** Which request produced this result: `${path}#${version}`. */
  key: string;
  data: T | null;
  meta?: PaginationMeta;
  error: string | null;
}

/**
 * Fetch `path` from the API (pass null to skip).
 *
 * `loading` is derived — true until the result for the current path and
 * refetch round has arrived — so no state is set synchronously in the
 * effect. Responses for a path the caller has already moved away from
 * are dropped, so a slow earlier request can't overwrite a newer one
 * (e.g. when filters change quickly). Data from the previous result
 * stays visible while a refetch is in flight.
 */
export function useApi<T>(path: string | null) {
  const [version, setVersion] = useState(0);
  const [loaded, setLoaded] = useState<Loaded<T> | null>(null);

  const key = path === null ? null : `${path}#${version}`;

  useEffect(() => {
    if (path === null || key === null) return;
    let current = true;

    api
      .get<T>(path)
      .then((result) => {
        if (!current) return;
        setLoaded({ key, data: result.data, meta: result.meta, error: null });
      })
      .catch((error: unknown) => {
        if (!current) return;
        if (error instanceof ApiError && error.status === 401) {
          // The session has ended. A full navigation (not the client
          // router) to the route that removes the dead cookie, then on to
          // sign-in, returning here afterwards.
          const here = `${window.location.pathname}${window.location.search}`;
          // A route handler, not a page: it needs a real browser request.
          // eslint-disable-next-line @next/next/no-location-assign-relative-destination
          window.location.assign(
            `/api/auth/session-ended?next=${encodeURIComponent(here)}`,
          );
          return;
        }
        setLoaded({
          key,
          data: null,
          error:
            error instanceof ApiError
              ? error.message
              : "Something went wrong. Please try again.",
        });
      });

    return () => {
      current = false;
    };
  }, [path, key]);

  const refetch = useCallback(() => setVersion((v) => v + 1), []);

  return {
    data: loaded?.data ?? null,
    meta: loaded?.meta,
    loading: key === null || loaded?.key !== key,
    error: loaded?.key === key ? (loaded?.error ?? null) : null,
    refetch,
  };
}
