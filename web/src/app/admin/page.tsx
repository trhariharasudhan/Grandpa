import type { Metadata } from "next";
import { AdminRedirect } from "./redirect";

export const metadata: Metadata = {
  title: "Grandpa usage",
  robots: { index: false, follow: false },
  alternates: { canonical: "/admin/" },
};

// The usage panel lives in the web app, for admin accounts only. This address
// is easy to remember; it signs in there and opens the panel.
export default function AdminPage() {
  return <AdminRedirect />;
}
