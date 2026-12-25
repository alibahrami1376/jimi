import { defineModule } from "@jimi/web-sdk";
import { MessagesSquare } from "lucide-react";

import { ChatCard } from "./ChatCard";
import { ChatPage } from "./ChatPage";
import en from "./en.json";

export default defineModule({
  id: "chat",
  icon: MessagesSquare,
  route: "/chat",
  page: ChatPage,
  homeCard: ChatCard,
  messages: { en },
});
