// Grandpa accounts (Supabase Auth). The publishable key is meant for browser
// code: what a signed-in user can read or change is decided by row level
// security in the database, not by keeping this key secret.
import { createClient, type SupabaseClient } from "@supabase/supabase-js";

export const SUPABASE_URL = "https://hprrwjmkusbxpyqjxxti.supabase.co";
const PUBLISHABLE_KEY = "sb_publishable_y8jlv2xu5IP3tX9hLqo6-A_NdCeBEI0";

let client: SupabaseClient | null = null;

export function supabase(): SupabaseClient {
  if (!client) {
    client = createClient(SUPABASE_URL, PUBLISHABLE_KEY, {
      auth: { flowType: "pkce", persistSession: true, autoRefreshToken: true, detectSessionInUrl: true },
    });
  }
  return client;
}
