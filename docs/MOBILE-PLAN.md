# Grandpa on the phone: plan

Status words: **Done**, **Next**, **Later**, **TBD**. Written 2026-12-11.

## Goal

Captain talks to his Grandpa from his phone, at home or outside, with the
same chats, voice and (for Pro) PC control, without paying for servers or app
stores, and without his chats leaving his own devices.

## How it connects (already built)

```
Phone (Grandpa app)  --HTTPS-->  Tailscale (private, encrypted)  -->  PC: Grandpa phone server
                                                                       (frontend/ui/avatar_server.py)
```

* The PC serves the same chat page the desktop app uses, on a phone port.
* Settings > Phone > "Share with my devices" runs `tailscale serve`, which
  publishes it as `https://<pc>.<tailnet>.ts.net`: only devices signed in to
  Captain's Tailscale can reach it, at home Wi-Fi, hotspot or mobile data.
* "Pair a phone" shows a QR code (one use, 10 minutes). The phone gets its own
  device key; the PC can forget it any time. A paired phone gets the shorter
  list of allowed actions (`device_methods`), not the PC's full list.

## Stages

| Stage | What | Status |
| --- | --- | --- |
| 1 | **Installable app (PWA)**: manifest, phone icons, service worker. On Android Chrome "Install app", on iPhone Safari "Add to Home Screen": a Grandpa icon that opens full-screen like an app, works over Tailscale https | **Done** (2026-12-11) |
| 2 | Phone-first layout pass: bottom composer, sidebar as a drawer, larger touch targets, safe-area insets | Next |
| 3 | Voice from the phone: hold to talk on the phone, audio sent to the PC's Whisper, reply in Grandpa's voice played on the phone | Next |
| 4 | Notifications: reminders and "reply ready" pushed to the phone (Web Push over Tailscale, no paid service) | Later |
| 5 | Android APK (Capacitor shell around the same page, built free on GitHub Actions; no Play Store needed, sideload) for a home-screen app without Chrome UI and better background notifications | Later, only if the PWA falls short |
| 6 | Pro: PC control from the phone (open apps, screen grid, media keys) through the action layer with the phone's own yes/no approvals (`frontend/devices/approvals.py`) | Later, with plans |

## Why a PWA first, not an APK

* Same code as the desktop app: every chat feature lands on the phone at once.
* Free: no Play Store fee, no signing certificate, no build server.
* Tailscale gives real HTTPS, which is what browsers require to install an app.
* An APK adds nothing until stage 4/5 needs native notifications.

## How Captain installs it today

1. On the PC: Grandpa app > Settings > Phone: turn on Phone access, then
   "Share with my devices" (needs Tailscale on the PC, signed in).
2. On the phone: install Tailscale, sign in with the same account.
3. In the app: "Pair a phone", scan the QR code with the phone.
4. In Chrome on the phone: menu > "Install app" (iPhone: Share > "Add to Home Screen").

## Risks

* The PC must be on and awake; the phone shows the cached page with "can't
  reach your PC" when it is not.
* iPhone PWAs have weaker background audio and notifications than Android.
* Tailscale free plan: personal use, up to 100 devices; enough.
