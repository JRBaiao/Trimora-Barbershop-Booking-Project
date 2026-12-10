import type { SocialNetwork } from "@/lib/types";
import { cn } from "@/lib/utils";

// Brand marks drawn inline (lucide-react no longer ships brand icons).
const paths: Record<SocialNetwork, string> = {
  instagram:
    "M12 7.2a4.8 4.8 0 1 0 0 9.6 4.8 4.8 0 0 0 0-9.6Zm0 7.9a3.1 3.1 0 1 1 0-6.2 3.1 3.1 0 0 1 0 6.2Zm6.1-8.1a1.1 1.1 0 1 1-2.2 0 1.1 1.1 0 0 1 2.2 0ZM21.2 8.1c-.1-1.5-.4-2.9-1.5-3.9-1.1-1.1-2.4-1.4-3.9-1.5-1.5-.1-6.2-.1-7.7 0-1.5.1-2.9.4-3.9 1.5S2.8 6.6 2.7 8.1c-.1 1.5-.1 6.2 0 7.7.1 1.5.4 2.9 1.5 3.9 1.1 1.1 2.4 1.4 3.9 1.5 1.5.1 6.2.1 7.7 0 1.5-.1 2.9-.4 3.9-1.5 1.1-1.1 1.4-2.4 1.5-3.9.1-1.5.1-6.2 0-7.7Zm-2 9.4a3.1 3.1 0 0 1-1.8 1.8c-1.2.5-4.1.4-5.4.4s-4.2.1-5.4-.4a3.1 3.1 0 0 1-1.8-1.8c-.5-1.2-.4-4.1-.4-5.5s-.1-4.2.4-5.4a3.1 3.1 0 0 1 1.8-1.8c1.2-.5 4.1-.4 5.4-.4s4.2-.1 5.4.4a3.1 3.1 0 0 1 1.8 1.8c.5 1.2.4 4.1.4 5.4s.1 4.3-.4 5.5Z",
  facebook:
    "M22 12a10 10 0 1 0-11.6 9.9v-7H7.9V12h2.5V9.8c0-2.5 1.5-3.9 3.8-3.9 1.1 0 2.2.2 2.2.2v2.5h-1.3c-1.2 0-1.6.8-1.6 1.6V12h2.8l-.4 2.9h-2.3v7A10 10 0 0 0 22 12Z",
  tiktok:
    "M16.6 5.8A4.3 4.3 0 0 1 15.5 3h-3.1v12.4a2.6 2.6 0 1 1-2.6-2.6c.3 0 .5 0 .8.1V9.7a5.7 5.7 0 1 0 4.9 5.7V9.1a7.3 7.3 0 0 0 4.3 1.4V7.4a4.3 4.3 0 0 1-3.2-1.6Z",
};

const labels: Record<SocialNetwork, string> = { instagram: "Instagram", facebook: "Facebook", tiktok: "TikTok" };

export function SocialLinks({ links, className }: { links: Partial<Record<SocialNetwork, string>>; className?: string }) {
  const entries = Object.entries(links) as [SocialNetwork, string][];
  if (!entries.length) return null;
  return (
    <ul className={cn("flex items-center gap-3", className)}>
      {entries.map(([network, url]) => (
        <li key={network}>
          <a
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex size-10 items-center justify-center rounded-full border border-border text-muted-foreground transition-colors hover:border-gold hover:text-gold"
          >
            <svg viewBox="0 0 24 24" className="size-4" fill="currentColor" aria-hidden="true">
              <path d={paths[network]} />
            </svg>
            <span className="sr-only">{labels[network]} (opens in a new tab)</span>
          </a>
        </li>
      ))}
    </ul>
  );
}
