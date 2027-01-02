// What happened to the email or Google/GitHub link that opened /chat/.
// The account service reports a failed link in the address and the library
// keeps quiet about it, so this turns it into words for the sign-in card.
// Text from the address is never shown: anyone can write a link.

export type AuthMode = "signin" | "signup" | "reset";
export type LinkNote = { kind: "error" | "notice"; text: string; mode: AuthMode };

export type AuthLink = {
  reset: boolean; // a reset-password link (we add ?reset=1 when asking for it)
  code: boolean;
  token: boolean; // the older link style, sent by the Windows app's sign-up
  error: string;
  errorCode: string;
};

const PARAMS = ["code", "error", "error_code", "error_description", "sb"];

export function readAuthLink(href: string): AuthLink {
  const url = new URL(href);
  const hash = new URLSearchParams(url.hash.slice(1));
  const get = (k: string) => url.searchParams.get(k) ?? hash.get(k) ?? "";
  return {
    reset: url.searchParams.has("reset") || hash.get("type") === "recovery",
    code: url.searchParams.has("code"),
    token: hash.has("access_token"),
    error: get("error"),
    errorCode: get("error_code"),
  };
}

// The address without the link's one-time parts. ?reset stays until the new
// password is saved, so reloading the page does not lose the form.
export function cleanAddress(href: string, dropReset: boolean): string {
  const url = new URL(href);
  for (const k of PARAMS) url.searchParams.delete(k);
  if (dropReset) url.searchParams.delete("reset");
  if (/(^#|&)(access_token|error|sb)=/.test(url.hash)) url.hash = "";
  return url.toString();
}

const OFFLINE = /failed to fetch|networkerror|load failed/i;

// `codeLeft`: the library did not use the code, which means this is not the
// browser the link was asked for in.
export function linkNote(link: AuthLink, failure: string | null, codeLeft: boolean): LinkNote | null {
  const mode: AuthMode = link.reset ? "reset" : "signin";
  const error = (text: string): LinkNote => ({ kind: "error", text, mode });
  if (link.error) {
    if (link.errorCode === "otp_expired")
      return error(
        link.reset
          ? "This reset link has expired or was already used. Enter your email and we will send a new one."
          : "This link has expired or was already used. If you have confirmed your email, sign in. If not, create the account again and we will send a new link.",
      );
    if (link.error === "access_denied") return error("Sign-in was cancelled. Try again, or choose another way to sign in.");
    return error("The sign-in service had a problem. Wait a minute and try again.");
  }
  if (link.token || (codeLeft && !failure)) {
    if (link.reset)
      return error("Open the reset link in the same browser you asked for it in, or enter your email to get a new link here.");
    if (link.token) return { kind: "notice", text: "Your email is confirmed. Sign in to continue.", mode };
    return { kind: "notice", text: "Sign in here to continue. If you came from our email, your address is now confirmed.", mode };
  }
  if (failure) {
    if (OFFLINE.test(failure))
      return error(
        link.reset
          ? "Could not reach the sign-in service. Check the internet connection, then ask for a new reset link."
          : "Could not reach the sign-in service. Check the internet connection and sign in again.",
      );
    return error(link.reset ? "This reset link did not work. Enter your email to get a new one." : "We could not finish signing you in. Try again.");
  }
  return null;
}
