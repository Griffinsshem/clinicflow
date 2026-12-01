import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Privacy · ClinicFlow",
  description: "What ClinicFlow stores, where, and for how long.",
};

/**
 * A plain account of how this deployment handles data. Keep it in step
 * with the code: if storage, cookies, retention or hosting change, this
 * page changes in the same commit.
 */
export default function PrivacyPage() {
  return (
    <main className="mx-auto max-w-2xl px-4 py-12 md:px-6 md:py-16">
      <Link href="/" className="text-sm font-medium text-accent hover:underline">
        &larr; ClinicFlow
      </Link>

      <h1 className="mt-6 text-3xl font-semibold tracking-tight text-ink">
        Privacy
      </h1>
      <p className="mt-2 text-ink-muted">
        ClinicFlow is a portfolio project, not a commercial service. This page
        says plainly what it stores and what it doesn&rsquo;t.
      </p>

      <div className="mt-10 space-y-8 text-ink [&_h2]:text-lg [&_h2]:font-semibold [&_h2]:tracking-tight [&_p]:mt-2 [&_p]:text-ink-muted [&_li]:text-ink-muted [&_ul]:mt-2 [&_ul]:list-disc [&_ul]:space-y-1 [&_ul]:pl-5">
        <section>
          <h2>Please don&rsquo;t enter real patient information</h2>
          <p>
            ClinicFlow has not been reviewed against any health-data law or
            standard. Use made-up details only, in the demo and in any
            account you create.
          </p>
        </section>

        <section>
          <h2>What is stored</h2>
          <ul>
            <li>
              For an account: your name, email address and clinic name. Your
              password is stored only as a salted hash (scrypt), never as
              the password itself.
            </li>
            <li>
              Whatever you enter about patients, appointments and
              follow-ups.
            </li>
          </ul>
          <p>
            The app runs on Vercel (the website) and Render (the API and its
            PostgreSQL database). Their servers keep standard request logs.
          </p>
        </section>

        <section>
          <h2>The demo</h2>
          <p>
            &ldquo;Explore the demo&rdquo; creates a new clinic with fictional
            patients that only your browser can open. Once you sign out or
            your sign-in expires (after an hour), nobody can open it again,
            including you. An hour after that, it is deleted with everything
            in it: whenever someone starts a new demo, any demo clinic more
            than two hours old is removed.
          </p>
        </section>

        <section>
          <h2>Cookies and tracking</h2>
          <p>
            One cookie, <code className="text-ink">clinicflow_session</code>,
            keeps you signed in. It can&rsquo;t be read by page scripts and is
            removed when you sign out. There are no analytics, advertising or
            third-party trackers.
          </p>
          <p>
            Your IP address is used to limit repeated sign-in and sign-up
            attempts. Those counters are held in the API&rsquo;s memory only
            and are cleared whenever it restarts.
          </p>
        </section>

        <section>
          <h2>Removing your data</h2>
          <p>
            There is no self-service account deletion yet. To have an account
            and its clinic removed, open an issue on the{" "}
            <a
              href="https://github.com/Griffinsshem/clinicflow/issues"
              className="font-medium text-accent hover:underline"
            >
              GitHub repository
            </a>
            .
          </p>
        </section>
      </div>
    </main>
  );
}
