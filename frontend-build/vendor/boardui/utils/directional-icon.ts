// SvaraTrace port: use Lucide (listed in Designeer) rather than an additional icon package.
import { ArrowLeft as RiArrowLeftLine, ChevronLeft as RiArrowLeftSLine, ArrowRight as RiArrowRightLine, ChevronRight as RiArrowRightSLine, PanelLeftClose as RiSidebarFoldLine, PanelLeftOpen as RiSidebarUnfoldLine } from "lucide-react";

/** Navigation glyphs mirror; logos, media controls and trend arrows do not. */
const directionalIcons: ReadonlySet<unknown> = new Set([
  RiArrowLeftLine, RiArrowLeftSLine, RiArrowRightLine, RiArrowRightSLine,
  RiSidebarFoldLine, RiSidebarUnfoldLine,
]);

export function directionalIconClass(icon: unknown): string | undefined {
  return directionalIcons.has(icon) ? "rtl:rotate-180" : undefined;
}
