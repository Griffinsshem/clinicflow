import { Info } from "lucide-react";

/**
 * Shown on every page while signed in to a demo clinic, so nobody types
 * a real patient's details into it or expects it to still be there later.
 */
export function DemoBanner() {
  return (
    <div
      role="note"
      className="flex items-start gap-2 border-b border-hairline bg-ochre-soft px-4 py-2 text-sm text-ink md:px-6"
    >
      <Info className="mt-0.5 h-4 w-4 shrink-0 text-ochre" aria-hidden="true" />
      <p>
        <span className="font-medium">You&rsquo;re in a demo clinic.</span>{" "}
        The patients are made up and only you can see them. Don&rsquo;t enter
        real patient details: there is no way back in once you sign out or
        your sign-in expires, and the clinic is deleted soon after.
      </p>
    </div>
  );
}
