import type { Metadata } from "next";
import { ChatApp } from "./chat-app";

export const metadata: Metadata = {
  title: "Grandpa on the web",
  description: "Chat with Grandpa in your browser. Sign in, and Odin models run on your own device; your chats stay in your browser.",
  alternates: { canonical: "/chat/" },
};

export default function ChatPage() {
  return <ChatApp />;
}
