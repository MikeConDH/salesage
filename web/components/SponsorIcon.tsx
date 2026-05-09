import type { Sponsor } from "@/lib/types";
import { cn } from "@/lib/cn";

const FILE: Record<Sponsor, string> = {
  tavily: "/sponsors/tavily.svg",
  qdrant: "/sponsors/qdrant.svg",
  vultr: "/sponsors/vultr.svg",
  codex: "/sponsors/openai.svg",
};

const ALT: Record<Sponsor, string> = {
  tavily: "Tavily",
  qdrant: "Qdrant",
  vultr: "Vultr",
  codex: "OpenAI",
};

interface Props {
  sponsor: Sponsor;
  size?: number;
  className?: string;
}

export function SponsorIcon({ sponsor, size = 14, className }: Props) {
  return (
    <img
      src={FILE[sponsor]}
      alt={ALT[sponsor]}
      width={size}
      height={size}
      className={cn("inline-block shrink-0 rounded-[3px]", className)}
    />
  );
}
