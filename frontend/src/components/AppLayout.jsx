import { Outlet } from "react-router-dom";
import { ThemeToggle } from "./ThemeToggle";
import { LogOut } from "./LogOut";
import { ServerList } from "./ServerList";
import { ServersProvider } from "../context/ServersContext";
import "./AppLayout.css";

// Mise en page Discord en CSS grid (grid-template-areas, voir AppLayout.css).
export function AppLayout() {
  return (
    <ServersProvider>
    <div className="app-layout">
      <nav className="app-servers" aria-label="Serveurs">
        <ServerList />
      </nav>

      <aside className="app-channels" aria-label="Salons">
        {/* TODO : liste des salons */}
      </aside>

      <header className="app-header">
        <h1 className="app-title">Discord</h1>
        <div className="app-actions">
          <ThemeToggle />
          <LogOut />
        </div>
      </header>

      <main className="app-content">
        <Outlet />
      </main>

      <aside className="app-members" aria-label="Membres">
        {/* TODO : liste des membres */}
      </aside>
    </div>
    </ServersProvider>
  );
}

export default AppLayout;
