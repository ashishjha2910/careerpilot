import { ChevronsLeft, ChevronsRight, Compass } from "lucide-react";
import { NavLink } from "react-router";
import { Tooltip } from "@/components/ui/misc";
import { useHealth } from "@/hooks/queries";
import { cn } from "@/lib/utils";
import { NAV_GROUPS } from "./nav";

export function Brand({ collapsed }: { collapsed?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className="grid size-8 shrink-0 place-items-center rounded-lg bg-primary text-primary-foreground">
        <Compass className="size-[18px]" aria-hidden />
      </div>
      {!collapsed && (
        <div className="leading-tight">
          <p className="text-[0.95rem] font-semibold">CareerPilot</p>
          <p className="text-[0.68rem] text-muted-foreground">Learn, prepare, apply</p>
        </div>
      )}
    </div>
  );
}

export function NavList({ collapsed = false, onNavigate }: { collapsed?: boolean; onNavigate?: () => void }) {
  return (
    <nav className="flex flex-col gap-4" aria-label="Main">
      {NAV_GROUPS.map((group, gi) => (
        <div key={gi} className="flex flex-col gap-0.5">
          {group.label && !collapsed && (
            <p className="mb-1 px-2.5 text-[0.68rem] font-medium uppercase tracking-wider text-muted-foreground/80">{group.label}</p>
          )}
          {group.items.map((item) => {
            const link = (
              <NavLink key={item.to} to={item.to} end={item.to === "/"} onClick={onNavigate}
                className={({ isActive }) => cn(
                  "group flex h-9 items-center gap-2.5 rounded-md px-2.5 text-[0.85rem] font-medium text-sidebar-foreground transition-colors hover:bg-sidebar-accent/70",
                  isActive && "bg-sidebar-accent text-sidebar-accent-foreground",
                  collapsed && "justify-center px-0",
                )}>
                <item.icon className="size-4 shrink-0" aria-hidden />
                {!collapsed && <span className="flex-1 truncate">{item.label}</span>}
                {!collapsed && item.step && (
                  <span className="rounded px-1 text-[0.62rem] font-medium text-muted-foreground ring-1 ring-border">Soon</span>
                )}
                {collapsed && <span className="sr-only">{item.label}</span>}
              </NavLink>
            );
            return collapsed ? <Tooltip key={item.to} content={item.label} side="right">{link}</Tooltip> : link;
          })}
        </div>
      ))}
    </nav>
  );
}

export function ConnectionStatus({ collapsed }: { collapsed?: boolean }) {
  const health = useHealth();
  const ok = health.data?.status === "ok";
  const label = health.isPending ? "Checking server…" : ok ? "Server & database online" : health.data ? "Database unavailable" : "Server unreachable";
  const detail = health.data
    ? `API ${health.data.version} · ${health.data.environment} · DB ${health.data.database.status}${health.data.database.latency_ms != null ? ` (${health.data.database.latency_ms} ms)` : ""}`
    : "Start the backend on port 8000";
  const dot = <span className={cn("size-2 shrink-0 rounded-full", health.isPending ? "bg-muted-foreground/40" : ok ? "bg-success" : "bg-destructive")} />;
  return (
    <Tooltip content={detail} side="right">
      <div className={cn("flex items-center gap-2 rounded-md px-2.5 py-2 text-xs text-muted-foreground", collapsed && "justify-center px-0")} role="status" aria-live="polite">
        {dot}
        {!collapsed ? <span className="truncate">{label}</span> : <span className="sr-only">{label}</span>}
      </div>
    </Tooltip>
  );
}

export function Sidebar({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  return (
    <aside className={cn("sticky top-0 hidden h-screen shrink-0 flex-col border-r border-sidebar-border bg-sidebar transition-[width] duration-200 lg:flex", collapsed ? "w-[68px]" : "w-60")}>
      <div className={cn("flex h-14 items-center px-4", collapsed && "justify-center px-0")}>
        <Brand collapsed={collapsed} />
      </div>
      <div className={cn("flex-1 overflow-y-auto px-3 py-3", collapsed && "px-2")}>
        <NavList collapsed={collapsed} />
      </div>
      <div className={cn("border-t border-sidebar-border p-3", collapsed && "px-2")}>
        <ConnectionStatus collapsed={collapsed} />
        <button onClick={onToggle}
          className={cn("mt-1 flex h-8 w-full items-center gap-2 rounded-md px-2.5 text-xs text-muted-foreground transition-colors hover:bg-sidebar-accent/70 hover:text-foreground", collapsed && "justify-center px-0")}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}>
          {collapsed ? <ChevronsRight className="size-4" /> : <><ChevronsLeft className="size-4" /> Collapse</>}
        </button>
      </div>
    </aside>
  );
}
