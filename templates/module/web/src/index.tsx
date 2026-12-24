import { defineModule } from "@jimi/web-sdk";
import { Puzzle } from "lucide-react";

import en from "./en.json";
import { ClickCard, ClickPage } from "./ClickPage";

export default defineModule({
  id: "MODULE_ID",
  icon: Puzzle,
  route: "/MODULE_ID",
  page: ClickPage,
  homeCard: ClickCard,
  messages: { en },
});
