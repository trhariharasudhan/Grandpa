// One place for addresses and release facts used across the site.
export const site = {
  name: "Grandpa",
  url: "https://trhariharasudhan.github.io/Grandpa",
  basePath: "/Grandpa",
  repo: "https://github.com/trhariharasudhan/Grandpa",
  issues: "https://github.com/trhariharasudhan/Grandpa/issues",
  newIssue: "https://github.com/trhariharasudhan/Grandpa/issues/new",
  securityReport: "https://github.com/trhariharasudhan/Grandpa/security/advisories/new",
  releases: "https://github.com/trhariharasudhan/Grandpa/releases",
  trident: "https://trident-tech.vercel.app/",
  tridentContact: "https://trident-tech.vercel.app/#contact",
  maker: "Hari Hara Sudhan",
  makerUrl: "https://trhariharasudhanportfolio.vercel.app/",
  description:
    "Grandpa is a private AI assistant for Windows. It runs its AI models on your own PC and talks in English, Tamil and Thanglish.",
  installCommand: "irm https://trhariharasudhan.github.io/Grandpa/install.ps1 | iex",
};

// The first public release. `published` flips to true only after the GitHub
// release with the installer exists; until then download buttons say so.
export const release = {
  version: "1.0.2",
  plannedDate: "1 January 2027",
  published: true,
  installerName: "Grandpa-Setup.exe",
  installerSizeMB: 186,
  os: "Windows 10 or 11, 64-bit",
  signed: false,
  sha256: "acd835e977c86faf160c532bc0e9d29b567c259bcbee208b9db8a34fb8a8c3cb" as string, // filled from the published release, never guessed
};

// Account mail (confirm-your-email and reset-password links) goes out through
// the project's own SMTP sender (Brevo), saved in Supabase on 31 Dec 2026.
// false hides the email sign-up and reset links again.
export const accounts = {
  emailMail: true,
};

// Paths inside the site, with the GitHub Pages base path.
export function asset(path: string) {
  return `${site.basePath}${path.startsWith("/") ? path : `/${path}`}`;
}
