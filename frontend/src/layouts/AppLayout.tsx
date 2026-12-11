import { Menu } from "lucide-react";
import { useState } from "react";
import { Navigate, Outlet, useLocation } from "react-router";
import { GlobalSearch } from "@/components/layout/GlobalSearch";
import { Brand, ConnectionStatus, NavList, Sidebar } from "@/components/layout/Sidebar";
import { NotificationCenter, ProfileMenu, ThemeToggle } from "@/components/layout/TopbarMenus";
import { Button } from "@/components/ui/button";
import { Dialog, DialogTitle, SheetContent } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/misc";
import { useAuth } from "@/context/AuthContext";
import { ServerDown } from "@/pages/ServerDown";

const COLLAPSE_KEY = "jobpilot-sidebar-collapsed";

function readCollapsed() {
  try {
    return localStorage.getItem(COLLAPSE_KEY) === "1";
  } catch {
    return false;
  }
}

export function AppLayout() {
  const { user, isLoading, connectionError } = useAuth();
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [mobileOpen, setMobileOpen] = useState(false);

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center" aria-busy>
        <div className="w-64 space-y-3"><Skeleton className="h-4" /><Skeleton className="h-4 w-2/3" /></div>
      </div>
    );
  }
  if (connectionError && !user) return <ServerDown error={connectionError} />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;

  const toggle = () => {
    setCollapsed((c) => {
      try {
        localStorage.setItem(COLLAPSE_KEY, c ? "0" : "1");
      } catch {
        /* ignore */
      }
      return !c;
    });
  };

  return (
    <div className="flex min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-card focus:px-3 focus:py-2 focus:shadow">Skip to content</a>
      <Sidebar collapsed={collapsed} onToggle={toggle} />

      <Dialog open={mobileOpen} onOpenChange={setMobileOpen}>
        <SheetContent aria-describedby={undefined}>
          <DialogTitle className="sr-only">Navigation</DialogTitle>
          <div className="flex h-14 items-center px-4"><Brand /></div>
          <div className="flex-1 overflow-y-auto px-3 py-3"><NavList onNavigate={() => setMobileOpen(false)} /></div>
          <div className="border-t p-3"><ConnectionStatus /></div>
        </SheetContent>
      </Dialog>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-2 border-b bg-background/85 px-3 backdrop-blur supports-[backdrop-filter]:bg-background/70 sm:px-6">
          <Button variant="ghost" size="icon" className="lg:hidden" onClick={() => setMobileOpen(true)} aria-label="Open navigation">
            <Menu />
          </Button>
          <div className="flex flex-1 justify-start"><GlobalSearch /></div>
          <div className="flex items-center gap-1">
            <ThemeToggle />
            <NotificationCenter />
            <div className="ml-1"><ProfileMenu /></div>
          </div>
        </header>
        <main id="main" className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
