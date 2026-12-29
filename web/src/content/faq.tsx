import Link from "next/link";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";

const items: { q: string; a: React.ReactNode }[] = [
  { q: "Is it free?", a: "Yes. Chat in the terminal, the desktop app and the web is free. You sign in once with your email, Google or GitHub." },
  { q: "Does it work offline?", a: "Yes, after the first install. Only web search needs the internet." },
  { q: "Are my chats sent anywhere?", a: <>No. They are stored on your PC. See <Link href="/privacy/">Privacy</Link>.</> },
  { q: "Did you train the Odin models?", a: "No. Each Odin model is an open model set up for Grandpa with its own instructions, tools and memory. A model fine-tuned by us is on the roadmap." },
  { q: "Can Grandpa control my PC?", a: "Not in this release. The terminal and the app only chat. PC control is Grandpa Spider's job, and Spider is in testing." },
  { q: "What does the browser version do?", a: <>After you sign in, it runs Odin Mini or Odin Fast on your own device, for chat only. Chats are saved in that browser. See <Link href="/chat/">Grandpa on the web</Link>.</> },
  { q: "Why do I need an account on the web?", a: "So we know how many people use Grandpa and can tell you about new versions if you ask. The account holds your email and name only; your chats stay on your device and are never sent to us." },
  { q: "Mac, Linux or phone?", a: "Windows only for now." },
];

export function Faq() {
  return (
    <Accordion className="rounded-xl border px-5 [&_h3]:m-0! [&_p]:my-0!">
      {items.map((it) => (
        <AccordionItem key={it.q} value={it.q}>
          <AccordionTrigger className="text-base">{it.q}</AccordionTrigger>
          <AccordionContent className="text-muted-foreground">{it.a}</AccordionContent>
        </AccordionItem>
      ))}
    </Accordion>
  );
}
