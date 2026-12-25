import { getAgentById } from "@/config/agents";
import type { ConversationRecord } from "./conversationStore";

type TranslatorFn = (key: string) => string;

export interface ConversationDisplayText {
  title: string;
  department: string;
  timeLabel: string;
}

export function getConversationDisplay(
  conversation: ConversationRecord,
  tSidebar: TranslatorFn,
  tAgents: TranslatorFn
): ConversationDisplayText {
  const title = conversation.customTitle
    ? conversation.customTitle
    : conversation.translationKey
      ? tSidebar(`conversations.${conversation.translationKey}.title`)
      : conversation.id;

  const agent = getAgentById(conversation.agentId);
  const department = conversation.translationKey
    ? tSidebar(`conversations.${conversation.translationKey}.department`)
    : agent
      ? tSidebar(`departments.${agent.translationKey}`)
      : tAgents(`items.${conversation.agentId}.name`);

  const timeLabel =
    conversation.translationKey &&
    conversation.dayOffset > 0 &&
    !conversation.stagedEntries?.length
      ? tSidebar(`conversations.${conversation.translationKey}.time`)
      : conversation.dayOffset === 0 &&
          (!conversation.translationKey || conversation.stagedEntries?.length)
        ? tSidebar("todayLabel")
        : conversation.translationKey
          ? tSidebar(`conversations.${conversation.translationKey}.time`)
          : tSidebar("todayLabel");

  return { title, department, timeLabel };
}
