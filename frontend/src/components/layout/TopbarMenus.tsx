import { Bell, LogOut, Moon, Settings, Sun, UserRound } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
  Popover,
  PopoverContent,
  PopoverTrigger,
  Skeleton,
  Tooltip,
} from "@/components/ui/misc";
import { useAuth } from "@/context/AuthContext";
import { useTheme } from "@/context/ThemeContext";
import { useActivity } from "@/hooks/queries";
import { errorMessage } from "@/services/api";
import { timeAgo } from "@/lib/format";

const SEEN_KEY = "jobpilot-notifications-seen";

function readSeen(): number {
  try {
    return Number(localStorage.getItem(SEEN_KEY) ?? 0);
  } catch {
    return 0;
  }
}

export function NotificationCenter() {
  const activity = useActivity();
  const [seen, setSeen] = useState<number>(readSeen);
  const items = activity.data ?? [];
  const unread = items.filter((i) => new Date(i.created_at).getTime() > seen).length;

  const markSeen = () => {
    const now = Date.now();
    setSeen(now);
    try {
      localStorage.setItem(SEEN_KEY, String(now));
    } catch {
      /* ignore */
    }
  };

  return (
    <Popover onOpenChange={(open) => open && markSeen()}>
      <Tooltip content="Notifications">
        <PopoverTrigger asChild>
          <Button variant="ghost" size="icon" className="relative" aria-label={`Notifications${unread ? `, ${unread} new` : ""}`}>
            <Bell />
            {unread > 0 && <span className="absolute right-2 top-2 size-2 rounded-full bg-primary ring-2 ring-background" />}
          </Button>
        </PopoverTrigger>
      </Tooltip>
      <PopoverContent>
        <div className="flex items-center justify-between border-b px-4 py-3">
          <p className="text-sm font-semibold">Activity</p>
          <span className="text-xs text-muted-foreground">Latest 20</span>
        </div>
        <div className="max-h-80 overflow-y-auto py-1">
          {activity.isPending && <div className="space-y-2 p-4"><Skeleton className="h-3.5 w-3/4" /><Skeleton className="h-3.5 w-1/2" /></div>}
          {activity.isError && <p className="p-4 text-sm text-destructive">{errorMessage(activity.error)}</p>}
          {activity.isSuccess && items.length === 0 && (
            <p className="p-6 text-center text-sm text-muted-foreground">No activity yet. Job alerts will show up here once Gmail sync is connected.</p>
          )}
          {items.map((item) => (
            <div key={item.id} className="flex items-start gap-3 px-4 py-2.5">
              <span className="mt-1.5 size-1.5 shrink-0 rounded-full bg-primary/60" aria-hidden />
              <div className="min-w-0">
                <p className="text-sm">{item.title}</p>
                <p className="text-xs text-muted-foreground">{timeAgo(item.created_at)}</p>
              </div>
            </div>
          ))}
        </div>
      </PopoverContent>
    </Popover>
  );
}

export function ThemeToggle() {
  const { resolved, setTheme } = useTheme();
  const next = resolved === "dark" ? "light" : "dark";
  return (
    <Tooltip content={`Switch to ${next} mode`}>
      <Button variant="ghost" size="icon" onClick={() => setTheme(next)} aria-label={`Switch to ${next} mode`}>
        {resolved === "dark" ? <Sun /> : <Moon />}
      </Button>
    </Tooltip>
  );
}

export function ProfileMenu() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const initials = (user?.full_name ?? "?").split(/\s+/).map((p) => p[0]).slice(0, 2).join("").toUpperCase();
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button className="grid size-8 place-items-center rounded-full bg-primary/10 text-xs font-semibold text-primary ring-offset-background transition hover:bg-primary/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2" aria-label="Account menu">
          {initials}
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent className="w-56">
        <DropdownMenuLabel>
          <p className="truncate text-sm font-medium text-foreground">{user?.full_name}</p>
          <p className="truncate font-normal text-muted-foreground">{user?.email}</p>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={() => navigate("/profile")}><UserRound /> My profile</DropdownMenuItem>
        <DropdownMenuItem onSelect={() => navigate("/settings")}><Settings /> Settings</DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={async () => {
          try {
            await logout();
            navigate("/login", { replace: true });
          } catch (err) {
            toast.error(errorMessage(err));
          }
        }}>
          <LogOut /> Sign out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
