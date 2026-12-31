import type { Metadata } from "next";
import { AdminApp } from "./admin-app";

export const metadata: Metadata = {
  title: "Grandpa admin",
  robots: { index: false, follow: false },
  alternates: { canonical: "/admin/" },
};

// Admin dashboard. Anyone can open the address; the numbers come only from
// admin_dashboard() in the database, which answers nothing unless the signed-in
// account is marked admin there.
export default function AdminPage() {
  return <AdminApp />;
}
