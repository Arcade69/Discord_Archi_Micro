import { Outlet } from "react-router-dom";
import { useEffect, useState } from "react";
import { ThemeToggle } from "./ThemeToggle";
import { LogOut } from "./LogOut";
import { ProfileModal } from "./user/Profile";
import { getMe } from "../services/auth/api";
import { useWebSocket } from "../hooks/useWebSocket";
import "./AppLayout.css";

// Mise en page Discord en CSS grid (grid-template-areas, voir AppLayout.css).
export function AppLayout() {
  const [me, setMe] = useState(null);
  const [meError, setMeError] = useState("");
  const [isProfileOpen, setIsProfileOpen] = useState(false);
  
  const status = useWebSocket({ enabled: !!me });
  console.log(status);

  useEffect(() => {
    const loadMe = async () => {
      try {
        setMe(await getMe());
      } catch (err) {
          if (err.code === "not_registered") {
          setMeError("Account created, but no username registered yet");
        } else if (err.status) {
          setMeError(err.message);
        } else {
          setMeError("Unable to reach the server");
        }
      }
    };
    loadMe();
  }, []);

  return (
    <div className="app-layout">
      <nav className="app-servers" aria-label="Serveurs">
        {/* TODO : barre des serveurs */}
      </nav>

      <aside className="app-channels" aria-label="Salons">
        {/* TODO : liste des salons */}

        {me && (
          <button
            type="button"
            className="user-panel-btn"
            onClick={() => setIsProfileOpen(true)}
            aria-label="Ouvrir mon profil"
          >
            <span className="user-panel-avatar">
              {me.username?.[0]?.toUpperCase() || "?"}
            </span>
            <span className="user-panel-name">{me.username}</span>
          </button>
        )}
      </aside>

      <header className="app-header">
        <h1 className="app-title">Discord</h1>
        <div className="app-actions">
          <ThemeToggle />
          <LogOut />
        </div>
      </header>

      <main className="app-content">
        {status === "reconnecting" &&(
          <div className="app-reconnect-banner">
            <span className="app-reconnect-spinner"></span>
            <span>reconnecting</span>
          </div>
        )}
        <Outlet context={{ me, setMe, error: meError }} />
      </main>

      <aside className="app-members" aria-label="Membres">
        {/* TODO : liste des membres */}
      </aside>

      {isProfileOpen && (
        <ProfileModal
          me={me}
          onClose={() => setIsProfileOpen(false)}
          onUpdateMe={(updated) => setMe(updated)}
        />
      )}
    </div>
  );
}

export default AppLayout;