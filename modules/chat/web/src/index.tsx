import { defineModule } from "@jimi/web-sdk";
import { MessagesSquare } from "lucide-react";

import { ChatPage } from "./ChatPage";
import en from "./en.json";

export default defineModule({
  id: "chat",
  icon: MessagesSquare,
  route: "/chat",
  page: ChatPage,
  messages: { en },
});
