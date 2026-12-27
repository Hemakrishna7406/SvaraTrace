// Derived from BoardUI MIT DashboardSidebar/NavItem and AppShell, commit
// 8190cb4318307e7c3ed193e2a6bc6c18fcc73517; NavItem rechecked against official 0.5.13 CLI output. The original starter uses Next.js
// routing and account menus; SvaraTrace ports its floating sidebar, primary
// row component and content frame to native buttons to preserve the workbench
// controller. No unrelated Pro UI, example account data or demo metrics.
import type { ButtonHTMLAttributes, ComponentType, ReactNode } from "react";
import { cx } from "@/utils/cx";

type IconComponent = ComponentType<{ className?: string; "aria-hidden"?: boolean | "true" | "false" }>;
function Collapsible({ collapsed, children, className }: { collapsed: boolean; children: ReactNode; className?: string }) {
  return (
    <span className={cx("flex min-w-0 items-center overflow-hidden transition-[max-width,opacity,filter] duration-300 ease-in-out",
      collapsed ? "max-w-0 opacity-0 blur-[3px]" : "max-w-full opacity-100 blur-0", className)}>
      {children}
    </span>
  );
}
export function DashboardNavItem({icon: Icon, label, badge, isSelected=false, collapsed=false, className, ...props}: ButtonHTMLAttributes<HTMLButtonElement> & {
  icon: IconComponent; label: string; badge?: ReactNode; isSelected?: boolean; collapsed?: boolean;
}) {
  // Native button adapter: existing app.js controls view selection and focus.
  return (
    <button type="button" {...props} aria-current={isSelected ? "page" : undefined}
      aria-label={label} title={collapsed ? label : undefined}
      className={cx("flex items-center justify-between overflow-hidden rounded-2lg p-2",
        "transition-[width,background-color] duration-300 ease-in-out",
        collapsed ? "w-9" : "w-full",
        isSelected ? "bg-linear-to-b from-accent-500 to-accent-600 shadow-nav-selected" : "hover:bg-background-secondary-hover",
        "dashboard-nav-row",className)}>
      <span className="flex min-w-0 items-center gap-2">
        <Icon className={cx("size-5 shrink-0", isSelected ? "text-white" : "text-foreground-icon-secondary")} aria-hidden />
        <Collapsible collapsed={collapsed}>
          <span className={cx("text-body-medium whitespace-nowrap", isSelected ? "text-white" : "text-text-secondary")}>{label}</span>
        </Collapsible>
      </span>
      {badge && <Collapsible collapsed={collapsed}>{badge}</Collapsible>}
    </button>
  );
}
// Adapted AppShell's relative flex frame, floating 260px sidebar and
// max-width content column. Static children render only trusted project markup.
export function DashboardFrame({sidebar,children}: {sidebar: ReactNode;children: ReactNode}) {
  return <div className="relative flex w-full gap-4 bg-background-full workspace-frame">
    <aside className="dashboard-sidebar flex flex-col" aria-label="Benchmark workbench navigation">{sidebar}</aside>
    <div className="relative flex min-w-0 flex-1 justify-center workspace-content">
      <div className="flex w-full flex-col gap-2.5 workspace-column">{children}</div>
    </div>
  </div>;
}
