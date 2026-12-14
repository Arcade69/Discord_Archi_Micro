import { Outlet, useMatch } from "react-router-dom";
import { useCallback, useEffect, useRef, useState } from "react";
import { ThemeToggle } from "./ThemeToggle";
import { LogOut } from "./LogOut";
import { ServerList } from "./ServerList";
import { ChannelList } from "./ChannelList";
import { ServersProvider } from "../context/ServersContext";
import { ProfileModal } from "./user/Profile";
import { getMe } from "../services/auth/api";
import { useWebSocket } from "../hooks/useWebSocket";
import "./AppLayout.css";
import { MembersList } from "./members/MembersList";

// Mise en page Discord en CSS grid (grid-template-areas, voir AppLayout.css).
export function AppLayout() {
  const [me, setMe] = useState(null);
  const [meError, setMeError] = useState("");
  const [isProfileOpen, setIsProfileOpen] = useState(false);
  const listenersRef = useRef(new Set());
  
  const handleMessage = (msg) => {
    listenersRef.current.forEach((fn) => fn(msg));
  };

  const addListener = useCallback((fn) => {
    listenersRef.current.add(fn);
    return () => listenersRef.current.delete(fn);
  }, []);

  const { status, subscribe, sendTyping, reconnectCount } = useWebSocket({ enabled: !!me, onMessage: handleMessage });

  // Les salons ne s'affichent que dans un serveur (/servers/:serverId/...)
  const serverMatch = useMatch("/servers/:serverId/*");
  const serverId = serverMatch?.params.serverId;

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
    <ServersProvider>
    <div className="app-layout">
      <nav className="app-servers" aria-label="Serveurs">
        <ServerList />
      </nav>

      <aside className="app-channels" aria-label="Salons">
        {serverId && <ChannelList key={serverId} serverId={serverId} />}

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
        <Outlet context={{ me, setMe, subscribe, error: meError, addListener, reconnectCount, sendTyping }} />
      </main>

      <aside className="app-members" aria-label="Membres">
        {serverId && <MembersList key={serverId} serverId={serverId} me={me} status={status} addListener={addListener} />}
      </aside>

      {isProfileOpen && (
        <ProfileModal
          me={me}
          onClose={() => setIsProfileOpen(false)}
          onUpdateMe={(updated) => setMe(updated)}
        />
      )}
    </div>
    </ServersProvider>
  );
}

export default AppLayout;